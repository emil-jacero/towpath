"""The rules of the house for bookings."""

from datetime import date, datetime

from laundry import bookings
from tests.house import MONDAY, House


class Book(House):
    def test_a_booked_time_belongs_to_the_flat(self):
        self.book(3, "2026-03-04")
        self.assertEqual(self.times(3), [("2026-03-04", "07-10")])

    def test_a_taken_time_is_refused(self):
        self.book(3, "2026-03-04")
        self.refused(409, self.book, 5, "2026-03-04")

    def test_a_flat_holds_two_upcoming_times_at_most(self):
        self.book(3, "2026-03-04")
        self.book(3, "2026-03-05")
        self.refused(409, self.book, 3, "2026-03-06")

    def test_a_time_that_has_started_does_not_count_any_more(self):
        self.book(3, "2026-03-02", "10-13")
        self.book(3, "2026-03-05")
        self.book(3, "2026-03-06", now=datetime(2026, 3, 2, 10, 0))

    def test_a_time_that_has_started_is_refused(self):
        self.refused(409, self.book, 3, "2026-03-02", "07-10")

    def test_the_last_day_is_fourteen_days_ahead(self):
        self.book(3, "2026-03-16", "19-22")
        self.refused(409, self.book, 3, "2026-03-17")

    def test_what_is_no_time_is_refused(self):
        for day, slot in [("2026-02-30", "07-10"), ("20260304", "07-10"), ("2026-03-04", "08-11"), (None, None)]:
            with self.subTest(day=day, slot=slot):
                self.refused(400, self.book, 3, day, slot)


class Cancel(House):
    def test_a_cancelled_time_is_free_again(self):
        bookings.cancel(self.db, 3, self.book(3, "2026-03-04"), MONDAY)
        self.assertEqual(self.times(3), [])
        self.book(5, "2026-03-04")

    def test_a_time_of_another_flat_is_refused(self):
        self.refused(404, bookings.cancel, self.db, 5, self.book(3, "2026-03-04"), MONDAY)

    def test_a_time_that_has_started_cannot_be_cancelled(self):
        booking = self.book(3, "2026-03-04")
        self.refused(409, bookings.cancel, self.db, 3, booking, datetime(2026, 3, 4, 7, 0))


class Look(House):
    def state(self, flat, day, slot="07-10"):
        for shown in bookings.week(self.db, flat, date(2026, 3, 2), MONDAY):
            for time in shown["times"]:
                if (shown["day"], time["slot"]) == (day, slot):
                    return time["state"]

    def test_the_week_says_taken_and_not_by_whom(self):
        self.book(3, "2026-03-04")
        self.assertEqual(self.state(3, "2026-03-04"), "yours")
        self.assertEqual(self.state(5, "2026-03-04"), "taken")
        self.assertEqual(self.state(5, "2026-03-05"), "free")
        self.assertEqual(self.state(5, "2026-03-02"), "past")

    def test_the_list_of_the_month_leaves_out_what_was_cancelled(self):
        self.book(3, "2026-03-04")
        bookings.cancel(self.db, 3, self.book(3, "2026-03-05"), MONDAY)
        self.book(5, "2026-03-05")
        self.assertEqual([tuple(row) for row in bookings.month(self.db, "2026-03")], [(3, 1), (5, 1)])
        self.assertEqual(bookings.month(self.db, "2026-04"), [])
