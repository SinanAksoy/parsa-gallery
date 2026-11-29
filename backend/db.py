"""SQLite storage and ordered transactional migrations."""
import json
import os
import sqlite3
from pathlib import Path

from sqlalchemy import URL, create_engine, event

ROOT = Path(__file__).resolve().parents[1]


def data_directory(path=None):
    configured = path or os.environ.get("GALLERY_DATA_DIR")
    if not configured:
        raise ValueError("Set GALLERY_DATA_DIR to a private directory outside the checkout")
    path = Path(configured).expanduser().resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("Gallery data must be outside the checkout")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise ValueError("Gallery data directory must be owned by the runtime user and mode 0700")
    return path


def open_database(path=None):
    file = data_directory(path) / "gallery.db"
    engine = create_engine(URL.create("sqlite", database=str(file)), connect_args={"timeout": 5})

    @event.listens_for(engine, "connect")
    def configure(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def migrate(engine):
    files = sorted((ROOT / "backend/migrations").glob("*.sql"))
    with engine.connect() as conn:
        if conn.exec_driver_sql("PRAGMA journal_mode=WAL").scalar() != "wal":
            raise RuntimeError("SQLite WAL unavailable")
        conn.exec_driver_sql("BEGIN IMMEDIATE")
        version = conn.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version > len(files):
            raise RuntimeError("Database schema is newer than this application")
        for number, file in enumerate(files, 1):
            if int(file.name.split("_")[0]) != number:
                raise RuntimeError("Missing or unordered migration")
            if number <= version:
                continue
            statement = ""
            for line in file.read_text().splitlines(True):
                statement += line
                if sqlite3.complete_statement(statement):
                    conn.exec_driver_sql(statement)
                    statement = ""
            if statement.strip():
                raise RuntimeError("Incomplete migration")
            if number == 1:
                content = json.loads((ROOT / "content.json").read_text())
                titles = content.pop("categories")
                for key, capacity in (("friends", 10), ("interactions", 5), ("everything", 5)):
                    conn.exec_driver_sql("INSERT INTO categories VALUES (?,?,?)", (key, capacity, titles[key]))
                conn.exec_driver_sql("INSERT INTO site_content VALUES (?,?)", list(content.items()))
            conn.exec_driver_sql(f"PRAGMA user_version={number}")
        conn.commit()
