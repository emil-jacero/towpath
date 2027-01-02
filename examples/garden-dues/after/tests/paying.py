"""What the tests of the payments and the letters share."""

from tests.garden import Garden


class Paying(Garden):
    def bank(self, *lines):
        """Read a file of the bank with these lines. Gives back what the command says."""
        self.write("bank.csv", "\n".join(["Date;Payer;Text;Amount", *lines]) + "\n")
        return self.run_command("read", self.folder / "bank.csv")

    def payments(self):
        """The rows of payments.csv, without the heading."""
        return self.read("payments.csv").splitlines()[1:]

    def next_year(self):
        """The bills of 2027 are 125.00 for plot 1, 110.00 for plot 3 and 160.00 for plot 12."""
        self.write("rates.csv", self.read("rates.csv") + "2027,50.00,0.20,2.50,2027-06-30\n")
        self.write("water.csv", self.read("water.csv") + "2027,1,10\n2027,3,8\n2027,12,20\n")
