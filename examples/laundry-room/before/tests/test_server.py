"""The server, used the way the page and a script use it."""

from concurrent.futures import ThreadPoolExecutor

from tests.house import OpenHouse

WEDNESDAY = {"day": "2026-03-04", "slot": "07-10"}


class Server(OpenHouse):
    def test_the_page_is_there(self):
        status, page = self.neighbour()("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Laundry room", page)

    def test_nothing_is_shown_before_the_sign_in(self):
        self.assertEqual(self.neighbour()("GET", "/api/week")[0], 401)

    def test_a_wrong_code_is_refused(self):
        self.assertEqual(self.neighbour()("POST", "/api/sign-in", {"flat": 3, "code": "5555"})[0], 401)

    def test_sign_out_ends_the_session(self):
        call = self.neighbour(3)
        call("POST", "/api/sign-out")
        self.assertEqual(call("GET", "/api/mine")[0], 401)

    def test_book_look_and_cancel(self):
        call = self.neighbour(3)
        status, booking = call("POST", "/api/bookings", WEDNESDAY)
        self.assertEqual(status, 201)
        self.assertEqual(call("GET", "/api/mine")[1], {"flat": 3, "times": [{**WEDNESDAY, **booking}]})
        week = call("GET", "/api/week?from=2026-03-04")[1]
        self.assertEqual(week[0]["times"][0], {"slot": "07-10", "state": "yours"})
        self.assertEqual(call("POST", f"/api/bookings/{booking['id']}/cancel")[0], 200)
        self.assertEqual(call("GET", "/api/mine")[1]["times"], [])

    def test_two_flats_at_once_get_one_booking(self):
        neighbours = [self.neighbour(flat) for flat in (3, 5, 7)]
        with ThreadPoolExecutor(3) as pool:
            answers = pool.map(lambda call: call("POST", "/api/bookings", WEDNESDAY)[0], neighbours)
        self.assertEqual(sorted(answers), [201, 409, 409])

    def test_what_makes_no_sense_is_refused(self):
        call = self.neighbour(3)
        self.assertEqual(call("POST", "/api/bookings", [1])[0], 400)
        self.assertEqual(call("GET", "/api/week?from=today")[0], 400)
        self.assertEqual(call("GET", "/api/nothing")[0], 404)
