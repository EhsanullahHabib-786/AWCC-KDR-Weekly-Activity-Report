"""SQLite connection, schema creation, settings and backup helpers."""
import sqlite3
from pathlib import Path

from app.paths import db_path, resource_path
from app.db.seed_data import ITEMS


def connect(path=None) -> sqlite3.Connection:
    path = Path(path) if path else db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    init_schema(conn)
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    sql = resource_path("app/db/schema.sql").read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.execute("PRAGMA foreign_keys = ON")
    if conn.execute("SELECT COUNT(*) FROM item_catalog").fetchone()[0] == 0:
        conn.executemany("INSERT OR IGNORE INTO item_catalog(name, category, unit) VALUES (?,?,?)", ITEMS)
    conn.commit()


def get_setting(conn, key, default=""):
    row = conn.execute("SELECT value FROM app_settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, key, value) -> None:
    conn.execute("INSERT INTO app_settings(key,value) VALUES(?,?) "
                 "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
    conn.commit()


def backup_to(conn: sqlite3.Connection, dest) -> None:
    dest_conn = sqlite3.connect(str(dest))
    try:
        conn.backup(dest_conn)
    finally:
        dest_conn.close()
