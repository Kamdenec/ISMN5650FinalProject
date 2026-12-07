"""Data tier: all SQLite access lives here."""
import os
import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS restaurants (
    place_id       TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    address        TEXT,
    added_at       TEXT NOT NULL DEFAULT (datetime('now')),
    last_refreshed TEXT
);
CREATE TABLE IF NOT EXISTS snapshots (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    place_id     TEXT NOT NULL REFERENCES restaurants(place_id) ON DELETE CASCADE,
    captured_at  TEXT NOT NULL DEFAULT (datetime('now')),
    rating       REAL,
    review_count INTEGER
);
CREATE TABLE IF NOT EXISTS reviews (
    review_id    TEXT PRIMARY KEY,
    place_id     TEXT NOT NULL REFERENCES restaurants(place_id) ON DELETE CASCADE,
    author       TEXT,
    rating       INTEGER NOT NULL,
    text         TEXT,
    publish_time TEXT NOT NULL,
    captured_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_reviews_place ON reviews(place_id, publish_time);
CREATE INDEX IF NOT EXISTS idx_snapshots_place ON snapshots(place_id, captured_at);
"""


def _path():
    return os.environ.get("DATABASE_PATH", "reputation.db")


@contextmanager
def connect():
    conn = sqlite3.connect(_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.executescript(SCHEMA)


# ---- CREATE / UPDATE -------------------------------------------------------
def save_place(details):
    """Upsert the restaurant, add a new rating snapshot, and add any new reviews."""
    with connect() as conn:
        conn.execute(
            """INSERT INTO restaurants (place_id, name, address, last_refreshed)
               VALUES (?, ?, ?, datetime('now'))
               ON CONFLICT(place_id) DO UPDATE SET
                   name = excluded.name,
                   address = excluded.address,
                   last_refreshed = datetime('now')""",
            (details["place_id"], details["name"], details["address"]),
        )
        conn.execute(
            "INSERT INTO snapshots (place_id, rating, review_count) VALUES (?, ?, ?)",
            (details["place_id"], details["rating"], details["review_count"]),
        )
        new_reviews = 0
        for r in details["reviews"]:
            cur = conn.execute(
                """INSERT OR IGNORE INTO reviews
                   (review_id, place_id, author, rating, text, publish_time)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (r["review_id"], details["place_id"], r["author"],
                 r["rating"], r["text"], r["publish_time"]),
            )
            new_reviews += cur.rowcount
        return new_reviews


# ---- READ ------------------------------------------------------------------
def list_restaurants():
    with connect() as conn:
        rows = conn.execute(
            """SELECT r.*, s.rating, s.review_count
               FROM restaurants r
               LEFT JOIN snapshots s ON s.id = (
                   SELECT id FROM snapshots WHERE place_id = r.place_id
                   ORDER BY captured_at DESC, id DESC LIMIT 1)
               ORDER BY r.name"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_restaurant(place_id):
    with connect() as conn:
        row = conn.execute("SELECT * FROM restaurants WHERE place_id = ?", (place_id,)).fetchone()
        return dict(row) if row else None


def get_snapshots(place_id):
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM snapshots WHERE place_id = ? ORDER BY captured_at, id", (place_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_reviews(place_id):
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM reviews WHERE place_id = ? ORDER BY publish_time", (place_id,)
        ).fetchall()
        return [dict(r) for r in rows]


# ---- DELETE ----------------------------------------------------------------
def delete_restaurant(place_id):
    with connect() as conn:
        conn.execute("DELETE FROM restaurants WHERE place_id = ?", (place_id,))
