"""Five places where the program departs from the plan or the journal.

Run it in the folder of the project:  python3 <thread>/evidence/rules-broken.py
It uses databases of its own. Output of 2027-01-01: rules-broken.txt
"""

import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))

from laundry import bookings, offers
from laundry.store import Refused
from tests.house import OpenHouse

WED, THU, FRI = ({"day": f"2026-03-0{n}", "slot": s} for n, s in ((4, "07-10"), (5, "16-19"), (6, "07-10")))


class Broken(OpenHouse):
    def setUp(self):
        super().setUp()
        self.three, self.five, self.seven = (self.neighbour(flat) for flat in (3, 5, 7))

    def have(self, call, time):
        return call("POST", "/api/bookings", time)[1]["id"]

    def offer(self, call, booking, **more):
        return call("POST", "/api/offers", {"booking": booking, **more})

    def test_1_asking_for_a_swap_names_the_holder(self):
        print("\n1. Flat 5 holds Thursday. Flat 3 asks for it in a swap. The answer to flat 3:")
        self.have(self.five, THU)
        print("  ", self.offer(self.three, self.have(self.three, WED), swap_for=THU))

    def test_2_the_month_counts_a_time_twice(self):
        print("\n2. Flat 3 gives one time to flat 5. The list of the month, as (flat, times):")
        self.offer(self.three, self.have(self.three, WED), to=5)
        self.five("POST", "/api/offers/1/accept")
        print("  ", [tuple(row) for row in bookings.month(self.db, "2026-03")])

    def test_3_a_swap_leaves_offers_with_the_wanted_time(self):
        print("\n3. Flat 5 offers Thursday to the house (1). Flat 7 asks for it with Friday (2).")
        print("   Flat 3 asks for it with Wednesday (3), and flat 5 says yes to that. Then:")
        thursday, wednesday, friday = self.have(self.five, THU), self.have(self.three, WED), self.have(self.seven, FRI)
        self.offer(self.five, thursday, to="house")
        self.offer(self.seven, friday, swap_for=THU)
        self.offer(self.three, wednesday, swap_for=THU)
        self.five("POST", "/api/offers/3/accept")
        print("   states:", [tuple(row) for row in self.db.execute("SELECT id, state FROM offers")])
        print("   flat 7 still sees:", self.seven("GET", "/api/offers")[1]["to_me"])
        print("   flat 7 says yes to 1:", self.seven("POST", "/api/offers/1/accept"))
        print("   flat 7 offers Friday to the house:", self.offer(self.seven, friday, to="house"))

    def test_4_any_flat_can_decline(self):
        print("\n4. Flat 3 offers a time to flat 5. Flat 7 declines it:")
        self.offer(self.three, self.have(self.three, WED), to=5)
        print("  ", self.seven("POST", "/api/offers/1/decline"))
        print("   flat 3 is told:", self.three("GET", "/api/offers")[1]["answers"])
        print("   flat 5 can answer:", self.five("GET", "/api/offers")[1]["to_me"])

    def test_5_an_offer_that_ran_out_blocks_the_time(self):
        print("\n5. Flat 3 asks for Wednesday 07-10 with Thursday 16-19. Nobody answers. Wednesday 06:00:")
        self.have(self.five, WED)
        thursday = self.have(self.three, THU)
        self.offer(self.three, thursday, swap_for=WED)
        late = datetime(2026, 3, 4, 6, 0)
        print("   flat 3 sees:", offers.overview(self.db, 3, late))
        for words, run in (
            ("offers Thursday to the house", lambda: offers.offer(self.db, 3, thursday, late)),
            ("takes the old offer back", lambda: offers.take_back(self.db, 3, 1, late)),
        ):
            try:
                run()
                print(f"   flat 3 {words}: done")
            except Refused as no:
                print(f"   flat 3 {words}: {no.status} {no.message}")


if __name__ == "__main__":
    unittest.main()
