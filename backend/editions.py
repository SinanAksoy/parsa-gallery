"""Edition lifecycle and access-controlled photo derivatives."""
import hashlib
import logging
import os
import re
from contextlib import contextmanager
from datetime import date
from functools import partial
from pathlib import Path
from typing import Literal
from uuid import uuid4

from anyio import CapacityLimiter, to_thread
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.exc import IntegrityError

from .images import derivatives, read_upload
from .photo_access import MEMBERSHIP, add_social_details, permissions

CAPACITIES = {"friends": 10, "interactions": 5, "everything": 5}
VARIANTS = ("display", "thumb")
MEDIA_NAME = re.compile(r"([a-f0-9]{32})\.(display|thumb)\.webp")
log = logging.getLogger(__name__)


class EditionDate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("date")
    @classmethod
    def calendar_date(cls, value):
        return date.fromisoformat(value).isoformat()


@contextmanager
def writer(engine):
    with engine.begin() as conn:
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        yield conn


def media_path(directory, key, variant):
    return directory / f"{key}.{variant}.webp"


def cleanup(engine, directory, keys=None):
    # File creation and reference changes use this same SQLite writer lock.
    # Startup also retries unlinks interrupted by crashes or filesystem errors.
    with writer(engine) as conn:
        if keys is None:
            keys = {match[1] for path in directory.iterdir() if (match := MEDIA_NAME.fullmatch(path.name))}
        for key in keys:
            if conn.exec_driver_sql("SELECT 1 FROM photo_media WHERE media_key=?", (key,)).first():
                continue
            for variant in VARIANTS:
                try:
                    media_path(directory, key, variant).unlink(missing_ok=True)
                except OSError:
                    log.warning("Could not remove an unreferenced derivative; startup will retry")


def initialize_media(app):
    engine = app.state.engine
    directory = Path(engine.url.database).parent / "images"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise RuntimeError("Invalid gallery image directory")
    app.state.media = directory
    app.state.upload_limit = CapacityLimiter(1)
    cleanup(engine, directory)


def ensure_draft(conn, edition_id):
    status = conn.exec_driver_sql("SELECT status FROM editions WHERE id=?", (edition_id,)).scalar()
    if status is None:
        raise HTTPException(404, "Edition not found")
    if status != "draft":
        raise HTTPException(409, "Edition is already published")


@contextmanager
def image_write(state, stream):
    encoded = derivatives(stream)
    fresh = uuid4().hex
    candidates = {fresh}
    try:
        with writer(state.engine) as conn:
            yield conn, fresh, encoded, candidates
            for variant, data in encoded.items():
                with media_path(state.media, fresh, variant).open("xb") as file:
                    file.write(data)
                    file.flush()
                    os.fsync(file.fileno())
            directory_fd = os.open(state.media, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        cleanup(state.engine, state.media, candidates)


def save_photo(state, stream, *, edition_id=None, category=None, slot=None, photo_id=None):
    with image_write(state, stream) as (conn, fresh, encoded, candidates):
        checksums = tuple(hashlib.sha256(encoded[v]).digest() for v in VARIANTS)
        if photo_id is None:
            ensure_draft(conn, edition_id)
            existing = conn.exec_driver_sql(
                "SELECT id, media_key FROM photos WHERE edition_id=? AND category=? AND slot=?",
                (edition_id, category, slot),
            ).mappings().first()
        else:
            existing = conn.exec_driver_sql(
                """SELECT p.*, e.status FROM photos p JOIN editions e ON e.id=p.edition_id
                   WHERE p.id=?""", (photo_id,),
            ).mappings().first()
            if not existing:
                raise HTTPException(404, "Photo not found")
            edition_id, category, slot = existing["edition_id"], existing["category"], existing["slot"]

        comments_enabled = 1
        if existing:
            candidates.add(existing["media_key"])
            if photo_id and existing["status"] == "published":
                candidates.update(conn.exec_driver_sql(
                    "SELECT media_key FROM friend_uploads WHERE photo_id=?", (photo_id,),
                ).scalars())
                comments_enabled = existing["comments_enabled"]
                conn.exec_driver_sql("DELETE FROM photos WHERE id=?", (photo_id,))
                existing = None
        if existing:
            saved_id = existing["id"]
            conn.exec_driver_sql(
                "UPDATE photos SET media_key=?, display_sha256=?, thumb_sha256=? WHERE id=?",
                (fresh, *checksums, saved_id),
            )
        else:
            saved_id = conn.exec_driver_sql(
                """INSERT INTO photos(edition_id, category, slot, media_key, display_sha256, thumb_sha256, comments_enabled)
                   VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id""",
                (edition_id, category, slot, fresh, *checksums, comments_enabled),
            ).scalar_one()

    return {"id": saved_id}


async def upload(request, save=save_photo, **target):
    state = request.app.state
    async with state.upload_limit:
        with await read_upload(request) as stream:
            return await to_thread.run_sync(partial(save, state, stream, **target))


def edition_routes(require_member, require_owner):
    router = APIRouter()
    owner = [Depends(require_owner)]

    @router.post("/api/editions/draft", dependencies=owner, status_code=201)
    def create(body: EditionDate, request: Request):
        try:
            with writer(request.app.state.engine) as conn:
                edition_id = conn.exec_driver_sql(
                    "INSERT INTO editions(edition_date) VALUES (?) RETURNING id", (body.date,),
                ).scalar_one()
        except IntegrityError:
            raise HTTPException(409, "A draft or an edition on this date already exists") from None
        return {"id": edition_id}

    @router.patch("/api/editions/{edition_id}", dependencies=owner, status_code=204)
    def change_date(edition_id: str, body: EditionDate, request: Request):
        try:
            with writer(request.app.state.engine) as conn:
                ensure_draft(conn, edition_id)
                conn.exec_driver_sql("UPDATE editions SET edition_date=? WHERE id=?", (body.date, edition_id))
        except IntegrityError:
            raise HTTPException(409, "An edition on this date already exists") from None
        return Response(status_code=204)

    @router.put("/api/editions/{edition_id}/slots/{category}/{slot}", dependencies=owner)
    async def put_slot(edition_id: str, category: str, slot: int, request: Request):
        if not 1 <= slot <= CAPACITIES.get(category, 0):
            raise HTTPException(422, "Invalid gallery slot")
        return await upload(request, edition_id=edition_id, category=category, slot=slot)

    @router.put("/api/photos/{photo_id}/image", dependencies=owner)
    async def replace(photo_id: str, request: Request):
        return await upload(request, photo_id=photo_id)

    @router.post("/api/editions/{edition_id}/publish", dependencies=owner, status_code=204)
    def publish(edition_id: str, request: Request):
        state = request.app.state
        with writer(state.engine) as conn:
            ensure_draft(conn, edition_id)
            # Unique slots and migration bounds allow exactly 20 positions.
            media = conn.exec_driver_sql(
                "SELECT media_key, display_sha256, thumb_sha256 FROM photos WHERE edition_id=?", (edition_id,),
            ).all()
            if len(media) != sum(CAPACITIES.values()):
                raise HTTPException(409, "Fill all 20 slots before publishing")
            for key, display_hash, thumb_hash in media:
                for variant, expected in zip(VARIANTS, (display_hash, thumb_hash), strict=True):
                    try:
                        with media_path(state.media, key, variant).open("rb") as image:
                            actual = hashlib.file_digest(image, "sha256").digest()
                    except FileNotFoundError:
                        raise HTTPException(409, "An edition image is missing") from None
                    if actual != expected:
                        raise HTTPException(409, "An edition image is damaged")
            conn.exec_driver_sql("UPDATE editions SET status='published' WHERE id=?", (edition_id,))
        return Response(status_code=204)

    @router.delete("/api/editions/{edition_id}", dependencies=owner, status_code=204)
    def delete(edition_id: str, request: Request):
        state = request.app.state
        with writer(state.engine) as conn:
            keys = conn.exec_driver_sql(
                "SELECT m.media_key FROM photo_media m JOIN photos p ON p.id=m.photo_id WHERE p.edition_id=?",
                (edition_id,),
            ).scalars().all()
            if not conn.exec_driver_sql("DELETE FROM editions WHERE id=?", (edition_id,)).rowcount:
                raise HTTPException(404, "Edition not found")
        cleanup(state.engine, state.media, keys)
        return Response(status_code=204)

    @router.get("/api/gallery")
    def gallery(request: Request, person=Depends(require_member)):
        with request.app.state.engine.connect() as conn:
            conn.exec_driver_sql("BEGIN")  # Read editions, permissions and social rows from one snapshot.
            records = {}
            rows = conn.exec_driver_sql(
                f"""SELECT e.id, e.edition_date, e.status, p.id AS photo_id, p.category, p.slot,
                          p.media_key, p.comments_enabled, {MEMBERSHIP} FROM editions e LEFT JOIN photos p ON p.edition_id=e.id
                   WHERE e.status='published' OR :role='owner' ORDER BY e.edition_date DESC""", person,
            ).mappings()
            editions = {}
            draft = None
            for row in rows:
                if row["id"] not in editions:
                    edition = {"id": row["id"], "date": row["edition_date"], "status": row["status"],
                               "photos": {key: [None] * count for key, count in CAPACITIES.items()}}
                    editions[row["id"]] = edition
                    if row["status"] == "draft":
                        draft = edition
                if row["photo_id"]:
                    url = "/media/" + row["media_key"]
                    photo = {
                        "id": row["photo_id"], "src": url + "/display", "thumb": url + "/thumb",
                        "commentsEnabled": bool(row["comments_enabled"]),
                        "tags": [], "comments": [], "friendUploads": [], "permissions": permissions(row, person),
                    }
                    editions[row["id"]]["photos"][row["category"]][row["slot"] - 1] = photo
                    records[photo["id"]] = photo
            add_social_details(conn, records, person)
        owner = person["role"] == "owner"
        return {"draft": draft, "editions": [e for e in editions.values() if e["status"] == "published"],
                "permissions": {"canManageEditions": owner, "canEditContent": owner}}

    @router.get("/media/{key}/{variant}")
    def media(key: str, variant: Literal["display", "thumb"], request: Request, person=Depends(require_member)):
        with request.app.state.engine.connect() as conn:
            visible = conn.exec_driver_sql(
                """SELECT m.media_key FROM photo_media m JOIN photos p ON m.photo_id=p.id
                   JOIN editions e ON p.edition_id=e.id WHERE m.media_key=? AND (e.status='published' OR ?='owner')""", (key, person["role"]),
            ).scalar()
        if visible:
            try:
                return Response(media_path(request.app.state.media, visible, variant).read_bytes(), media_type="image/webp")
            except FileNotFoundError:
                pass
        raise HTTPException(404, "Image not found")

    return router
