"""The web server: one page, and the addresses that the page and scripts call."""

import json
import re
from contextlib import closing
from datetime import date, datetime
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl

from . import bookings, flats, offers
from .store import Refused, connect, prepare
from .times import is_day

PAGE = Path(__file__).with_name("page.html")
MOST_BYTES = 10_000


def is_number(value):
    return type(value) is int and 0 < value < 10**9


def read_week(db, flat, now, query, body):
    first = query.get("from", now.date().isoformat())
    if not is_day(first) or not 2000 <= date.fromisoformat(first).year <= 2999:
        raise Refused(400, "Write the day as in 2026-03-04.")
    return 200, bookings.week(db, flat, date.fromisoformat(first), now)


def read_mine(db, flat, now, query, body):
    times = [
        {"id": row["id"], "day": row["day"], "slot": row["slot"]}
        for row in bookings.upcoming(db, flat, now)
    ]
    return 200, {"flat": flat, "times": times}


def add_booking(db, flat, now, query, body):
    booking = bookings.book(db, flat, body.get("day"), body.get("slot"), now)
    return 201, {"id": booking}


def cancel_booking(db, flat, now, query, body, number):
    bookings.cancel(db, flat, int(number), now)
    return 200, {}


def read_offers(db, flat, now, query, body):
    return 200, offers.overview(db, flat, now)


def add_offer(db, flat, now, query, body):
    booking, to, swap_for = body.get("booking"), body.get("to"), body.get("swap_for")
    if not is_number(booking):
        raise Refused(400, "Send the number of the booking.")
    if isinstance(swap_for, dict) and to is None:
        return 201, offers.offer(db, flat, booking, now, swap_for=(swap_for.get("day"), swap_for.get("slot")))
    if swap_for is None and (to == "house" or is_number(to)):
        return 201, offers.offer(db, flat, booking, now, to_flat=None if to == "house" else to)
    raise Refused(400, 'Send "to" with a flat or "house", or "swap_for" with a day and a slot.')


def answer_offer(db, flat, now, query, body, number, answer):
    run = {"accept": offers.accept, "decline": offers.decline, "take-back": offers.take_back}[answer]
    run(db, flat, int(number), now)
    return 200, {}


def see_answers(db, flat, now, query, body):
    numbers = body.get("offers")
    if not isinstance(numbers, list) or not all(map(is_number, numbers)):
        raise Refused(400, "Send the numbers of the offers.")
    offers.saw(db, flat, numbers)
    return 200, {}


ROUTES = [
    ("GET", re.compile(r"/api/week"), read_week),
    ("GET", re.compile(r"/api/mine"), read_mine),
    ("POST", re.compile(r"/api/bookings"), add_booking),
    ("POST", re.compile(r"/api/bookings/([0-9]{1,9})/cancel"), cancel_booking),
    ("GET", re.compile(r"/api/offers"), read_offers),
    ("POST", re.compile(r"/api/offers"), add_offer),
    ("POST", re.compile(r"/api/offers/([0-9]{1,9})/(accept|decline|take-back)"), answer_offer),
    ("POST", re.compile(r"/api/offers/seen"), see_answers),
]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.answer("GET")

    def do_POST(self):
        self.answer("POST")

    def answer(self, method):
        path, _, query = self.path.partition("?")
        if method == "GET" and path == "/":
            return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        try:
            with closing(connect(self.server.path)) as db:
                body = self.body() if method == "POST" else {}
                status, data, *cookie = self.call(db, method, path, query, body)
        except Refused as no:
            status, data, cookie = no.status, {"error": no.message}, []
        self.send(status, json.dumps(data).encode(), "application/json", *cookie)

    def call(self, db, method, path, query, body):
        if (method, path) == ("POST", "/api/sign-in"):
            if not is_number(body.get("flat")) or not isinstance(body.get("code"), str):
                raise Refused(400, "Send the number of the flat and the code.")
            token = flats.sign_in(db, body["flat"], body["code"])
            return 200, {"flat": body["flat"]}, f"session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=31536000"
        flat = flats.signed_in(db, self.token())
        if flat is None:
            raise Refused(401, "Sign in first.")
        if (method, path) == ("POST", "/api/sign-out"):
            flats.sign_out(db, self.token())
            return 200, {}, "session=; Path=/; Max-Age=0"
        for wanted, pattern, run in ROUTES:
            match = pattern.fullmatch(path)
            if match and wanted == method:
                return run(db, flat, self.server.now(), dict(parse_qsl(query)), body, *match.groups())
        raise Refused(404, "There is nothing at this address.")

    def token(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", "")).get("session")
        except CookieError:
            return ""
        return cookie.value if cookie else ""

    def body(self):
        length = self.headers.get("Content-Length") or "0"
        if not length.isdecimal() or int(length) > MOST_BYTES:
            raise Refused(400, "The request is too long.")
        try:
            data = json.loads(self.rfile.read(int(length)) or b"{}")
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise Refused(400, "Send a JSON object.")
        return data

    def send(self, status, content, kind, cookie=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *args):
        if self.server.talks:
            super().log_message(*args)


def make_server(path, port=0, host="127.0.0.1", now=None, talks=False):
    """A server that is ready to run. `now` is a function that returns the time."""
    prepare(path)
    server = ThreadingHTTPServer((host, port), Handler)
    server.path = path
    server.now = now or datetime.now
    server.talks = talks
    return server
