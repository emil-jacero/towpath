"""Splits the cost of a month and keeps the sheet: split.py <month> <cost in euros> < <the list of the month>"""
import re
import sys
from datetime import date
from pathlib import Path

SHEETS = Path(__file__).resolve().parent / "sheets"
MONTHS = 13


def read(text):
    return [(int(flat), int(times)) for flat, times in re.findall(r"^Flat (\d+): (\d+)$", text, re.M)]


def shares(times, cents):
    """What each flat pays. Together it is exactly the cost: what rounding leaves over goes to the first flat"""
    whole = sum(n for _, n in times)
    out = [(flat, cents * n // whole) for flat, n in times]
    first, pays = out[0]
    return [(first, pays + cents - sum(c for _, c in out)), *out[1:]]


def cents_of(cost):
    """The cost in cents, or None when it is no amount such as 84.50"""
    found = re.fullmatch(r"(\d+)(?:\.(\d\d?))?", cost)
    return int(found[1]) * 100 + int((found[2] or "0").ljust(2, "0")) if found else None


def fault(month, times, cents, today):
    """Why no sheet can be made, or nothing"""
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        return f"{month} is no month. Write it as 2026-03"
    if month > today.strftime("%Y-%m"):
        return f"{month} has not begun yet"   # a wrong year would also make all kept sheets too old
    if not sum(n for _, n in times):
        return f"The list of {month} is empty: nobody washed, or the list did not come. No sheet was made"
    if not cents:
        return "The cost has to be an amount over 0, such as 84.50"
    return None


def count(month):
    year, number = month.split("-")
    return int(year) * 12 + int(number)


def keep(month, text, sheets=SHEETS):
    """Writes the sheet of a month, and deletes those that are older than 13 months"""
    sheets.mkdir(exist_ok=True)
    (sheets / f"{month}.txt").write_text(text)
    for old in sheets.glob("????-??.txt"):
        if count(month) - count(old.stem) > MONTHS:
            old.unlink()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Write it as: split.py 2026-03 84.50 < <the list of the month>")
    month, cost = sys.argv[1:]
    times, cents = read(sys.stdin.read()), cents_of(cost)
    if why := fault(month, times, cents, date.today()):
        sys.exit(why)
    sheet = "".join(f"Flat {flat}: {pays / 100:.2f}\n" for flat, pays in shares(times, cents))
    if (SHEETS / f"{month}.txt").exists():
        print(f"The sheet of {month} was there already. This one takes its place", file=sys.stderr)
    keep(month, sheet)
    print(sheet, end="")
