"""What each plot owes, has paid, and still has to pay. Nothing of this is kept: it is reckoned from the files each time."""

from dataclasses import dataclass
from datetime import date

from .club import Plot
from .files import Refused

FIRST_YEAR = 2026  # what was before is settled on paper


@dataclass
class Bill:
    year: int
    due: date
    amount: int
    fees: int
    paid: int = 0

    @property
    def owed(self):
        return self.amount + self.fees

    @property
    def open(self):
        return self.owed - self.paid


@dataclass
class Account:
    plot: Plot
    bills: list[Bill]
    paid: int

    @property
    def owed(self):
        return sum(bill.owed for bill in self.bills)

    @property
    def too_much(self):
        return max(self.paid - self.owed, 0)


def years_up_to(year):
    if year < FIRST_YEAR:
        raise Refused(f"The payments are reckoned from the bill of {FIRST_YEAR} on")
    return range(FIRST_YEAR, year + 1)


def accounts(club, years, payments, letters):
    """One account for each plot, with the bills of these years. The oldest bill is paid first, with its fees."""
    found = []
    for plot in club.plots.values():
        bills = [
            Bill(year, club.rate(year).due, club.bill(plot, year),
                 sum(letter.fee for letter in letters if (letter.plot, letter.year) == (plot.number, year)))
            for year in years
        ]
        paid = sum(payment.amount for payment in payments if payment.plot == plot.number)
        left = paid
        for bill in bills:
            bill.paid = min(left, bill.owed)
            left -= bill.paid
        found.append(Account(plot, bills, paid))
    return found
