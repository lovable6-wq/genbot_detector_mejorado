import sqlite3, os
from config import DATABASE_PATH

def connect():
    os.makedirs(os.path.dirname(DATABASE_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS inventory(
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          platform TEXT NOT NULL, kind TEXT NOT NULL,
          payload TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          used INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_inventory ON inventory(platform,kind,used);
        CREATE TABLE IF NOT EXISTS channels(
          platform TEXT PRIMARY KEY, channel_id INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS drops_log(
          id INTEGER PRIMARY KEY AUTOINCREMENT, platform TEXT, channel_id INTEGER,
          count INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """)
