"""The letters to those who have not paid: who gets one, what it says, and the list of those that were written."""

from dataclasses import dataclass
from datetime import date, timedelta

from .accounts import FIRST_YEAR, Bill, accounts
from .club import Plot
from .files import day, rows, whole, write_rows
from .money import cents, show

FILE = "reminders.csv"
HEADING = ["date", "plot", "year", "letter", "fee", "deadline"]
WAIT = timedelta(days=14)
FEE = 500
LEAST = 200


@dataclass
class Letter:
    date: date
    plot: int
    year: int
    number: int
    fee: int
    deadline: date


@dataclass
class Reminder:
    """A letter that is to be written, with what it is about. The bill has the new fee in it."""
    letter: Letter
    plot: Plot
    bill: Bill


def load(folder, club):
    if not (folder / FILE).exists():
        return []
    return [
        Letter(day(on, where), club.plot(plot, where).number, whole(year, where), whole(number, where),
               cents(fee, where), day(deadline, where))
        for where, (on, plot, year, number, fee, deadline) in rows(folder / FILE, HEADING)
    ]


def due_reminders(club, payments, letters, today):
    """The letters that are to be written on this day."""
    years = [year for year in sorted(club.rates) if year >= FIRST_YEAR and club.rate(year).due + WAIT < today]
    found = []
    for account in accounts(club, years, payments, letters):
        sent = [letter for letter in letters if letter.plot == account.plot.number]
        for bill in account.bills:
            waiting = any(letter.year == bill.year and letter.deadline >= today for letter in sent)
            if bill.open < LEAST or waiting:
                continue
            fee = FEE if sent else 0
            bill.fees += fee
            letter = Letter(today, account.plot.number, bill.year, len(sent) + 1, fee, today + WAIT)
            found.append(Reminder(letter, account.plot, bill))
    return found


def write_letters(folder, reminders, letters):
    """Write the letters, and then put them on the list."""
    place = folder / "reminders"
    place.mkdir(exist_ok=True)
    for reminder in reminders:
        (place / name(reminder.letter)).write_text(text(reminder), encoding="utf-8")
    write_rows(folder / FILE, HEADING, [
        [letter.date, letter.plot, letter.year, letter.number, show(letter.fee), letter.deadline]
        for letter in [*letters, *(reminder.letter for reminder in reminders)]
    ])


def name(letter):
    return f"{letter.year}-plot-{letter.plot:02d}-letter-{letter.number}.txt"


def text(reminder):
    letter, plot, bill = reminder.letter, reminder.plot, reminder.bill
    lines = [(f"Bill, due {bill.due}", bill.amount), ("Fees", bill.fees), ("Paid", bill.paid), ("Open", bill.open)]
    return "\n".join([
        "The allotment club",
        str(letter.date),
        "",
        f"{plot.name}, plot {plot.number}",
        "",
        f"Bill of {bill.year}, reminder {letter.number}",
        "",
        *(f"{words:<30}{show(amount):>10}" for words, amount in lines),
        "",
        f"Payments up to {letter.date} are counted.",
        f"Please pay {show(bill.open)} by {letter.deadline}.",
        f'Write "Plot {plot.number}" in the text of the transfer.',
        "",
    ])
