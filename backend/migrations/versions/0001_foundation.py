"""Accounts, sessions, authentication limits and initial gallery settings."""
import json

from alembic import op
from sqlalchemy import text

from backend.database import ROOT

revision = "0001_foundation"
down_revision = None


def upgrade():
    op.execute("""CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        display_name TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('owner', 'friend')),
        password_hash TEXT NOT NULL,
        active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1))
    )""")
    op.execute("CREATE UNIQUE INDEX single_owner ON users(role) WHERE role = 'owner'")
    op.execute("""CREATE TABLE sessions (
        token_hash TEXT PRIMARY KEY NOT NULL,
        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        visitor_name TEXT,
        expires_at INTEGER NOT NULL,
        CHECK ((user_id IS NULL) <> (visitor_name IS NULL))
    )""")
    op.execute("CREATE INDEX session_expiry ON sessions(expires_at)")
    op.execute("""CREATE TABLE auth_limits (
        client_key TEXT PRIMARY KEY NOT NULL,
        attempts INTEGER NOT NULL,
        expires_at INTEGER NOT NULL
    )""")
    op.execute("CREATE INDEX limit_expiry ON auth_limits(expires_at)")
    op.execute("""CREATE TABLE categories (
        key TEXT PRIMARY KEY NOT NULL,
        title TEXT NOT NULL,
        capacity INTEGER NOT NULL,
        CHECK ((key = 'friends' AND capacity = 10) OR
               (key IN ('interactions', 'everything') AND capacity = 5))
    )""")
    op.execute("CREATE TABLE site_content (key TEXT PRIMARY KEY NOT NULL, value TEXT NOT NULL)")
    defaults = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
    labels = defaults.pop("categories")
    connection = op.get_bind()
    connection.execute(text("INSERT INTO categories VALUES (:key, :title, :capacity)"), [
        {"key": key, "title": labels[key], "capacity": capacity}
        for key, capacity in (("friends", 10), ("interactions", 5), ("everything", 5))
    ])
    connection.execute(text("INSERT INTO site_content VALUES (:key, :value)"),
                       [{"key": key, "value": value} for key, value in defaults.items()])
