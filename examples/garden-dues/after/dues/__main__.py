"""The commands."""

import argparse
import sys
from datetime import date
from pathlib import Path

from . import payments, reminders
from .accounts import accounts, years_up_to
from .bank import read_bank
from .bills import write_bills
from .club import Club
from .files import Refused, day
from .money import show
from .tables import table


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Refused(f"{message}. See {self.prog} --help")


def parser():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--data", type=Path, default=Path("."), help="the folder with the files of the club")
    top = Parser(prog="python3 -m dues", description="The yearly dues of the allotment club.")
    commands = top.add_subparsers(dest="command", required=True)

    def command(name, words):
        return commands.add_parser(name, help=words, description=words, parents=[shared])

    command("list", "Show what each plot has to pay for a year.").add_argument("year", type=int)
    command("bills", "Write the bills of a year.").add_argument("year", type=int)

    command("read", "Take in the payments from a file of the bank.").add_argument("file", type=Path)
    assign = command("assign", "Give a payment to a plot, or take it from its plot.")
    assign.add_argument("payment", type=int, help="the number of the payment")
    assign.add_argument("plot", help="the number of the plot, or none")
    command("open", "Show which bills up to that year are not paid in full.").add_argument("year", type=int)
    remind = command("remind", "Write a letter for each bill that is overdue.")
    remind.add_argument("--look", action="store_true", help="only show the letters, and write nothing")
    remind.add_argument("--on", metavar="DAY", help="the day of the letters, such as 2026-07-20. Without it, today")
    return top


def show_list(club, year):
    bills = [(plot, club.bill(plot, year)) for plot in club.plots.values()]
    for line in table(["Plot", "<Name", "Bill"], [(plot.number, plot.name, show(amount)) for plot, amount in bills]):
        print(line)
    print(f"All together: {show(sum(amount for _, amount in bills))}")


def read(folder, club, file):
    known = payments.load(folder, club)
    lines = read_bank(file)
    came_in = [line for line in lines if line.amount > 0]
    new = payments.take_in(known, came_in, club)
    if new:
        payments.save(folder, known + new)
    print(f"New: {len(new)}. Known already: {len(came_in) - len(new)}. Left out, because no money came in: {len(lines) - len(came_in)}.")
    without = sum(payment.plot is None for payment in new)
    if without:
        print(f"New ones without a plot: {without}. The command open shows them.")


def assign(folder, club, number, plot):
    known = payments.load(folder, club)
    to = None if plot == "none" else club.plot(plot, "assign").number
    payment = payments.assign(known, number, to)
    payments.save(folder, known)
    print(f"Payment {number} of {show(payment.amount)} " + ("has no plot now." if to is None else f"is for plot {to} now."))


def show_open(folder, club, year):
    known = payments.load(folder, club)
    found = accounts(club, years_up_to(year), known, reminders.load(folder, club))
    rows = [
        (account.plot.number, bill.year, account.plot.name, show(bill.amount), show(bill.fees), show(bill.paid), show(bill.open))
        for account in found for bill in account.bills if bill.open
    ]
    for line in table(["Plot", "Year", "<Name", "Bill", "Fees", "Paid", "Open"], rows):
        print(line)
    print(f"All together open: {show(sum(account.owed - account.paid for account in found))}")
    more = [(account.plot.number, account.plot.name, show(account.too_much)) for account in found if account.too_much]
    if more:
        print("\nPaid more than the bills:")
        for line in table(["Plot", "<Name", "Too much"], more):
            print(line)
    without = [(p.number, p.date, p.payer, show(p.amount), p.text) for p in known if p.plot is None]
    if without:
        print("\nPayments without a plot:")
        for line in table(["Number", "Date", "<Payer", "Amount", "<Text"], without):
            print(line)


def remind(folder, club, today, look):
    letters = reminders.load(folder, club)
    found = reminders.due_reminders(club, payments.load(folder, club), letters, today)
    if not found:
        print("No letter is due.")
        return
    if not look:
        reminders.write_letters(folder, found, letters)
    for line in table(["Plot", "Year", "<Name", "Letter", "New fee", "Open"], [
        (r.plot.number, r.bill.year, r.plot.name, r.letter.number, show(r.letter.fee), show(r.bill.open)) for r in found
    ]):
        print(line)
    print("Nothing was written." if look else f"The letters are in {folder / 'reminders'}")


def main(words=None):
    asked = parser().parse_args(words)
    club = Club(asked.data)
    if asked.command == "list":
        show_list(club, asked.year)
    elif asked.command == "bills":
        print(f"{len(club.plots)} bills are in {write_bills(asked.data, club, asked.year)}")
    elif asked.command == "read":
        read(asked.data, club, asked.file)
    elif asked.command == "assign":
        assign(asked.data, club, asked.payment, asked.plot)
    elif asked.command == "open":
        show_open(asked.data, club, asked.year)
    elif asked.command == "remind":
        remind(asked.data, club, day(asked.on, "--on") if asked.on else date.today(), asked.look)


if __name__ == "__main__":
    try:
        main()
    except (Refused, OSError) as error:
        sys.exit(f"Refused: {error}")
