"""Four behaviours that the 37 tests let pass. Each test here expects what the plan or the journal says, and fails.

Run it in the folder of the project:  python3 <thread>/evidence/not-held-by-a-test.py
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
sys.dont_write_bytecode = True

from laundry import bookings, offers
from tests.house import MONDAY, House, OpenHouse

WEDNESDAY, THURSDAY = ("2026-03-04", "07-10"), ("2026-03-05", "16-19")


class Rules(House):
    def test_r6_another_flat_cannot_decline(self):
        offer = offers.offer(self.db, 3, self.book(3, *WEDNESDAY), MONDAY, to_flat=5)["id"]
        self.refused(403, offers.decline, self.db, 7, offer, MONDAY)

    def test_entry_7_a_moved_time_counts_once_in_the_month(self):
        offer = offers.offer(self.db, 3, self.book(3, *WEDNESDAY), MONDAY, to_flat=5)["id"]
        offers.accept(self.db, 5, offer, MONDAY)
        self.assertEqual([tuple(row) for row in bookings.month(self.db, "2026-03")], [(5, 1)])

    def test_entry_10_a_swap_ends_the_other_offers_with_the_wanted_time(self):
        wanted = self.book(5, *THURSDAY)
        offers.offer(self.db, 5, wanted, MONDAY, to_flat=7)
        swap = offers.offer(self.db, 3, self.book(3, *WEDNESDAY), MONDAY, swap_for=THURSDAY)["id"]
        offers.accept(self.db, 5, swap, MONDAY)
        self.assertEqual(offers.overview(self.db, 7, MONDAY)["to_me"], [])


class Server(OpenHouse):
    def test_r13_the_answer_to_a_new_swap_names_no_flat(self):
        self.book(5, *THURSDAY)
        booking = self.book(3, *WEDNESDAY)
        wanted = {"day": THURSDAY[0], "slot": THURSDAY[1]}
        answer = self.neighbour(3)("POST", "/api/offers", {"booking": booking, "swap_for": wanted})[1]
        self.assertNotIn("to_flat", answer)


if __name__ == "__main__":
    unittest.main()
