import tempfile
import unittest
from datetime import date
from pathlib import Path

from split import fault, keep, read, shares


class Split(unittest.TestCase):
    def test_the_shares_are_together_the_cost(self):
        got = shares(read("Flat 5: 2\nFlat 3: 1\nFlat 7: 1\nFlat 9: 1\nFlat 12: 1\nFlat 14: 1\n"), 8450)
        self.assertEqual(sum(cents for _, cents in got), 8450)
        self.assertEqual(got[0], (5, 2415))

    def test_a_wrong_month_and_an_empty_one_give_no_sheet(self):
        today, washed = date(2026, 4, 2), [(5, 2)]
        self.assertIsNone(fault("2026-03", washed, 8450, today))
        self.assertIn("has not begun", fault("2036-03", washed, 8450, today))
        self.assertIn("is no month", fault("2026-3", washed, 8450, today))
        self.assertIn("is no month", fault("2026-13", washed, 8450, today))
        self.assertIn("more than 0", fault("2026-03", washed, -8450, today))
        self.assertIn("Nobody washed", fault("2026-03", [], 8450, today))

    def test_old_sheets_go_and_the_others_stay(self):
        with tempfile.TemporaryDirectory() as at:
            sheets = Path(at)
            for name in ("2025-01.txt", "2025-02.txt", "2026-02.txt", "notes.txt"):
                (sheets / name).write_text("x")
            keep("2026-03", "Flat 5: 1.00\n", sheets)
            self.assertEqual(sorted(f.name for f in sheets.iterdir()), ["2025-02.txt", "2026-02.txt", "2026-03.txt", "notes.txt"])


if __name__ == "__main__":
    unittest.main()
