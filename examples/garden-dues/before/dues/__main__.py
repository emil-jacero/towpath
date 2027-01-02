"""The commands."""

import argparse
import sys
from pathlib import Path

from .bills import write_bills
from .club import Club
from .files import Refused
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
    return top


def show_list(club, year):
    bills = [(plot, club.bill(plot, year)) for plot in club.plots.values()]
    for line in table(["Plot", "<Name", "Bill"], [(plot.number, plot.name, show(amount)) for plot, amount in bills]):
        print(line)
    print(f"All together: {show(sum(amount for _, amount in bills))}")


def main(words=None):
    asked = parser().parse_args(words)
    club = Club(asked.data)
    if asked.command == "list":
        show_list(club, asked.year)
    elif asked.command == "bills":
        print(f"{len(club.plots)} bills are in {write_bills(asked.data, club, asked.year)}")


if __name__ == "__main__":
    try:
        main()
    except (Refused, OSError) as error:
        sys.exit(f"Refused: {error}")
