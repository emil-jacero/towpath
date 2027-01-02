"""What each plot has to pay for a year."""

from tests.garden import PLOTS, RATES, WATER, Garden


class List(Garden):
    def test_the_plots_stand_in_order_with_their_bills(self):
        self.assertEqual(self.run_command("list", 2026), [
            "Plot  Name            Bill",
            "   1  Berta Lind    135.00",
            "   3  Nadia Petrov  120.00",
            "  12  Jonas Falk    170.00",
            "All together: 425.00",
        ])

    def test_a_year_without_rates_is_refused(self):
        self.assertEqual(self.refused("list", 2027), "rates.csv has no line for 2027")

    def test_a_plot_without_water_is_refused(self):
        self.write("water.csv", WATER.replace("2026,3,8\n", ""))
        self.assertEqual(self.refused("list", 2026), "water.csv has no line for plot 3 in 2026")


class Bills(Garden):
    def test_each_plot_gets_a_bill(self):
        self.run_command("bills", 2026)
        names = sorted(file.name for file in (self.folder / "bills/2026").iterdir())
        self.assertEqual(names, ["plot-01.txt", "plot-03.txt", "plot-12.txt"])

    def test_a_bill_says_what_to_pay_and_how(self):
        self.run_command("bills", 2026)
        self.assertEqual(self.read("bills/2026/plot-03.txt").splitlines(), [
            "The allotment club",
            "",
            "Nadia Petrov, plot 3",
            "",
            "Bill of 2026",
            "",
            "Base                               60.00",
            "Garden, 200 m2                     40.00",
            "Water, 8 m3                        20.00",
            "To pay                            120.00",
            "",
            "Please pay by 2026-06-30.",
            'Write "Plot 3" in the text of the transfer.',
        ])


class Files(Garden):
    def test_a_file_that_is_not_right_is_refused_with_its_line(self):
        for name, text, why in [
            ("plots.csv", PLOTS + "3,Somebody,200\n", "plots.csv, line 5: plot 3 stands there twice"),
            ("plots.csv", PLOTS + "x,Somebody,200\n", "plots.csv, line 5: 'x' is no whole number"),
            ("plots.csv", "plot,name\n", "plots.csv: the first line must be plot,name,area"),
            ("rates.csv", RATES.replace("0.20", "0.2"), "rates.csv, line 2: '0.2' is no sum such as 12.50"),
            ("rates.csv", RATES.replace("06-30", "06-31"), "rates.csv, line 2: '2026-06-31' is no day such as 2026-06-30"),
            ("water.csv", WATER + "2026,4,10\n", "water.csv, line 5: there is no plot 4"),
        ]:
            with self.subTest(why=why):
                self.setUp()
                self.write(name, text)
                self.assertEqual(self.refused("list", 2026), why)
