"""Which bills are not paid in full."""

from tests.paying import Paying


class Open(Paying):
    def test_in_an_old_folder_every_bill_is_open(self):
        self.assertEqual(self.run_command("open", 2026), [
            "Plot  Year  Name            Bill  Fees  Paid    Open",
            "   1  2026  Berta Lind    135.00  0.00  0.00  135.00",
            "   3  2026  Nadia Petrov  120.00  0.00  0.00  120.00",
            "  12  2026  Jonas Falk    170.00  0.00  0.00  170.00",
            "All together open: 425.00",
        ])

    def test_a_bill_that_is_paid_in_full_is_not_listed(self):
        self.bank("02.06.2026;Berta Lind;Plot 1;135,00", "03.06.2026;Jonas Falk;Plot 12;100,01")
        self.assertEqual(self.run_command("open", 2026), [
            "Plot  Year  Name            Bill  Fees    Paid    Open",
            "   3  2026  Nadia Petrov  120.00  0.00    0.00  120.00",
            "  12  2026  Jonas Falk    170.00  0.00  100.01   69.99",
            "All together open: 189.99",
        ])

    def test_the_oldest_bill_is_paid_first(self):
        self.next_year()
        self.bank("02.06.2027;Berta Lind;Plot 1 dues 2027;125,00", "02.06.2027;Nadia Petrov;Plot 3;150,00")
        self.assertEqual(self.run_command("open", 2027)[1:5], [
            "   1  2026  Berta Lind    135.00  0.00  125.00   10.00",
            "   1  2027  Berta Lind    125.00  0.00    0.00  125.00",
            "   3  2027  Nadia Petrov  110.00  0.00   30.00   80.00",
            "  12  2026  Jonas Falk    170.00  0.00    0.00  170.00",
        ])

    def test_the_fees_of_a_bill_are_paid_before_the_next_bill(self):
        self.next_year()
        self.run_command("remind", "--on", "2026-07-20")
        self.run_command("remind", "--on", "2026-08-10")
        self.bank("02.06.2027;Berta Lind;Plot 1;150,00")
        self.assertEqual(self.run_command("open", 2027)[1], "   1  2027  Berta Lind    125.00  0.00  10.00  115.00")

    def test_what_was_paid_too_much_has_a_list_and_counts_for_the_next_bill(self):
        self.bank("02.06.2026;Berta Lind;Plot 1;150,00")
        said = self.run_command("open", 2026)
        self.assertEqual(said[-3:], ["Paid more than the bills:", "Plot  Name        Too much", "   1  Berta Lind     15.00"])
        self.next_year()
        self.assertIn("   1  2027  Berta Lind    125.00  0.00  15.00  110.00", self.run_command("open", 2027))

    def test_payments_without_a_plot_stand_at_the_end(self):
        self.bank("02.06.2026;Nadia Petrov;Dues 2026;120,00")
        self.assertEqual(self.run_command("open", 2026)[-3:], [
            "Payments without a plot:",
            "Number        Date  Payer         Amount  Text",
            "     1  2026-06-02  Nadia Petrov  120.00  Dues 2026",
        ])

    def test_a_year_before_the_first_is_refused(self):
        self.assertEqual(self.refused("open", 2025), "The payments are reckoned from the bill of 2026 on")
