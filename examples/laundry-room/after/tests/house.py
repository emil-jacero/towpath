"""What the tests share: a small house, and a neighbour who uses the server."""

import json
import tempfile
import threading
import unittest
from datetime import datetime
from http.client import HTTPConnection
from pathlib import Path

from laundry import bookings, flats
from laundry.server import make_server
from laundry.store import Refused, connect, prepare

MONDAY = datetime(2026, 3, 2, 8, 0)


class House(unittest.TestCase):
    """A new database with the flats 3, 5 and 7."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name, "laundry.db"))
        prepare(self.path)
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        for number in (3, 5, 7):
            flats.add(self.db, number, str(number) * 4)

    def book(self, flat, day, slot="07-10", now=MONDAY):
        return bookings.book(self.db, flat, day, slot, now)

    def times(self, flat, now=MONDAY):
        return [(row["day"], row["slot"]) for row in bookings.upcoming(self.db, flat, now)]

    def refused(self, status, run, *args, **more):
        with self.assertRaises(Refused) as caught:
            run(*args, **more)
        self.assertEqual(caught.exception.status, status)
        return caught.exception.message


class OpenHouse(House):
    """The same house with a running server."""

    def setUp(self):
        super().setUp()
        server = make_server(self.path, now=lambda: MONDAY)
        self.port = server.server_port
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def neighbour(self, flat=None):
        """Someone at the page, signed in when a flat is given."""
        cookie = {}

        def call(method, path, body=None):
            connection = HTTPConnection("127.0.0.1", self.port, timeout=20)
            connection.request(method, path, json.dumps(body) if body is not None else None, dict(cookie))
            answer = connection.getresponse()
            content = answer.read()
            if answer.getheader("Set-Cookie"):
                cookie["Cookie"] = answer.getheader("Set-Cookie").split(";")[0]
            connection.close()
            is_json = answer.getheader("Content-Type") == "application/json"
            return answer.status, json.loads(content) if is_json else content.decode()

        if flat:
            self.assertEqual(call("POST", "/api/sign-in", {"flat": flat, "code": str(flat) * 4})[0], 200)
        return call
