from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.exc import IntegrityError

from backend.accounts import provision
from backend.api import create_app
from backend import editions
from backend.images import MAX_BYTES

BASE = "https://gallery.test"
PASSWORD = "disposable-test-password"


def enter(client, role):
    csrf = client.get("/api/session").json()["csrf"]
    if role == "visitor":
        path, body = "visitor", {"name": "Guest"}
    else:
        path, body = "login", {"role": role, "email": role + "@example.test", "password": PASSWORD}
    response = client.post("/api/auth/" + path, json=body, headers={"x-csrf-token": csrf})
    assert response.status_code == 200
    client.headers["x-csrf-token"] = response.json()["csrf"]


@pytest.fixture
def owner(tmp_path):
    with TestClient(create_app(tmp_path), base_url=BASE) as client:
        provision(client.app.state.engine, "owner", "Owner", "owner@example.test", PASSWORD)
        enter(client, "owner")
        yield client


@pytest.fixture
def photograph():
    out = BytesIO()
    Image.new("RGB", (60, 40), "purple").save(out, "JPEG")
    return out.getvalue()


def create_draft(owner, day="2026-11-29"):
    result = owner.post("/api/editions/draft", json={"date": day})
    assert result.status_code == 201
    return "/api/editions/" + result.json()["id"]


def test_publication_lifecycle(owner, tmp_path, photograph):
    ed = create_draft(owner)
    assert owner.post("/api/editions/draft", json={"date": "2026-11-30"}).status_code == 409
    assert owner.patch(ed, json={"date": "2026-02-30"}).status_code == 422
    assert owner.patch(ed, json={"date": "2026-11-26"}).status_code == 204
    with TestClient(create_app(tmp_path), base_url=BASE) as visitor:
        assert visitor.get("/api/gallery").status_code == 401
        enter(visitor, "visitor")
        empty = {"editions": [], "draft": None}
        assert visitor.get("/api/gallery").json() == empty
        for cat, capacity in editions.CAPACITIES.items():
            for slot in range(1, capacity + 1):
                if cat == "everything" and slot == 5:
                    assert owner.post(ed + "/publish").status_code == 409
                    assert visitor.get("/api/gallery").json() == empty
                assert owner.put(f"{ed}/slots/{cat}/{slot}", content=photograph).status_code == 200
        draft = owner.get("/api/gallery").json()["draft"]
        photo = draft["photos"]["friends"][0]
        assert draft["date"] == "2026-11-26"
        assert visitor.get(photo["src"]).status_code == 404
        thumb = owner.get(photo["thumb"])
        assert thumb.headers["content-type"] == "image/webp"
        assert Image.open(BytesIO(thumb.content)).format == "WEBP"

        # Missing derivatives must prevent publication even with 20 occupied slots.
        thumb_file = tmp_path / "images" / (photo["thumb"].split("/")[2] + ".thumb.webp")
        thumb_file.unlink()
        assert owner.post(ed + "/publish").status_code == 409
        thumb_file.write_bytes(b"damaged derivative")
        assert owner.post(ed + "/publish").status_code == 409
        assert visitor.get("/api/gallery").json() == empty
        assert owner.put(ed + "/slots/friends/1", content=photograph).json()["id"] == photo["id"]

        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: owner.post(ed + "/publish").status_code, range(2)))
        assert sorted(results) == [204, 409]
        assert owner.patch(ed, json={"date": "2026-11-25"}).status_code == 409
        assert owner.put(ed + "/slots/friends/1", content=photograph).status_code == 409
        assert owner.post("/api/editions/draft", json={"date": draft["date"]}).status_code == 409
        public = visitor.get("/api/gallery").json()
        assert public["draft"] is None and len(public["editions"]) == 1
        photos = public["editions"][0]["photos"]
        assert all(len(photos[c]) == n and all(photos[c]) for c, n in editions.CAPACITIES.items())
        photo = photos["friends"][0]
        assert visitor.get(photo["src"]).status_code == 200
        changed = owner.put(f"/api/photos/{photo['id']}/image", content=photograph)
        assert changed.status_code == 200 and changed.json()["id"] != photo["id"]
        assert visitor.get(photo["src"]).status_code == 404
        assert len(list((tmp_path / "images").iterdir())) == 40
        latest = visitor.get("/api/gallery").json()["editions"][0]["photos"]["friends"][0]
        assert visitor.get(latest["thumb"]).status_code == 200
        newer = create_draft(owner)
        assert owner.patch(newer, json={"date": draft["date"]}).status_code == 409
        assert owner.delete(ed).status_code == 204
        assert visitor.get(latest["thumb"]).status_code == 404
        assert visitor.get("/api/gallery").json() == empty
        assert not list((tmp_path / "images").iterdir())
        assert owner.delete(ed).status_code == 404


@pytest.mark.parametrize("role", ["visitor", "friend"])
def test_restricted_operations(owner, tmp_path, role, photograph):
    ed = create_draft(owner)
    put = ed + "/slots/friends/1"
    photo_id = owner.put(put, content=photograph).json()["id"]
    src = owner.get("/api/gallery").json()["draft"]["photos"]["friends"][0]["src"]
    with TestClient(create_app(tmp_path), base_url=BASE) as other:
        assert other.get(src).status_code == 401
        if role == "friend":
            provision(owner.app.state.engine, role, "Friend", "friend@example.test", PASSWORD)
        enter(other, role)
        assert other.post("/api/editions/draft", json={"date": "2026-12-01"}).status_code == 403
        assert other.patch(ed, json={"date": "2026-12-01"}).status_code == 403
        assert other.put(put, content=photograph).status_code == 403
        assert other.put(f"/api/photos/{photo_id}/image", content=photograph).status_code == 403
        assert other.post(ed + "/publish").status_code == 403
        assert other.delete(ed).status_code == 403
        assert other.get(src).status_code == 404
        assert other.get("/api/gallery").json() == {"draft": None, "editions": []}
    assert owner.put(put, content=photograph, headers={"x-csrf-token": ""}).status_code == 403


def test_invalid_slots_bytes_and_media_paths(owner, tmp_path, photograph):
    ed = create_draft(owner)
    for invalid in ("friends/0", "friends/11", "interactions/6", "everything/-1", "extra/1"):
        assert owner.put(ed + "/slots/" + invalid, content=photograph).status_code == 422
    with owner.app.state.engine.begin() as conn:
        for category, slot in (("everything", 6), ("bad", 1), ("friends", 0)):
            with pytest.raises(IntegrityError):
                conn.exec_driver_sql(
                    """INSERT INTO photos(edition_id,category,slot,media_key,display_sha256,thumb_sha256)
                       VALUES (?,?,?,?,zeroblob(32),zeroblob(32))""",
                    (ed.rsplit("/", 1)[1], category, slot, "0" * 32),
                )
    put = ed + "/slots/interactions/1"
    for invalid in (b"", b"damaged image", photograph[:40]):
        assert owner.put(put, content=invalid).status_code == 422
    assert owner.put(put, content=photograph, headers={"content-length": str(MAX_BYTES + 1)}).status_code == 413
    assert owner.get("/media/%2E%2E%2Fgallery.db/thumb").status_code == 404
    assert not list((tmp_path / "images").iterdir())


def test_interrupted_upload_and_reopen(tmp_path, photograph, monkeypatch):
    with TestClient(create_app(tmp_path), base_url=BASE) as owner:
        provision(owner.app.state.engine, "owner", "Owner", "owner@example.test", PASSWORD)
        enter(owner, "owner")
        ed = create_draft(owner)
        put = ed + "/slots/everything/3"
        assert owner.put(put, content=photograph).status_code == 200
        draft = owner.get("/api/gallery").json()["draft"]
        files = set((tmp_path / "images").iterdir())
        def fail(_fd):
            raise OSError("simulated storage failure")
        with monkeypatch.context() as patch:
            patch.setattr(editions.os, "fsync", fail)
            with pytest.raises(OSError):
                owner.put(put, content=photograph)
        assert set((tmp_path / "images").iterdir()) == files
        assert owner.get("/api/gallery").json()["draft"] == draft

    orphan = tmp_path / "images" / ("0" * 32 + ".display.webp")
    orphan.write_bytes(b"interrupted write")
    with TestClient(create_app(tmp_path), base_url=BASE) as reopened:
        enter(reopened, "owner")
        assert reopened.get("/api/gallery").json()["draft"] == draft
        assert reopened.get(draft["photos"]["everything"][2]["src"]).status_code == 200
        assert set((tmp_path / "images").iterdir()) == files
