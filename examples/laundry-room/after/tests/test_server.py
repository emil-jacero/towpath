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

    def test_offer_accept_and_see_the_answer(self):
        three, five = self.neighbour(3), self.neighbour(5)
        booking = three("POST", "/api/bookings", WEDNESDAY)[1]["id"]
        self.assertEqual(three("POST", "/api/offers", {"booking": booking, "to": "house"})[0], 201)
        offer = five("GET", "/api/offers")[1]["to_me"][0]
        self.assertEqual((offer["from_flat"], offer["offered"]), (3, WEDNESDAY))
        self.assertEqual(five("POST", f"/api/offers/{offer['id']}/accept")[0], 200)
        self.assertEqual(five("GET", "/api/mine")[1]["times"][0]["day"], "2026-03-04")
        answer = three("GET", "/api/offers")[1]["answers"][0]
        self.assertEqual((answer["answer"], answer["to_flat"]), ("accepted", 5))
        three("POST", "/api/offers/seen", {"offers": [offer["id"]]})
        self.assertEqual(three("GET", "/api/offers")[1]["answers"], [])

    def test_a_swap_names_no_flat_before_the_yes(self):
        three, five = self.neighbour(3), self.neighbour(5)
        five("POST", "/api/bookings", {"day": "2026-03-05", "slot": "16-19"})
        booking = three("POST", "/api/bookings", WEDNESDAY)[1]["id"]
        three("POST", "/api/offers", {"booking": booking, "swap_for": {"day": "2026-03-05", "slot": "16-19"}})
        for offer in three("GET", "/api/offers")[1]["mine"] + five("GET", "/api/offers")[1]["to_me"]:
            self.assertEqual(set(offer), {"id", "offered", "wanted", "until"})

    def test_two_flats_at_once_get_one_offer(self):
        three, others = self.neighbour(3), [self.neighbour(flat) for flat in (5, 7)]
        booking = three("POST", "/api/bookings", WEDNESDAY)[1]["id"]
        three("POST", "/api/offers", {"booking": booking, "to": "house"})
        with ThreadPoolExecutor(2) as pool:
            answers = pool.map(lambda call: call("POST", "/api/offers/1/accept")[0], others)
        self.assertEqual(sorted(answers), [200, 409])

    def test_an_offer_that_makes_no_sense_is_refused(self):
        call = self.neighbour(3)
        for body in ({}, {"booking": 1}, {"booking": 1, "to": 5, "swap_for": WEDNESDAY}, {"booking": 1, "to": "all"}):
            self.assertEqual(call("POST", "/api/offers", body)[0], 400)
        self.assertEqual(call("POST", "/api/offers/seen", {"offers": "all"})[0], 400)

    def test_what_makes_no_sense_is_refused(self):
        call = self.neighbour(3)
        self.assertEqual(call("POST", "/api/bookings", [1])[0], 400)
        self.assertEqual(call("GET", "/api/week?from=today")[0], 400)
        self.assertEqual(call("GET", "/api/nothing")[0], 404)
