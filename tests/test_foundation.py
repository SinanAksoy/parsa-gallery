import json

import pytest
from sqlalchemy.exc import IntegrityError

from backend.accounts import hasher, provision
from backend.db import ROOT, data_directory, migrate, open_database


def test_foundation(tmp_path):
    engine = open_database(tmp_path)
    migrate(engine)
    provision(engine, "owner", "Photographer", "  OWNER@EXAMPLE.TEST ", "temporary test phrase")
    for role, email in [("owner", "another@example.test"), ("friend", "owner@example.test")]:
        with pytest.raises(IntegrityError):
            provision(engine, role, "Account", email, "temporary test phrase")
    engine.dispose()
    engine = open_database(tmp_path)
    migrate(engine)
    with engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA user_version").scalar() == 1
        assert conn.exec_driver_sql("PRAGMA journal_mode").scalar() == "wal"
        assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        email, encoded = conn.exec_driver_sql("SELECT email,password_hash FROM users").one()
        assert email == "owner@example.test"
        assert encoded.startswith("$argon2id$") and hasher.verify(encoded, "temporary test phrase")
        defaults = json.loads((ROOT / "content.json").read_text())
        assert dict(conn.exec_driver_sql("SELECT key,title FROM categories").all()) == defaults.pop("categories")
        assert dict(conn.exec_driver_sql("SELECT key,value FROM site_content").all()) == defaults
        assert dict(conn.exec_driver_sql("SELECT key,capacity FROM categories").all()) == {
            "friends": 10, "interactions": 5, "everything": 5,
        }
    engine.dispose()


def test_private_directory(tmp_path):
    with pytest.raises(ValueError):
        data_directory(ROOT / "data")
    tmp_path.chmod(0o755)
    with pytest.raises(ValueError):
        data_directory(tmp_path)
