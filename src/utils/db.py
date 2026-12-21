"""SQLite connection manager — single shared connection with WAL mode."""

import sqlite3
import logging
import os
from pathlib import Path

log = logging.getLogger(__name__)

_DB_PATH = Path(os.environ.get("PIPBOY_DB", Path.home() / ".pipboy" / "pipboy.db"))
_conn: sqlite3.Connection | None = None


def get_connection() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        _init_schema(_conn)
        log.info("Database opened at %s", _DB_PATH)
    return _conn


def close() -> None:
    global _conn
    if _conn:
        _conn.close()
        _conn = None


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            subcategory TEXT,
            weight REAL DEFAULT 0,
            value REAL DEFAULT 0,
            quantity INTEGER DEFAULT 1,
            equipped BOOLEAN DEFAULT 0,
            condition REAL DEFAULT 100,
            description TEXT,
            image_path TEXT,
            date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            date_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS equipment_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_name TEXT NOT NULL UNIQUE,
            item_id INTEGER,
            FOREIGN KEY (item_id) REFERENCES items(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS quests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            status TEXT DEFAULT 'active',
            priority INTEGER DEFAULT 0,
            due_date TEXT,
            date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            date_completed TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT,
            date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            date_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            lat REAL,
            lon REAL,
            description TEXT,
            date_added TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL UNIQUE,
            steps INTEGER DEFAULT 0,
            screen_time_minutes INTEGER DEFAULT 0,
            items_added INTEGER DEFAULT 0,
            quests_completed INTEGER DEFAULT 0
        );

        INSERT OR IGNORE INTO equipment_slots (slot_name) VALUES
            ('head'), ('torso'), ('legs'), ('feet'), ('hands'), ('accessory');
    """)
    conn.commit()
