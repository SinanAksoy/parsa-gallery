"""SQLite connection settings and explicit, serialized schema upgrades."""
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, event, text

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "0001_foundation"


def open_database(data_dir=None, *, initialize=False):
    location = data_dir or os.environ.get("GALLERY_DATA_DIR")
    if not location:
        raise ValueError("Set GALLERY_DATA_DIR to a private directory outside the checkout.")
    directory = Path(location).expanduser().resolve()
    database = directory / "gallery.db"
    if directory.is_relative_to(ROOT) or database.is_symlink():
        raise ValueError("Choose a private data directory outside the checkout.")
    if initialize:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        database.touch(mode=0o600, exist_ok=True)
    elif not database.is_file():
        raise ValueError("Initialize the database first with python -m backend.manage migrate.")

    engine = create_engine(URL.create("sqlite", database=str(database)),
                           connect_args={"check_same_thread": False, "timeout": 5})

    @event.listens_for(engine, "connect")
    def configure(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=5000")

    return engine


def migrate(engine):
    config = Config()
    config.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    with engine.connect() as connection:
        if connection.exec_driver_sql("PRAGMA journal_mode=WAL").scalar_one() != "wal":
            raise RuntimeError("SQLite WAL mode is required.")
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        connection.commit()


def check_schema(engine):
    with engine.connect() as connection:
        if connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() != SCHEMA_VERSION:
            raise RuntimeError("Update the gallery schema with python -m backend.manage migrate.")
