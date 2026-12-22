"""The command line: python3 -m laundry <command>."""

import argparse
import sys
from contextlib import closing
from datetime import datetime, timedelta

from . import bookings, flats
from .server import make_server
from .store import Refused, connect, prepare
from .times import is_day


def moment(text):
    """A moment on the clock of the house, for --now."""
    value = datetime.fromisoformat(text)
    if value.tzinfo:
        raise ValueError("no time zone")
    return value


def serve(options):
    now = (lambda: options.now) if options.now else None
    server = make_server(options.db, options.port, options.host, now, talks=True)
    print(f"The page is at http://{options.host}:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def add_flat(options):
    with closing(connect(options.db)) as db:
        flats.add(db, options.number, options.code)
    print(f"Flat {options.number} can sign in.")


def month(options):
    if not is_day(options.month + "-01"):
        raise Refused(400, "Write the month as in 2026-03.")
    with closing(connect(options.db)) as db:
        for row in bookings.month(db, options.month):
            print(f"Flat {row['flat']}: {row['times']}")


def demo(options):
    """Eight flats with simple codes, and a few booked times."""
    now = options.now or datetime.now()
    with closing(connect(options.db)) as db:
        if db.execute("SELECT 1 FROM flats").fetchone():
            raise Refused(409, "This database has flats already. Name a new file.")
        for number in range(1, 9):
            flats.add(db, number, str(number) * 4)
        for flat, days, slot in [(3, 1, "07-10"), (3, 3, "16-19"), (5, 2, "10-13"), (7, 4, "19-22"), (7, 5, "07-10")]:
            bookings.book(db, flat, (now + timedelta(days=days)).date().isoformat(), slot, now)
    print("Flats 1 to 8 can sign in. The code of flat 3 is 3333, and so on.")


def main():
    parser = argparse.ArgumentParser(prog="laundry", description="The booking page of the laundry room.")
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, run, about):
        sub = commands.add_parser(name, help=about)
        sub.add_argument("--db", default="laundry.db", help="the database file")
        sub.set_defaults(run=run)
        return sub

    pretend = {"type": moment, "metavar": "2026-03-02T08:00", "help": "pretend that it is this moment"}
    sub = command("serve", serve, "start the server")
    sub.add_argument("--port", type=int, default=8080)
    sub.add_argument("--host", default="127.0.0.1", help="0.0.0.0 opens it to the network of the house")
    sub.add_argument("--now", **pretend)
    sub = command("add-flat", add_flat, "add a flat, or give it a new code")
    sub.add_argument("number", type=int)
    sub.add_argument("code")
    sub = command("month", month, "how many times each flat held in a month")
    sub.add_argument("month", metavar="2026-03")
    sub = command("demo", demo, "fill a new database for a trial")
    sub.add_argument("--now", **pretend)

    options = parser.parse_args()
    prepare(options.db)
    try:
        options.run(options)
    except Refused as no:
        sys.exit(no.message)


if __name__ == "__main__":
    main()
