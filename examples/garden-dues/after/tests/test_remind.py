"""The letters to those who have not paid."""

import subprocess
import sys
from datetime import date
from pathlib import Path

from tests.paying import Paying


class Remind(Paying):
    def remind(self, day, *more):
        """The letters of a run as (plot, year, letter, new fee, open)."""
        said = self.run_command("remind", "--on", day, *more)
        rows = [line.split() for line in said[1:-1]]
        return [(int(row[0]), int(row[1]), int(row[-3]), row[-2], row[-1]) for row in rows]

    def letters(self):
        place = self.folder / "reminders"
        return sorted(file.name for file in place.iterdir()) if place.exists() else []

    def test_a_letter_comes_more_than_14_days_after_the_due_day(self):
        self.assertEqual(self.run_command("remind", "--on", "2026-07-14"), ["No letter is due."])
        self.assertEqual(self.remind("2026-07-15"), [
            (1, 2026, 1, "0.00", "135.00"), (3, 2026, 1, "0.00", "120.00"), (12, 2026, 1, "0.00", "170.00"),
        ])
        self.assertEqual(self.letters(), [
            "2026-plot-01-letter-1.txt", "2026-plot-03-letter-1.txt", "2026-plot-12-letter-1.txt",
        ])

    def test_less_than_two_euros_bring_no_letter(self):
        self.bank(
            "02.06.2026;Berta Lind;Plot 1;133,01", "02.06.2026;Nadia Petrov;Plot 3;118,00", "02.06.2026;Jonas Falk;Plot 12;170,00"
        )
        self.assertEqual(self.remind("2026-07-20"), [(3, 2026, 1, "0.00", "2.00")])
        self.assertIn("   1  2026  Berta Lind    135.00  0.00  133.01  1.99", self.run_command("open", 2026))

    def test_a_further_letter_costs_five_euros_and_waits_for_the_deadline(self):
        self.bank("02.06.2026;Berta Lind;Plot 1;135,00", "02.06.2026;Nadia Petrov;Plot 3;100,00", "02.06.2026;Jonas Falk;Plot 12;170,00")
        self.assertEqual(self.remind("2026-07-20"), [(3, 2026, 1, "0.00", "20.00")])
        self.assertEqual(self.run_command("remind", "--on", "2026-07-20"), ["No letter is due."])
        self.assertEqual(self.run_command("remind", "--on", "2026-08-03"), ["No letter is due."])
        self.assertEqual(self.remind("2026-08-04"), [(3, 2026, 2, "5.00", "25.00")])
        self.assertEqual(self.remind("2026-08-19"), [(3, 2026, 3, "5.00", "30.00")])
        self.assertIn("   3  2026  Nadia Petrov  120.00  10.00  100.00  30.00", self.run_command("open", 2026))

    def test_a_letter_shows_how_its_sum_comes_about(self):
        self.bank("02.06.2026;Nadia Petrov;Plot 3;100,00")
        self.remind("2026-07-20")
        self.remind("2026-08-10")
        text = self.read("reminders/2026-plot-03-letter-2.txt").splitlines()
        self.assertEqual(text[:11], [
            "The allotment club",
            "2026-08-10",
            "",
            "Nadia Petrov, plot 3",
            "",
            "Bill of 2026, reminder 2",
            "",
            "Bill, due 2026-06-30              120.00",
            "Fees                                5.00",
            "Paid                              100.00",
            "Open                               25.00",
        ])

    def test_each_letter_says_how_to_pay(self):
        self.remind("2026-07-20")
        for file in (self.folder / "reminders").glob("plot-*.txt"):
            with self.subTest(file=file.name):
                number = int(file.stem.split("-")[1])
                text = file.read_text(encoding="utf-8")
                self.assertRegex(text, r"Please pay [0-9]+\.[0-9]{2} by 2026-08-03\.")
                self.assertIn(f'Write "Plot {number}" in the text of the transfer.', text)

    def test_without_a_day_the_letter_is_of_today(self):
        self.write("rates.csv", self.read("rates.csv").replace("2026-06-30", "2020-06-30"))
        self.run_command("remind")
        self.assertEqual(self.read("reminders/2026-plot-03-letter-1.txt").splitlines()[1], str(date.today()))

    def test_a_payment_from_after_the_day_of_the_letter_counts(self):
        self.bank("25.07.2026;Nadia Petrov;Plot 3;120,00")
        self.assertEqual([letter[0] for letter in self.remind("2026-07-20")], [1, 12])

    def test_a_look_shows_the_same_and_writes_nothing(self):
        self.remind("2026-07-20")
        before = self.read("reminders.csv"), self.letters()
        seen = self.remind("2026-08-10", "--look")
        self.assertEqual((self.read("reminders.csv"), self.letters()), before)
        self.assertEqual(seen, self.remind("2026-08-10"))

    def test_a_look_makes_no_file_at_all(self):
        before = sorted(file.name for file in self.folder.iterdir())
        self.remind("2026-07-20", "--look")
        self.assertEqual(sorted(file.name for file in self.folder.iterdir()), before)

    def test_a_letter_without_its_row_was_never_written(self):
        self.remind("2026-07-20")
        self.remind("2026-08-10")
        self.write("reminders.csv", self.read("reminders.csv").replace("2026-08-10,3,2026,2,5.00,2026-08-24\n", ""))
        self.assertIn("   3  2026  Nadia Petrov  120.00  0.00  0.00  120.00", self.run_command("open", 2026))
        self.assertEqual(self.remind("2026-08-10"), [(3, 2026, 2, "5.00", "125.00")])

    def test_a_run_that_breaks_off_leaves_no_row_and_no_fee(self):
        self.remind("2026-07-20")
        before = self.read("reminders.csv")
        (self.folder / "reminders.csv.new").mkdir()
        with self.assertRaises(OSError):
            self.remind("2026-08-10")
        self.assertEqual(self.read("reminders.csv"), before)
        (self.folder / "reminders.csv.new").rmdir()
        self.assertEqual(self.remind("2026-08-10")[0], (1, 2026, 2, "5.00", "140.00"))


class Refusal(Paying):
    def test_a_refusal_is_one_line_with_a_status(self):
        for words in [["open", "2025"], ["open", "next"], ["read", "nothing.csv"], ["read", "."], ["assign", "1", "1"],
                      ["remind", "--on", "20 July"], ["pay"]]:
            with self.subTest(words=words):
                done = subprocess.run(
                    [sys.executable, "-m", "dues", *words, *([] if words == ["pay"] else ["--data", str(self.folder)])],
                    cwd=Path(__file__).parent.parent, capture_output=True, text=True,
                )
                self.assertEqual((done.returncode, done.stdout), (1, ""))
                self.assertRegex(done.stderr, r"\ARefused: [^\n]+\n\Z")
                self.assertFalse((self.folder / "payments.csv").exists())
