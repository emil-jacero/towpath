"""The bookings, and the rules of the house for them."""

from datetime import timedelta

from .store import Refused, write
from .times import DAYS_AHEAD, SLOTS, is_time, starts

MOST = 2


def upcoming(db, flat, now):
    """The times that a flat holds and that have not started, the next one first."""
    rows = db.execute(
        "SELECT * FROM bookings WHERE flat = ? AND state = 'booked' ORDER BY day, slot", (flat,)
    )
    return [row for row in rows if starts(row["day"], row["slot"]) > now]


def book(db, flat, day, slot, now):
    if not is_time(day, slot):
        raise Refused(400, "There is no such time.")
    if starts(day, slot) <= now:
        raise Refused(409, "That time has started already.")
    if starts(day, slot).date() > now.date() + timedelta(days=DAYS_AHEAD):
        raise Refused(409, f"A time can be booked {DAYS_AHEAD} days ahead, and not earlier.")
    with write(db):
        if at(db, day, slot):
            raise Refused(409, "That time is taken.")
        if len(upcoming(db, flat, now)) >= MOST:
            raise Refused(409, "You have two times already. Cancel one of them first.")
        cursor = db.execute(
            "INSERT INTO bookings (flat, day, slot, made_at) VALUES (?, ?, ?, ?)",
            (flat, day, slot, now.isoformat()),
        )
        return cursor.lastrowid


def cancel(db, flat, booking_id, now):
    with write(db):
        row = held(db, booking_id)
        if row is None or row["flat"] != flat:
            raise Refused(404, "You have no such time.")
        if starts(row["day"], row["slot"]) <= now:
            raise Refused(409, "That time has started already.")
        db.execute("UPDATE bookings SET state = 'cancelled' WHERE id = ?", (booking_id,))
        end_offers(db, booking_id)


def move(db, booking, flat, now):
    """Close a booking and give its time to another flat. Call it inside a `write`."""
    db.execute("UPDATE bookings SET state = 'moved' WHERE id = ?", (booking["id"],))
    db.execute(
        "INSERT INTO bookings (flat, day, slot, made_at) VALUES (?, ?, ?, ?)",
        (flat, booking["day"], booking["slot"], now.isoformat()),
    )


def end_offers(db, booking_id):
    """End the open offers with this booking, on either side. Call it inside a `write`."""
    db.execute(
        "UPDATE offers SET state = 'ended' WHERE state = 'open' AND ? IN (offered_id, wanted_id)", (booking_id,)
    )


def held(db, booking_id):
    """The booking with this number, if it still holds its time."""
    return db.execute(
        "SELECT * FROM bookings WHERE id = ? AND state = 'booked'", (booking_id,)
    ).fetchone()


def at(db, day, slot):
    """The booking that holds this time, or None."""
    return db.execute(
        "SELECT * FROM bookings WHERE day = ? AND slot = ? AND state = 'booked'", (day, slot)
    ).fetchone()


def week(db, flat, first, now):
    """Seven days from `first` on, as this flat may see them."""
    days = [(first + timedelta(days=n)).isoformat() for n in range(7)]
    holders = {
        (row["day"], row["slot"]): row["flat"]
        for row in db.execute(
            "SELECT * FROM bookings WHERE state = 'booked' AND day BETWEEN ? AND ?", (days[0], days[-1])
        )
    }

    def state(day, slot):
        holder = holders.get((day, slot))
        if starts(day, slot) <= now:
            return "past"
        if holder is not None:
            return "yours" if holder == flat else "taken"
        if starts(day, slot).date() > now.date() + timedelta(days=DAYS_AHEAD):
            return "later"
        return "free"

    return [
        {"day": day, "times": [{"slot": slot, "state": state(day, slot)} for slot in SLOTS]}
        for day in days
    ]


def month(db, name):
    """How many times each flat held in a month such as 2026-03."""
    return db.execute(
        "SELECT flat, COUNT(*) AS times FROM bookings"
        " WHERE state != 'cancelled' AND substr(day, 1, 7) = ? GROUP BY flat ORDER BY flat",
        (name,),
    ).fetchall()
