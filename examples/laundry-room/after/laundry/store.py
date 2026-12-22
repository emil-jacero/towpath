"""The database: one SQLite file."""

import sqlite3
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS flats (
    number INTEGER PRIMARY KEY,
    salt TEXT NOT NULL,
    code_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    flat INTEGER NOT NULL REFERENCES flats (number)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flat INTEGER NOT NULL REFERENCES flats (number),
    day TEXT NOT NULL,
    slot TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'booked',
    made_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_flat_per_time
    ON bookings (day, slot) WHERE state = 'booked';
CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    from_flat INTEGER NOT NULL REFERENCES flats (number),
    to_flat INTEGER REFERENCES flats (number),
    offered_id INTEGER NOT NULL REFERENCES bookings (id),
    wanted_id INTEGER REFERENCES bookings (id),
    until TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'open',
    seen INTEGER NOT NULL DEFAULT 0
);
"""


class Refused(Exception):
    """The house rules say no. The message is shown to the person."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def connect(path):
    db = sqlite3.connect(path, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    return db


def prepare(path):
    """Create the tables that are missing."""
    db = connect(path)
    db.executescript(SCHEMA)
    db.close()


@contextmanager
def write(db):
    """Take the write lock first, so that what we check still holds when we write."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")
