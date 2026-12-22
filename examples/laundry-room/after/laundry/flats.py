"""The flats of the house, and how they sign in."""

import hashlib
import hmac
import re
import secrets

from .store import Refused, write


def _hash(code, salt):
    return hashlib.pbkdf2_hmac("sha256", code.encode(errors="replace"), bytes.fromhex(salt), 50_000).hex()


def add(db, number, code):
    """Add a flat, or give it a new code. A new code ends its old sessions."""
    if not 0 < number < 10**9 or not re.fullmatch("[0-9]{4}", code):
        raise Refused(400, "A flat needs a number from 1 on and a code of four digits.")
    salt = secrets.token_hex(16)
    with write(db):
        db.execute(
            "INSERT INTO flats (number, salt, code_hash) VALUES (?, ?, ?)"
            " ON CONFLICT (number) DO UPDATE SET salt = excluded.salt, code_hash = excluded.code_hash",
            (number, salt, _hash(code, salt)),
        )
        db.execute("DELETE FROM sessions WHERE flat = ?", (number,))


def exists(db, number):
    return db.execute("SELECT 1 FROM flats WHERE number = ?", (number,)).fetchone() is not None


def sign_in(db, number, code):
    """Return the token of a new session."""
    row = db.execute("SELECT * FROM flats WHERE number = ?", (number,)).fetchone()
    if row is None or not hmac.compare_digest(_hash(code, row["salt"]), row["code_hash"]):
        raise Refused(401, "The flat or the code is wrong.")
    token = secrets.token_urlsafe(24)
    with write(db):
        db.execute("INSERT INTO sessions (token, flat) VALUES (?, ?)", (token, number))
    return token


def sign_out(db, token):
    with write(db):
        db.execute("DELETE FROM sessions WHERE token = ?", (token,))


def signed_in(db, token):
    """The number of the flat that the session belongs to, or None."""
    row = db.execute("SELECT flat FROM sessions WHERE token = ?", (token,)).fetchone()
    return row["flat"] if row else None
