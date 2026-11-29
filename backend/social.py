"""Owner-managed tags and copy, published comments and tagged-friend attachments."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints, field_validator, with_config
from sqlalchemy.exc import IntegrityError
from typing_extensions import TypedDict

from .accounts import PrivateEmail, clean_name
from .editions import image_write, upload, writer
from .photo_access import require_action

VISITOR_COMMENTS_PER_WINDOW = 10


class Tag(PrivateEmail):
    name: str
    normalize_name = field_validator("name")(clean_name)


class Comment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000, pattern=r"^[^\x00]*$")]


class CommentSetting(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: StrictBool


Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


@with_config(extra="forbid")
class ContentPatch(TypedDict, total=False):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    footer: Annotated[str, StringConstraints(strip_whitespace=True, max_length=90)]
    entryOwner: Label
    entryFriend: Label
    entryVisitor: Label
    categories: dict[Literal["friends", "interactions", "everything"], Label]


def save_attachment(state, stream, photo_id, person):
    with image_write(state, stream) as (conn, key, _, _retired):
        require_action(conn, photo_id, person, "canAttach")
        conn.exec_driver_sql(
            "INSERT INTO friend_uploads(photo_id,friend_id,name,media_key) VALUES (?,?,?,?)",
            (photo_id, person["user_id"], person["name"], key),
        )
    return {"src": f"/media/{key}/display", "thumb": f"/media/{key}/thumb"}


def social_routes(require_member, require_owner, enforce_limit):
    router = APIRouter()

    @router.post("/api/photos/{photo_id}/tags", status_code=201)
    def add_tag(photo_id: str, body: Tag, request: Request, owner=Depends(require_owner)):
        with writer(request.app.state.engine) as conn:
            require_action(conn, photo_id, owner, "canManageTags")
            tag_id = conn.exec_driver_sql(
                """INSERT INTO photo_tags(photo_id,name,email) VALUES (?,?,?)
                   ON CONFLICT(photo_id,email) DO NOTHING RETURNING id""",
                (photo_id, body.name, body.email),
            ).scalar()
            if tag_id is None:
                raise HTTPException(409, "Friend already tagged")
        return {"id": tag_id}

    @router.put("/api/photos/{photo_id}/tags/{tag_id}", status_code=204)
    def edit_tag(photo_id: str, tag_id: int, body: Tag, request: Request, owner=Depends(require_owner)):
        with writer(request.app.state.engine) as conn:
            require_action(conn, photo_id, owner, "canManageTags")
            try:
                changed = conn.exec_driver_sql("UPDATE photo_tags SET name=?,email=? WHERE photo_id=? AND id=?",
                                               (body.name, body.email, photo_id, tag_id))
            except IntegrityError:
                raise HTTPException(409, "Friend already tagged") from None
            if not changed.rowcount:
                raise HTTPException(404, "Tag not found")
        return Response(status_code=204)

    @router.delete("/api/photos/{photo_id}/tags/{tag_id}", status_code=204)
    def remove_tag(photo_id: str, tag_id: int, request: Request, owner=Depends(require_owner)):
        with writer(request.app.state.engine) as conn:
            require_action(conn, photo_id, owner, "canManageTags")
            if not conn.exec_driver_sql("DELETE FROM photo_tags WHERE photo_id=? AND id=?", (photo_id, tag_id)).rowcount:
                raise HTTPException(404, "Tag not found")
        return Response(status_code=204)

    @router.post("/api/photos/{photo_id}/comments", status_code=201)
    def comment(photo_id: str, body: Comment, request: Request, person=Depends(require_member)):
        with writer(request.app.state.engine) as conn:
            require_action(conn, photo_id, person, "canComment")
            if person["role"] == "visitor":
                enforce_limit(conn, request, "visitor-comment", VISITOR_COMMENTS_PER_WINDOW)
            comment_id = conn.exec_driver_sql(
                "INSERT INTO comments(photo_id,user_id,name,message) VALUES (?,?,?,?) RETURNING id",
                (photo_id, person["user_id"], person["name"], body.text),
            ).scalar_one()
        return {"id": comment_id}

    @router.patch("/api/photos/{photo_id}/comments-enabled", status_code=204)
    def toggle(photo_id: str, body: CommentSetting, request: Request, owner=Depends(require_owner)):
        with writer(request.app.state.engine) as conn:
            require_action(conn, photo_id, owner, "canToggleComments")
            conn.exec_driver_sql("UPDATE photos SET comments_enabled=? WHERE id=?", (body.enabled, photo_id))
        return Response(status_code=204)

    @router.post("/api/photos/{photo_id}/friend-upload", status_code=201)
    async def attach(photo_id: str, request: Request, person=Depends(require_member)):
        # Reject ineligible senders before reading or decoding the image.
        with request.app.state.engine.connect() as conn:
            require_action(conn, photo_id, person, "canAttach")
        return await upload(request, save_attachment, photo_id=photo_id, person=person)

    @router.patch("/api/content", dependencies=[Depends(require_owner)], status_code=204)
    def edit_content(body: ContentPatch, request: Request):
        with writer(request.app.state.engine) as conn:
            for key, title in body.pop("categories", {}).items():
                conn.exec_driver_sql("UPDATE categories SET title=? WHERE key=?", (title, key))
            for key, value in body.items():
                conn.exec_driver_sql("UPDATE site_content SET value=? WHERE key=?", (value, key))
        return Response(status_code=204)

    return router
