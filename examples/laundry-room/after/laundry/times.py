"""The times of the laundry room, on the clock of the house."""

from datetime import date, datetime

SLOTS = ("07-10", "10-13", "13-16", "16-19", "19-22")
DAYS_AHEAD = 14


def starts(day, slot):
    """The moment at which a time starts."""
    return datetime.fromisoformat(f"{day}T{slot[:2]}:00")


def is_day(text):
    """Whether the text is a day in the form 2026-03-04."""
    try:
        return date.fromisoformat(text).isoformat() == text
    except (TypeError, ValueError):
        return False


def is_time(day, slot):
    """Whether day and slot name a time of the laundry room."""
    return is_day(day) and slot in SLOTS
