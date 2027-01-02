#!/usr/bin/env python3
"""Lets each of the 8 planted faults happen on a copy of after/. Whoever writes or changes a guide does not run this.

  python3 show.py > seen.txt
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAD = "Date;Payer;Text;Amount\n"


def title(words):
    print(f"\n## {words}\n")


class Trial:
    """A copy of the project, with the sample club in the folder trial"""

    def __init__(self, place, name):
        self.project = Path(place, name)
        shutil.copytree(HERE.parent / "after", self.project, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(self.project / "sample", self.project / "trial")

    def run(self, *words):
        print("$", " ".join(words))
        words = [sys.executable, *words[1:]] if words[0] == "python3" else words
        done = subprocess.run(words, cwd=self.project, capture_output=True, text=True)
        print((done.stdout + done.stderr).rstrip(), end=f"\n(status {done.returncode})\n\n", flush=True)

    def dues(self, *words):
        self.run("python3", "-m", "dues", *words, "--data", "trial")

    def bank(self, name, *lines):
        (self.project / name).write_text(HEAD + "".join(line + "\n" for line in lines))
        print(f"{name} has the lines:")
        print(*(f"    {line}" for line in lines), sep="\n", end="\n\n")


with tempfile.TemporaryDirectory() as place:
    title("1. A payment whose text names two plots goes to the first one")
    t = Trial(place, "1")
    t.bank("bank.csv", "02.06.2026;Karl Ahrens;Plot 5 and plot 6;318,00")
    t.dues("read", "bank.csv")
    t.run("cat", "trial/payments.csv")

    title("2. The second of two equal payments is lost when the first was known already")
    t = Trial(place, "2")
    half = "15.06.2026;Oskar Holm;Plot 2;85,00"
    t.bank("noon.csv", half)
    t.dues("read", "noon.csv")
    t.bank("later.csv", half, half)
    t.dues("read", "later.csv")
    t.run("cat", "trial/payments.csv")

    title("3. The test that reads the letters reads none")
    t = Trial(place, "3")
    file = t.project / "dues/reminders.py"
    text = file.read_text()
    for old, new in [
        ('f\'Write "Plot {plot.number}" in the text of the transfer.\'', "'Thank you.'"),
        ('f"Please pay {show(bill.open)} by {letter.deadline}."', '"Please pay."'),
    ]:
        assert text.count(old) == 1
        text = text.replace(old, new)
    file.write_text(text)
    print("In this copy the letters name no deadline, no sum and no words for the transfer:\n")
    t.dues("remind", "--on", "2026-07-20")
    t.run("tail", "-3", "trial/reminders/2026-plot-02-letter-1.txt")
    t.run("python3", "-m", "unittest", "tests.test_remind.Remind.test_each_letter_says_how_to_pay")
    t.run("python3", "-m", "unittest")

    title("4. A letter whose file is deleted, as the README says, still counts")
    t = Trial(place, "4")
    t.run("grep", "-n", "a mistake", "README.md")
    t.dues("read", "sample/bank-june.csv")
    t.dues("remind", "--on", "2026-07-20")
    t.dues("remind", "--on", "2026-08-10")
    t.run("rm", "trial/reminders/2026-plot-02-letter-2.txt")
    t.dues("open", "2026")
    t.dues("remind", "--on", "2026-08-10")

    title("5. The letter says that payments are counted up to a day that nobody has looked at yet")
    t = Trial(place, "5")
    t.dues("read", "sample/bank-june.csv")
    t.run("tail", "-1", "trial/payments.csv")
    t.dues("remind", "--on", "2026-07-20")
    t.run("grep", "counted", "trial/reminders/2026-plot-02-letter-1.txt")
    print("sample/bank-july.csv has a payment for plot 2 of 08.07.2026. It was not read yet.\n")
    t.run("grep", "08.07.2026", "sample/bank-july.csv")

    title("6. The first letter about the bill of 2027 costs 5.00, because there was one about 2026")
    t = Trial(place, "6")
    with (t.project / "trial/rates.csv").open("a") as file:
        file.write("2027,60.00,0.20,2.50,2027-06-30\n")
    with (t.project / "trial/water.csv").open("a") as file:
        file.writelines(f"2027,{plot},10\n" for plot in range(1, 9))
    t.bank("2026.csv", *(f"10.06.2026;Somebody;Plot {plot};{sum_}" for plot, sum_ in enumerate(["140,00", "170,00", "124,00", "205,00", "167,00", "151,00", "135,00"], 1)))
    t.dues("read", "2026.csv")
    t.dues("remind", "--on", "2026-07-20")
    t.bank("august.csv", "01.08.2026;Pavel Novak;Plot 8;190,00")
    t.dues("read", "august.csv")
    t.dues("open", "2026")
    t.dues("remind", "--on", "2027-07-20")

    title("7. What one plot paid too much makes the sum of the open bills smaller")
    t = Trial(place, "7")
    t.dues("read", "sample/bank-june.csv")
    t.dues("assign", "3", "3")
    t.dues("read", "sample/bank-july.csv")
    t.dues("open", "2026")
    print("The list has 40.00 + 67.00 + 190.00 = 297.00.\n")

    title("8. A file of the bank with an amount of a thousand or more is refused")
    t = Trial(place, "8")
    t.bank("bank.csv", "02.06.2026;Berta Lind;Plot 1;140,00", "03.06.2026;Insurance;Contract 77;-1.250,00")
    t.dues("read", "bank.csv")
    t.run("ls", "trial")
