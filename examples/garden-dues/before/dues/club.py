"""The plots, the rates of each year and the water that was used, and the bill that follows from them."""

from dataclasses import dataclass
from datetime import date

from .files import Refused, day, rows, whole
from .money import cents


@dataclass
class Plot:
    number: int
    name: str
    area: int


@dataclass
class Rate:
    base: int
    per_m2: int
    per_m3: int
    due: date


class Club:
    def __init__(self, folder):
        self.plots, self.rates, self.water = {}, {}, {}
        for where, (plot, name, area) in rows(folder / "plots.csv", ["plot", "name", "area"]):
            number = whole(plot, where)
            once(self.plots, number, f"{where}: plot {number}")
            self.plots[number] = Plot(number, name, whole(area, where))
        self.plots = dict(sorted(self.plots.items()))
        for where, (year, base, per_m2, per_m3, due) in rows(
            folder / "rates.csv", ["year", "base", "per_m2", "per_m3", "due"]
        ):
            number = whole(year, where)
            once(self.rates, number, f"{where}: the year {number}")
            self.rates[number] = Rate(cents(base, where), cents(per_m2, where), cents(per_m3, where), day(due, where))
        for where, (year, plot, m3) in rows(folder / "water.csv", ["year", "plot", "m3"]):
            key = whole(year, where), self.plot(plot, where).number
            once(self.water, key, f"{where}: plot {key[1]} in {key[0]}")
            self.water[key] = whole(m3, where)

    def plot(self, text, where):
        number = whole(text, where)
        if number not in self.plots:
            raise Refused(f"{where}: there is no plot {number}")
        return self.plots[number]

    def rate(self, year):
        if year not in self.rates:
            raise Refused(f"rates.csv has no line for {year}")
        return self.rates[year]

    def used(self, plot, year):
        if (year, plot.number) not in self.water:
            raise Refused(f"water.csv has no line for plot {plot.number} in {year}")
        return self.water[year, plot.number]

    def parts(self, plot, year):
        """The three parts of a bill, each with its words and its sum."""
        rate, m3 = self.rate(year), self.used(plot, year)
        return [
            ("Base", rate.base),
            (f"Garden, {plot.area} m2", plot.area * rate.per_m2),
            (f"Water, {m3} m3", m3 * rate.per_m3),
        ]

    def bill(self, plot, year):
        return sum(amount for _, amount in self.parts(plot, year))


def once(known, key, what):
    if key in known:
        raise Refused(f"{what} stands there twice")
