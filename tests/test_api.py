import time

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from backend.accounts import provision
from backend.api import SESSION, create_app, digest, require_owner

BASE = "https://gallery.test"
PASSWORD = "isolated-test-password"


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path)

    @app.get("/test/owner")
    def restricted(owner=Depends(require_owner)):
        return owner

    with TestClient(app, base_url=BASE) as c:
        yield c


def post(client, action, body=None):
    token = client.get("/api/session").json()["csrf"]
    return client.post("/api/auth/" + action, json=body, headers={"X-CSRF-Token": token})


@pytest.mark.parametrize("role", ["owner", "friend"])
def test_real_login(client, role):
    email = role + "@example.test"
    provision(client.app.state.engine, role, "Account", email, PASSWORD)
    body = {"role": role, "email": email.upper(), "password": PASSWORD}
    assert post(client, "login", dict(body, password="wrong")).status_code == 401
    assert post(client, "login", dict(body, role="owner" if role == "friend" else "friend")).status_code == 401
    response = post(client, "login", body)
    person = {"role": role, "name": "Account"}
    assert response.json()["session"] == person
    assert client.get("/api/session").json()["session"] == person
    assert client.get("/test/owner").status_code == (200 if role == "owner" else 403)
    assert response.headers["cache-control"] == "no-store"
    cookie = response.headers.get_list("set-cookie")[0]
    assert all(flag in cookie.lower() for flag in ["secure", "httponly", "samesite=strict", "path=/"])
    raw = client.cookies[SESSION]
    with client.app.state.engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT token_hash FROM sessions").scalar_one() == digest(raw)
    post(client, "visitor", {"name": "Guest"})
    assert client.cookies[SESSION] != raw
    with TestClient(create_app(client.app.state.engine.url.database.rsplit("/", 1)[0]), base_url=BASE) as other:
        other.cookies.set(SESSION, raw)
        assert other.get("/api/session").json()["session"] is None


def test_visitor_and_csrf(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/content").status_code == 401
    assert client.get("/test/owner").status_code == 401
    assert client.get("/").status_code == 404
    assert client.post("/api/auth/visitor", json={"name": "X"}).status_code == 403
    assert post(client, "visitor", {"name": "X", "role": "owner"}).status_code == 422
    assert post(client, "visitor", {"name": "   "}).status_code == 422
    assert post(client, "visitor", {"name": "x" * 9000}).status_code == 413
    assert post(client, "visitor", {"name": "  Guest  "}).json()["session"] == {"role": "visitor", "name": "Guest"}
    assert client.get("/test/owner").status_code == 403
    assert client.get("/api/content").json()["categories"]["friends"] == "Friends"
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": "x"}).status_code == 403
    raw = client.cookies[SESSION]
    assert post(client, "logout").status_code == 200
    client.cookies.set(SESSION, raw)
    assert client.get("/api/content").status_code == 401


def test_persistence_and_expiry(client, tmp_path):
    post(client, "visitor", {"name": "Visitor"})
    with TestClient(create_app(tmp_path), base_url=BASE) as fresh:
        assert fresh.get("/api/content").status_code == 401
        fresh.cookies.set(SESSION, client.cookies[SESSION], domain="gallery.test", path="/")
        assert fresh.get("/api/content").status_code == 200
        with fresh.app.state.engine.begin() as conn:
            conn.exec_driver_sql("UPDATE sessions SET expires=?", (int(time.time()) - 1,))
        assert fresh.get("/api/content").status_code == 401
        assert post(fresh, "visitor", {"name": "Again"}).status_code == 200


def test_login_throttled(client):
    body = {"role": "owner", "email": "missing@example.test", "password": "wrong"}
    for _ in range(10):
        assert post(client, "login", body).status_code == 401
    assert post(client, "login", body).status_code == 429
    response = post(client, "login", dict(body, password="private-value" * 30))
    assert response.status_code == 422
    assert "private-value" not in response.text
