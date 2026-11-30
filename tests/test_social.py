from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from io import BytesIO
from random import Random
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.exc import IntegrityError

from backend.accounts import provision
from backend.api import create_app
from backend.editions import CAPACITIES
from backend.images import MAX_BYTES
from backend.social import VISITOR_COMMENTS_PER_WINDOW
from gallery_support import BASE, PASSWORD, create_draft, enter


@pytest.fixture
def draft(owner, photograph):
    edition = create_draft(owner)
    paths = {}
    for category, capacity in CAPACITIES.items():
        for slot in range(1, capacity + 1):
            response = owner.put(f"{edition}/slots/{category}/{slot}", content=photograph)
            assert response.status_code == 200
            paths[category, slot] = "/api/photos/" + response.json()["id"]
    return edition, paths


def tag(owner, path, name="Friend", email=" FRIEND@example.TEST "):
    response = owner.post(path + "/tags", json={"name": name, "email": email})
    assert response.status_code == 201
    return path + "/tags/" + str(response.json()["id"])


def photos(client):
    return client.get("/api/gallery").json()["editions"][0]["photos"]


def test_permission_matrix(owner, tmp_path, photograph, draft):
    ed, paths = draft
    friends, interactions, everything = (paths[k, 1] for k in CAPACITIES)
    tag_url = tag(owner, friends)  # Created before account provisioning.
    assert owner.post(friends + "/tags", json={"name": "Other", "email": "friend@example.test"}).status_code == 409
    assert owner.post(interactions + "/tags", json={"name": "Test", "email": "x@example.test"}).status_code == 403
    assert owner.post(friends + "/comments", json={"text": "draft"}).status_code == 403
    assert owner.patch(everything + "/comments-enabled", json={"enabled": False}).status_code == 204
    assert owner.patch(friends + "/comments-enabled", json={"enabled": False}).status_code == 403

    with ExitStack() as stack:
        clients = {"owner": owner}
        for role in ("tagged", "untagged", "visitor"):
            client = stack.enter_context(TestClient(create_app(tmp_path), base_url=BASE))
            clients[role] = client
            if role == "visitor":
                enter(client, role)
            else:
                email = ("friend" if role == "tagged" else "unrelated") + "@example.test"
                provision(owner.app.state.engine, "friend", "Same name", email, PASSWORD)
                enter(client, "friend", email)
            assert client.post(friends + "/comments", json={"text": "hidden"}).status_code == 404
            assert client.post(friends + "/friend-upload", content=photograph).status_code == 404
        assert owner.post(ed + "/publish").status_code == 204

        for role, client in clients.items():
            is_owner = role == "owner"
            read = client.get("/api/gallery")
            assert ("friend@example.test" in read.text) == is_owner
            assert "unrelated@example.test" not in read.text
            assert read.json()["permissions"] == {"canManageEditions": is_owner, "canEditContent": is_owner}
            published = read.json()["editions"][0]["photos"]
            for category, can_comment in (("friends", role in {"owner", "tagged"}),
                                          ("interactions", True), ("everything", False)):
                path = paths[category, 1]
                can_attach = role == "tagged" and category == "friends"
                assert published[category][0]["permissions"] == {
                    "canComment": can_comment, "canAttach": can_attach,
                    "canManageTags": is_owner and category == "friends",
                    "canToggleComments": is_owner and category == "everything", "canReplaceImage": is_owner,
                }
                response = client.post(path + "/comments", json={"text": f"hello {role}"})
                assert response.status_code == (201 if can_comment else 403)
                if not can_attach:
                    assert client.post(path + "/friend-upload", content=photograph).status_code == 403
            if not is_owner:
                assert client.post(friends + "/tags", json={"name": "X", "email": "x@example.test"}).status_code == 403
                assert client.put(tag_url, json={"name": "X", "email": "x@example.test"}).status_code == 403
                assert client.delete(tag_url).status_code == 403
                assert client.patch(everything + "/comments-enabled", json={"enabled": True}).status_code == 403
        assert owner.patch(everything + "/comments-enabled", json={"enabled": True}).status_code == 204
        for role, client in clients.items():
            assert photos(client)["everything"][0]["permissions"]["canComment"]
            assert client.post(everything + "/comments", json={"text": " enabled "}).status_code == 201
        assert owner.patch(everything + "/comments-enabled", json={"enabled": False}).status_code == 204
        comments = photos(clients["visitor"])["everything"][0]["comments"]
        assert [c["name"] for c in comments] == ["Owner", "Same name", "Same name", "Guest"]
        assert all(c["text"] == "enabled" for c in comments)

        tagged = clients["tagged"]
        assert tagged.post(friends + "/comments", json={"text": "x", "role": "owner"}).status_code == 422
        for invalid in (" ", "\x00hidden"):
            assert tagged.post(friends + "/comments", json={"text": invalid}).status_code == 422
        assert tagged.post(friends + "/comments", json={"text": "x" * 1001}).status_code == 422
        assert tagged.post(friends + "/comments", json={"text": "x"}, headers={"x-csrf-token": ""}).status_code == 403
        assert tagged.post(friends + "/friend-upload", content=photograph, headers={"x-csrf-token": ""}).status_code == 403
        assert owner.put(tag_url, json={"name": "New friend", "email": "unrelated@example.test"}).status_code == 204
        assert tagged.post(friends + "/comments", json={"text": "lost tag"}).status_code == 403
        assert clients["untagged"].post(friends + "/comments", json={"text": "new tag"}).status_code == 201
        assert owner.delete(tag_url).status_code == 204
        photo = photos(tagged)["friends"][0]
        assert not photo["tags"] and len(photo["comments"]) == 3


def test_simultaneous_attachments_and_cleanup(owner, tmp_path, draft, monkeypatch):
    ed, paths = draft
    first, second = paths["friends", 1], paths["friends", 2]
    for path in (first, second):
        tag(owner, path)
    tag(owner, first, name="Second", email="second@example.test")
    assert owner.post(ed + "/publish").status_code == 204
    engine = owner.app.state.engine
    provision(engine, "friend", "Friend", "friend@example.test", PASSWORD)
    provision(engine, "friend", "Second", "second@example.test", PASSWORD)
    out = BytesIO()
    Image.frombytes("RGB", (100, 100), Random(7).randbytes(30000)).save(out, "PNG")
    image = out.getvalue()
    assert len(image) > 8192
    with TestClient(create_app(tmp_path), base_url=BASE) as a, TestClient(create_app(tmp_path), base_url=BASE) as b:
        enter(a, "friend")
        enter(b, "friend")
        assert a.post(first + "/friend-upload", content=b"invalid").status_code == 422
        assert a.post(first + "/friend-upload", content=image,
                      headers={"Content-Length": str(MAX_BYTES + 1)}).status_code == 413
        with monkeypatch.context() as patch:
            def fail(_fd):
                raise OSError("disposable disk failure")
            patch.setattr("backend.editions.os.fsync", fail)
            with pytest.raises(OSError):
                a.post(first + "/friend-upload", content=image)
        assert len(list((tmp_path / "images").iterdir())) == 40

        # Independent app instances have different upload limiters and SQLite connections.
        gate = Barrier(2)
        def attach(client):
            gate.wait(timeout=10)
            return client.post(first + "/friend-upload", content=image).status_code
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(attach, (a, b))) == [201, 409]
        with engine.begin() as conn, pytest.raises(IntegrityError):
            conn.exec_driver_sql("""INSERT INTO friend_uploads(photo_id,friend_id,name,media_key)
                                    SELECT photo_id,friend_id,name,lower(hex(randomblob(16))) FROM friend_uploads""")
        enter(b, "friend", "second@example.test")
        assert b.post(first + "/friend-upload", content=image).status_code == 201
        assert a.post(second + "/friend-upload", content=image).status_code == 201
        for path in (first, second):
            assert a.post(path + "/comments", json={"text": "keep until removal"}).status_code == 201
        before = photos(a)["friends"]
        assert len(before[0]["friendUploads"]) == 2 and not before[0]["permissions"]["canAttach"]
        assert a.get(before[1]["friendUploads"][0]["src"]).status_code == 200
        with TestClient(create_app(tmp_path), base_url=BASE) as reopened:
            enter(reopened, "visitor")
            assert reopened.get(before[0]["friendUploads"][0]["thumb"]).status_code == 200
        assert len(list((tmp_path / "images").iterdir())) == 46
        assert owner.put(first + "/image", content=image).status_code == 200
        after = photos(a)["friends"]
        assert after[0]["id"] != before[0]["id"] and after[1] == before[1]
        assert not any(after[0][key] for key in ("tags", "comments", "friendUploads"))
        for attachment in before[0]["friendUploads"]:
            assert a.get(attachment["src"]).status_code == a.get(attachment["thumb"]).status_code == 404
        assert len(list((tmp_path / "images").iterdir())) == 42
        with engine.connect() as conn:
            for table in ("photo_tags", "comments", "friend_uploads"):
                assert conn.exec_driver_sql(f"SELECT photo_id FROM {table}").scalars().all() == [before[1]["id"]]
        assert owner.delete(ed).status_code == 204
        assert a.get(before[1]["friendUploads"][0]["src"]).status_code == 404
        assert not list((tmp_path / "images").iterdir())
        with engine.connect() as conn:
            for table in ("photo_tags", "comments", "friend_uploads", "photo_media"):
                assert conn.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar_one() == 0
            assert not conn.exec_driver_sql("PRAGMA foreign_key_check").all()


def test_visitor_limit_survives_new_session(owner, tmp_path, draft):
    ed, paths = draft
    assert owner.post(ed + "/publish").status_code == 204
    path = paths["interactions", 1] + "/comments"
    with TestClient(create_app(tmp_path), base_url=BASE) as visitor:
        enter(visitor, "visitor")
        for _ in range(VISITOR_COMMENTS_PER_WINDOW):
            assert visitor.post(path, json={"text": "permitted"}).status_code == 201
        enter(visitor, "visitor")
        assert visitor.post(path, json={"text": "excess"}, headers={"X-Forwarded-For": "192.0.2.4"}).status_code == 429
        assert owner.post(path, json={"text": "owner"}).status_code == 201
        with owner.app.state.engine.begin() as conn:
            conn.exec_driver_sql("UPDATE rate_limits SET expires=0 WHERE action='visitor-comment'")
        assert visitor.post(path, json={"text": "new window"}).status_code == 201
        assert len(photos(visitor)["interactions"][0]["comments"]) == VISITOR_COMMENTS_PER_WINDOW + 2


def test_owner_content_persists_atomically(owner, tmp_path):
    edits = {"categories": {"friends": "People"}, "title": "Journal", "footer": "",
             "entryOwner": "Publisher", "entryFriend": "Friends", "entryVisitor": "Guest"}
    assert owner.patch("/api/content", json=edits).status_code == 204
    with TestClient(create_app(tmp_path), base_url=BASE) as anonymous:
        assert anonymous.get("/api/entry").json() == {
            k: edits[k] for k in ("title", "entryOwner", "entryFriend", "entryVisitor")
        }
        assert anonymous.get("/api/content").status_code == 401
    expected = owner.get("/api/content").json()
    assert expected == {**edits, "categories": {"friends": "People", "interactions": "Interactions",
                                                "everything": "Everything else"}}
    for invalid in ({"categories": {"new": "no"}}, {"categories": {"friends": " "}}, {"title": " "},
                    {"other": "field"}, {"footer": None}):
        assert owner.patch("/api/content", json={"entryOwner": "Invalid edit", **invalid}).status_code == 422
    with TestClient(create_app(tmp_path), base_url=BASE) as other:
        enter(other, "visitor")
        assert other.get("/api/content").json() == expected
        assert other.patch("/api/content", json=edits).status_code == 403
        provision(owner.app.state.engine, "friend", "Friend", "friend@example.test", PASSWORD)
        enter(other, "friend")
        assert other.patch("/api/content", json=edits).status_code == 403
        assert other.get("/api/content").json() == expected
    with owner.app.state.engine.connect() as conn:
        assert dict(conn.exec_driver_sql("SELECT key,capacity FROM categories").all()) == CAPACITIES


def test_deleted_attachment_preserves_media_still_referenced_by_draft(owner, tmp_path, photograph, draft):
    ed, paths = draft
    assert owner.post(ed + "/publish").status_code == 204
    private = create_draft(owner, day="2026-11-30")
    assert owner.put(private + "/slots/interactions/1", content=photograph).status_code == 200
    src = owner.get("/api/gallery").json()["draft"]["photos"]["interactions"][0]["src"]
    engine = owner.app.state.engine
    provision(engine, "friend", "Friend", "friend@example.test", PASSWORD)
    # Model a shared on-disk asset. Normal uploads generate fresh random keys.
    with engine.begin() as conn:
        conn.exec_driver_sql(
            """INSERT INTO friend_uploads(photo_id,friend_id,name,media_key)
               SELECT ?,id,name,? FROM users WHERE role='friend'""",
            (paths["friends", 1].split("/")[-1], src.split("/")[2]),
        )
    with TestClient(create_app(tmp_path), base_url=BASE) as visitor:
        enter(visitor, "visitor")
        assert visitor.get(src).status_code == 200
        assert owner.delete(ed).status_code == 204
        assert visitor.get(src).status_code == 404
        assert owner.get(src).status_code == 200
        assert len(list((tmp_path / "images").iterdir())) == 2
        assert owner.delete(private).status_code == 204
        assert not list((tmp_path / "images").iterdir())
