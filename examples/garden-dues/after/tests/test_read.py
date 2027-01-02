"""Taking in the payments from a file of the bank."""

from tests.paying import Paying

BERTA = "02.06.2026;Berta Lind;Plot 1;85,50"
NADIA = "03.06.2026;Nadia Petrov;Plot 3;120,00"


class Read(Paying):
    def test_what_came_in_is_kept_and_what_went_out_is_not(self):
        said = self.bank(BERTA, "02.06.2026;Water works;Invoice 5531;-412,50", NADIA)
        self.assertEqual(said, ["New: 2. Known already: 0. Left out, because no money came in: 1."])
        self.assertEqual(self.payments(), [
            "1,2026-06-02,Berta Lind,Plot 1,85.50,1",
            "2,2026-06-03,Nadia Petrov,Plot 3,120.00,3",
        ])

    def test_the_same_file_twice_adds_nothing(self):
        self.bank(BERTA, NADIA)
        before = self.payments()
        self.assertEqual(self.bank(BERTA, NADIA), ["New: 0. Known already: 2. Left out, because no money came in: 0."])
        self.assertEqual(self.payments(), before)

    def test_files_that_overlap_add_only_what_is_new(self):
        self.bank(BERTA)
        self.assertEqual(self.bank(BERTA, NADIA), ["New: 1. Known already: 1. Left out, because no money came in: 0."])
        self.assertEqual(len(self.payments()), 2)

    def test_two_equal_payments_are_two(self):
        self.bank(BERTA, BERTA)
        self.assertEqual(len(self.payments()), 2)
        self.bank(BERTA, BERTA)
        self.assertEqual(len(self.payments()), 2)

    def test_payments_that_differ_in_one_thing_are_two(self):
        self.bank(BERTA)
        for other in [
            "03.06.2026;Berta Lind;Plot 1;85,50",
            "02.06.2026;Karl Lind;Plot 1;85,50",
            "02.06.2026;Berta Lind;plot 1;85,50",
            "02.06.2026;Berta Lind;Plot 1;85,51",
        ]:
            with self.subTest(other=other):
                before = len(self.payments())
                self.bank(other)
                self.assertEqual(len(self.payments()), before + 1)

    def test_a_file_with_one_wrong_line_is_refused_whole(self):
        self.bank(BERTA)
        before = self.payments()
        for line, why in [
            ("31.06.2026;Nadia Petrov;Plot 3;120,00", "bank.csv, line 3: '31.06.2026' is no day such as 30.06.2026"),
            ("2026-06-30;Nadia Petrov;Plot 3;120,00", "bank.csv, line 3: '2026-06-30' is no day such as 30.06.2026"),
            ("30.06.2026;Nadia Petrov;Plot 3;120.00", "bank.csv, line 3: '120.00' is no amount such as 85,50"),
            ("30.06.2026;Nadia Petrov;Plot 3", "bank.csv, line 3: 4 fields are needed, and there are 3"),
        ]:
            with self.subTest(line=line):
                self.write("bank.csv", f"Date;Payer;Text;Amount\n{NADIA}\n{line}\n")
                self.assertEqual(self.refused("read", self.folder / "bank.csv"), why)
                self.assertEqual(self.payments(), before)

    def test_another_file_is_refused(self):
        self.write("bank.csv", "a,b\n")
        self.assertEqual(
            self.refused("read", self.folder / "bank.csv"), "bank.csv: the first line must be Date;Payer;Text;Amount"
        )


class WhichPlot(Paying):
    def plot_of(self, text):
        self.bank(f"02.06.2026;Somebody;{text};10,00")
        return self.payments()[-1].rsplit(",", 1)[1]

    def test_the_text_names_the_plot(self):
        for text in ["Plot 3", "plot 03", "PLOT3", "Dues 2026 pLoT  003, thank you", "Plot 3 dues 2026"]:
            with self.subTest(text=text):
                self.assertEqual(self.plot_of(text), "3")

    def test_a_text_that_names_no_plot_of_the_club_gives_none(self):
        for text in ["", "Dues 2026", "3", "Nadia Petrov", "Plot 4", "Plot 3a", "subplot 3"]:
            with self.subTest(text=text):
                self.assertEqual(self.plot_of(text), "")

    def test_it_says_how_many_have_no_plot(self):
        said = self.bank("02.06.2026;Nadia Petrov;Dues;120,00")
        self.assertEqual(said[1], "New ones without a plot: 1. The command open shows them.")


class Assign(Paying):
    def test_a_payment_goes_to_a_plot_and_away_again(self):
        self.bank("02.06.2026;Nadia Petrov;Dues;120,00")
        self.assertEqual(self.run_command("assign", 1, 3), ["Payment 1 of 120.00 is for plot 3 now."])
        self.assertEqual(self.payments(), ["1,2026-06-02,Nadia Petrov,Dues,120.00,3"])
        self.assertEqual(self.run_command("assign", 1, "none"), ["Payment 1 of 120.00 has no plot now."])
        self.assertEqual(self.payments(), ["1,2026-06-02,Nadia Petrov,Dues,120.00,"])

    def test_a_later_read_leaves_it(self):
        self.bank("02.06.2026;Nadia Petrov;Dues;120,00", BERTA)
        self.run_command("assign", 1, 3)
        self.run_command("assign", 2, "none")
        self.bank("02.06.2026;Nadia Petrov;Dues;120,00", BERTA, NADIA)
        self.assertEqual([row.rsplit(",", 1)[1] for row in self.payments()], ["3", "", "3"])

    def test_what_is_not_there_is_refused(self):
        self.bank(BERTA)
        before = self.payments()
        self.assertEqual(self.refused("assign", 2, 3), "There is no payment 2")
        self.assertEqual(self.refused("assign", 1, 4), "assign: there is no plot 4")
        self.assertEqual(self.payments(), before)
