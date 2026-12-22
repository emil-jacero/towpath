"""Offers: a flat gives one of its times away, or asks to swap it."""

from datetime import datetime, timedelta

from . import bookings, flats
from .store import Refused, write
from .times import is_time, starts

NOTICE = timedelta(hours=2)


def offer(db, flat, booking_id, now, to_flat=None, swap_for=None):
    """Offer a time to one flat, to the whole house, or for the time `swap_for`, a day and a slot."""
    if swap_for and not is_time(*swap_for):
        raise Refused(400, "There is no such time.")
    with write(db):
        offered = bookings.held(db, booking_id)
        if offered is None or offered["flat"] != flat:
            raise Refused(404, "You have no such time.")
        until = starts(offered["day"], offered["slot"]) - NOTICE
        wanted = None
        if swap_for:
            wanted = bookings.at(db, *swap_for)
            if wanted is None:
                raise Refused(409, "Nobody has that time.")
            if wanted["flat"] == flat:
                raise Refused(409, "You have that time already.")
            to_flat = wanted["flat"]
            until = min(until, starts(wanted["day"], wanted["slot"]) - NOTICE)
        elif to_flat == flat:
            raise Refused(409, "That is your own flat.")
        elif to_flat is not None and not flats.exists(db, to_flat):
            raise Refused(404, f"There is no flat {to_flat}.")
        if until <= now:
            raise Refused(409, "It is too late. An offer ends two hours before the time starts.")
        if db.execute("SELECT 1 FROM offers WHERE offered_id = ? AND state = 'open'", (booking_id,)).fetchone():
            raise Refused(409, "That time stands in an open offer already.")
        cursor = db.execute(
            "INSERT INTO offers (from_flat, to_flat, offered_id, wanted_id, until) VALUES (?, ?, ?, ?, ?)",
            (flat, to_flat, booking_id, wanted and wanted["id"], until.isoformat()),
        )
        return dict(db.execute("SELECT * FROM offers WHERE id = ?", (cursor.lastrowid,)).fetchone())


def accept(db, flat, offer_id, now):
    """Say yes: the time changes hands, and in a swap both times do."""
    with write(db):
        row = _open(db, offer_id, now)
        if row["from_flat"] == flat or row["to_flat"] not in (None, flat):
            raise Refused(403, "That offer is not for you.")
        offered = bookings.held(db, row["offered_id"])
        wanted = bookings.held(db, row["wanted_id"])
        if offered is None or (row["wanted_id"] and wanted is None):
            raise Refused(409, "That time has changed hands.")
        if wanted is None and len(bookings.upcoming(db, flat, now)) >= bookings.MOST:
            raise Refused(409, "You have two times already. Cancel one of them first.")
        db.execute("UPDATE offers SET state = 'accepted', to_flat = ? WHERE id = ?", (flat, offer_id))
        bookings.move(db, offered, flat, now)
        if wanted:
            bookings.move(db, wanted, row["from_flat"], now)
        bookings.end_offers(db, offered["id"])


def decline(db, flat, offer_id, now):
    with write(db):
        row = _open(db, offer_id, now)
        if row["to_flat"] is None:
            raise Refused(409, "An offer to the whole house cannot be declined.")
        db.execute("UPDATE offers SET state = 'declined' WHERE id = ?", (offer_id,))


def take_back(db, flat, offer_id, now):
    with write(db):
        if _open(db, offer_id, now)["from_flat"] != flat:
            raise Refused(403, "That offer is not yours.")
        db.execute("UPDATE offers SET state = 'taken back' WHERE id = ?", (offer_id,))


def overview(db, flat, now):
    """The open offers of a flat, those that it can answer, and the answers that it has not seen."""
    mine, to_me = [], []
    for row in _rows(db, "offers.state = 'open' ORDER BY until, offers.id"):
        if datetime.fromisoformat(row["until"]) <= now:
            continue
        if row["from_flat"] == flat:
            mine.append(_show(row, to_flat=row["to_flat"]))
        elif row["to_flat"] in (None, flat):
            to_me.append(_show(row, from_flat=row["from_flat"], to_flat=row["to_flat"]))
    answers = [
        {**_show(row, to_flat=row["to_flat"]), "answer": row["state"]}
        for row in _rows(
            db, "from_flat = ? AND offers.state IN ('accepted', 'declined') AND NOT seen ORDER BY offers.id", flat
        )
    ]
    return {"mine": mine, "to_me": to_me, "answers": answers}


def saw(db, flat, numbers):
    """Remember that a flat has seen the answers to these offers."""
    with write(db):
        for number in numbers:
            db.execute(
                "UPDATE offers SET seen = 1 WHERE id = ? AND from_flat = ? AND state IN ('accepted', 'declined')",
                (number, flat),
            )


def _open(db, offer_id, now):
    row = db.execute("SELECT * FROM offers WHERE id = ?", (offer_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such offer.")
    if row["state"] != "open":
        raise Refused(409, "That offer is closed.")
    if datetime.fromisoformat(row["until"]) <= now:
        raise Refused(409, "That offer has run out.")
    return row


def _rows(db, condition, *values):
    return db.execute(
        "SELECT offers.*, offered.day AS day, offered.slot AS slot, wanted.day AS wanted_day, wanted.slot AS wanted_slot"
        " FROM offers JOIN bookings AS offered ON offered.id = offered_id"
        " LEFT JOIN bookings AS wanted ON wanted.id = wanted_id"
        f" WHERE {condition}",
        values,
    ).fetchall()


def _show(row, **other):
    """An offer as a flat may see it. The other flat of a swap has no name before the yes."""
    shown = {"id": row["id"], "offered": {"day": row["day"], "slot": row["slot"]}, "until": row["until"]}
    if row["wanted_id"]:
        shown["wanted"] = {"day": row["wanted_day"], "slot": row["wanted_slot"]}
    if not row["wanted_id"] or row["state"] == "accepted":
        shown.update(other)
    return shown
