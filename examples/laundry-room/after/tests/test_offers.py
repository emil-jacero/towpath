"""The rules for giving a time away and for swapping."""

from datetime import datetime

from laundry import bookings, offers
from tests.house import MONDAY, House

WEDNESDAY, THURSDAY = ("2026-03-04", "07-10"), ("2026-03-05", "16-19")
TOO_LATE = datetime(2026, 3, 4, 5, 0)


class Offers(House):
    def give(self, flat, booking, to=None, now=MONDAY):
        return offers.offer(self.db, flat, booking, now, to_flat=to)["id"]

    def ask(self, flat, booking, wanted, now=MONDAY):
        return offers.offer(self.db, flat, booking, now, swap_for=wanted)["id"]

    def look(self, flat, part, now=MONDAY):
        return offers.overview(self.db, flat, now)[part]


class GiveAway(Offers):
    def test_a_yes_moves_the_time(self):
        offer = self.give(3, self.book(3, *WEDNESDAY), to=5)
        offers.accept(self.db, 5, offer, MONDAY)
        self.assertEqual((self.times(3), self.times(5)), ([], [WEDNESDAY]))

    def test_the_first_yes_gets_what_is_offered_to_the_house(self):
        offer = self.give(3, self.book(3, *WEDNESDAY))
        offers.accept(self.db, 7, offer, MONDAY)
        self.refused(409, offers.accept, self.db, 5, offer, MONDAY)
        self.assertEqual(self.times(7), [WEDNESDAY])

    def test_only_the_flat_that_was_asked_can_accept(self):
        offer = self.give(3, self.book(3, *WEDNESDAY), to=5)
        self.refused(403, offers.accept, self.db, 7, offer, MONDAY)
        self.refused(403, offers.accept, self.db, 3, offer, MONDAY)

    def test_a_flat_with_two_times_cannot_accept_a_third(self):
        self.book(5, "2026-03-06")
        self.book(5, "2026-03-07")
        offer = self.give(3, self.book(3, *WEDNESDAY), to=5)
        self.refused(409, offers.accept, self.db, 5, offer, MONDAY)

    def test_only_a_time_that_the_flat_holds_can_be_offered(self):
        booking = self.book(3, *WEDNESDAY)
        self.refused(404, self.give, 5, booking)
        self.refused(404, self.give, 3, booking, to=99)
        self.refused(409, self.give, 3, booking, to=3)

    def test_a_time_stands_in_one_open_offer(self):
        booking = self.book(3, *WEDNESDAY)
        offer = self.give(3, booking)
        self.refused(409, self.give, 3, booking, to=5)
        self.refused(403, offers.take_back, self.db, 5, offer, MONDAY)
        offers.take_back(self.db, 3, offer, MONDAY)
        self.give(3, booking, to=5)

    def test_two_hours_before_the_time_it_is_too_late(self):
        booking = self.book(3, *WEDNESDAY)
        offer = self.give(3, booking)
        self.refused(409, offers.accept, self.db, 5, offer, TOO_LATE)
        self.assertEqual(self.look(5, "to_me", TOO_LATE), [])
        self.refused(409, self.give, 3, booking, now=TOO_LATE)


class Swap(Offers):
    def test_a_yes_swaps_both_times(self):
        self.book(5, *THURSDAY)
        offer = self.ask(3, self.book(3, *WEDNESDAY), THURSDAY)
        offers.accept(self.db, 5, offer, MONDAY)
        self.assertEqual((self.times(3), self.times(5)), ([THURSDAY], [WEDNESDAY]))

    def test_a_flat_with_two_times_can_swap(self):
        self.book(5, *THURSDAY)
        self.book(5, "2026-03-07")
        offers.accept(self.db, 5, self.ask(3, self.book(3, *WEDNESDAY), THURSDAY), MONDAY)
        self.assertEqual(self.times(5), [WEDNESDAY, ("2026-03-07", "07-10")])

    def test_the_earlier_time_decides_when_the_offer_ends(self):
        self.book(5, *WEDNESDAY)
        offer = self.ask(3, self.book(3, *THURSDAY), WEDNESDAY)
        self.refused(409, offers.accept, self.db, 5, offer, TOO_LATE)

    def test_a_free_time_or_an_own_time_cannot_be_asked_for(self):
        booking = self.book(3, *WEDNESDAY)
        self.refused(409, self.ask, 3, booking, THURSDAY)
        self.refused(409, self.ask, 3, booking, WEDNESDAY)
        self.refused(400, self.ask, 3, booking, ("2026-03-05", "noon"))


class Ends(Offers):
    def test_a_cancelled_time_ends_the_offers_with_it(self):
        booking = self.book(3, *WEDNESDAY)
        self.ask(5, self.book(5, *THURSDAY), WEDNESDAY)
        self.give(3, booking, to=7)
        bookings.cancel(self.db, 3, booking, MONDAY)
        self.assertEqual((self.look(7, "to_me"), self.look(5, "mine")), ([], []))

    def test_a_time_that_changes_hands_ends_the_offers_with_it(self):
        booking = self.book(3, *WEDNESDAY)
        self.ask(5, self.book(5, *THURSDAY), WEDNESDAY)
        offers.accept(self.db, 7, self.give(3, booking), MONDAY)
        self.assertEqual((self.look(3, "to_me"), self.look(5, "mine")), ([], []))

    def test_the_flat_that_offered_is_told_the_answer_once(self):
        first = self.give(3, self.book(3, *WEDNESDAY), to=5)
        offers.decline(self.db, 5, first, MONDAY)
        self.assertEqual([(a["id"], a["answer"]) for a in self.look(3, "answers")], [(first, "declined")])
        offers.saw(self.db, 3, [first])
        self.assertEqual(self.look(3, "answers"), [])
