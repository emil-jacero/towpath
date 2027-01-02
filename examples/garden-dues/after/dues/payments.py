"""The payments that came in, each with a number and the plot that it is for."""

import re
from dataclasses import dataclass
from datetime import date

from .files import Refused, day, rows, whole, write_rows
from .money import cents, show

FILE = "payments.csv"
HEADING = ["number", "date", "payer", "text", "amount", "plot"]
PLOT = re.compile(r"\bplot\s*([0-9]+)\b", re.IGNORECASE)


@dataclass
class Payment:
    number: int
    date: date
    payer: str
    text: str
    amount: int
    plot: int | None


def load(folder, club):
    if not (folder / FILE).exists():
        return []
    found = {}
    for where, (number, on, payer, text, amount, plot) in rows(folder / FILE, HEADING):
        payment = Payment(
            whole(number, where), day(on, where), payer, text, cents(amount, where),
            club.plot(plot, where).number if plot else None,
        )
        if payment.number in found:
            raise Refused(f"{where}: payment {payment.number} stands there twice")
        found[payment.number] = payment
    return list(found.values())


def save(folder, payments):
    write_rows(folder / FILE, HEADING, [
        [p.number, p.date, p.payer, p.text, show(p.amount), "" if p.plot is None else p.plot] for p in payments
    ])


def take_in(payments, lines, club):
    """The payments among these lines of the bank that are new. Two equal lines in one file are two payments."""
    known = {same(payment) for payment in payments}
    number = max((payment.number for payment in payments), default=0)
    new = []
    for line in lines:
        if same(line) in known:
            continue
        number += 1
        new.append(Payment(number, line.date, line.payer, line.text, line.amount, plot_in(line.text, club)))
    return new


def same(line):
    """What tells one payment from another. The bank gives them no number."""
    return line.date, line.payer, line.text, line.amount


def plot_in(text, club):
    """The plot that the text of a transfer names, or None."""
    named = PLOT.search(text)
    number = int(named[1]) if named else None
    return number if number in club.plots else None


def assign(payments, number, plot):
    for payment in payments:
        if payment.number == number:
            payment.plot = plot
            return payment
    raise Refused(f"There is no payment {number}")
