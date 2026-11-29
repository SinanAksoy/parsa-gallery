import json
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.accounts import NewAccount, provision
from backend.api import ATTEMPT_LIMIT, COOKIE, create_app, digest
from backend.database import ROOT, migrate, open_database


@pytest.fixture
def db(tmp_path):
    engine = open_database(tmp_path, initialize=True)
    migrate(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client(db, tmp_path):
    with TestClient(create_app(tmp_path), base_url="https://gallery.test") as browser:
        yield browser


def post(browser, action, **fields):
    csrf = browser.get("/api/session").json()["csrfToken"]
    return browser.post("/api/auth/" + action, json=fields, headers={"X-CSRF-Token": csrf})


def account(role, email=None):
    return NewAccount(role=role, name=role.title(), email=email or f"{role}@example.test",
                      password=secrets.token_urlsafe(16))


def credentials(user):
    return user.model_dump(exclude={"name"})


def test_migration_is_repeatable_and_preserves_edits(db):
    defaults = json.loads((ROOT / "content.json").read_text())
    with db.begin() as conn:
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar_one() == "wal"
        categories = conn.execute(text("SELECT key, title, capacity FROM categories")).all()
        assert {row.key: row.capacity for row in categories} == {"friends": 10, "interactions": 5, "everything": 5}
        assert {row.key: row.title for row in categories} == defaults.pop("categories")
        assert dict(conn.execute(text("SELECT key,value FROM site_content")).tuples().all()) == defaults
        conn.execute(text("UPDATE site_content SET value='Custom' WHERE key='title'"))
    migrate(db)
    with db.connect() as conn:
        assert conn.execute(text("SELECT value FROM site_content WHERE key='title'")).scalar_one() == "Custom"


def test_provisioning_constraints(db):
    owner = account("owner")
    provision(db, owner)
    with pytest.raises(IntegrityError):
        provision(db, account("owner", "another@example.test"))
    with pytest.raises(IntegrityError):
        provision(db, account("friend", owner.email.upper()))
    with db.connect() as conn:
        stored = conn.execute(text("SELECT password_hash FROM users")).scalar_one()
        assert stored.startswith("$argon2id$") and owner.password not in stored


@pytest.mark.parametrize("role", ["friend", "owner"])
def test_account_login_rotation_and_logout(db, client, role):
    user = account(role)
    provision(db, user)
    assert client.get("/api/health").json() == {"status": "ok"}
    before = client.get("/api/session")
    assert before.json()["session"] is None
    initial_cookie = client.cookies[COOKIE]
    fields = credentials(user)
    fields["email"] = fields["email"].upper()
    result = post(client, "login", **fields)
    assert result.status_code == 200
    assert result.json()["session"] == {"role": role, "name": role.title()}
    assert result.headers["cache-control"] == "no-store"
    cookie = result.headers["set-cookie"].lower()
    assert all(item in cookie for item in ("secure", "httponly", "samesite=lax", "path=/"))
    token = client.cookies[COOKIE]
    assert token != initial_cookie and token not in result.text
    assert result.json()["csrfToken"] != before.json()["csrfToken"]
    with db.connect() as conn:
        assert conn.execute(text("SELECT token_hash FROM sessions")).scalar_one() == digest(token)
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": before.json()["csrfToken"]}).status_code == 403
    assert client.get("/api/session").json() == result.json()
    assert post(client, "logout").status_code == 204
    client.cookies.set(COOKIE, token, domain="gallery.test", path="/")
    assert client.get("/api/session").json()["session"] is None


def test_denied_login_and_visitor_cannot_claim_privilege(db, client):
    user = account("friend")
    provision(db, user)
    fields = credentials(user)
    for invalid in ({"role": "owner"}, {"password": "incorrect"}, {"email": "absent@example.test"}):
        assert post(client, "login", **(fields | invalid)).status_code == 401
    assert post(client, "visitor", name="Guest", role="owner").status_code == 422
    assert post(client, "visitor", name="  ").status_code == 422
    assert post(client, "visitor", name="  Guest  ").json()["session"] == {"role": "visitor", "name": "Guest"}
    old_token = client.cookies[COOKIE]
    assert post(client, "login", **fields).status_code == 200
    with db.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM sessions WHERE token_hash=:old"),
                            {"old": digest(old_token)}).scalar_one() == 0


def test_session_expiry_deactivation_and_restart(db, client, tmp_path):
    user = account("owner")
    provision(db, user)
    identity = post(client, "login", **credentials(user)).json()
    with TestClient(create_app(tmp_path), base_url="https://gallery.test") as restarted:
        assert restarted.get("/api/session").json()["session"] is None
        restarted.cookies.update(client.cookies)
        assert restarted.get("/api/session").json() == identity
    with db.begin() as conn:
        conn.execute(text("UPDATE users SET active=0"))
    assert client.get("/api/session").json()["session"] is None
    assert post(client, "login", **credentials(user)).status_code == 401
    post(client, "visitor", name="Guest")
    with db.begin() as conn:
        conn.execute(text("UPDATE sessions SET expires_at=0"))
    assert client.get("/api/session").json()["session"] is None


def test_csrf_input_limits_and_private_errors(client):
    for route in ("login", "visitor", "logout"):
        fields = {"name": "Guest"} if route == "visitor" else {}
        assert client.post("/api/auth/" + route, json=fields).status_code == 403
    initial = client.get("/api/session").json()
    with TestClient(client.app, base_url="https://gallery.test") as other:
        other.get("/api/session")
        denied = other.post("/api/auth/visitor", json={"name": "Guest"},
                            headers={"X-CSRF-Token": initial["csrfToken"]})
        assert denied.status_code == 403
    secret = "s" * 257
    invalid = post(client, "login", role="owner", email="invalid", password=secret)
    assert invalid.status_code == 422 and secret not in invalid.text
    too_large = client.post("/api/auth/login", content=iter([b"x" * 4096] * 3))
    assert too_large.status_code == 413


def test_rate_limit_survives_restart_and_expires(db, client, tmp_path):
    fields = {"role": "friend", "email": "unknown@example.test", "password": "wrong"}
    for _ in range(ATTEMPT_LIMIT):
        assert post(client, "login", **fields).status_code == 401
    with TestClient(create_app(tmp_path), base_url="https://gallery.test") as restarted:
        limited = post(restarted, "login", **fields)
        assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
        assert post(restarted, "visitor", name="Guest").status_code == 200
    with db.begin() as conn:
        conn.execute(text("UPDATE auth_limits SET expires_at=0"))
    assert post(client, "login", **fields).status_code == 401


def test_refuse_repository_data():
    with pytest.raises(ValueError, match="outside the checkout"):
        open_database(ROOT / "data", initialize=True)


def test_provisioning_cli(monkeypatch, tmp_path, client):
    import sys

    from backend import manage

    user = account("owner")
    answers = iter([user.email, user.name])
    monkeypatch.setenv("GALLERY_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(sys, "argv", ["backend.manage", "create-account", "owner"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr(manage, "getpass", lambda prompt: user.password)
    manage.main()
    assert post(client, "login", **credentials(user)).json()["session"]["role"] == "owner"
