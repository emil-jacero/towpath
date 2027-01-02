"""The bills of a year, one text file for each plot."""

from .money import show


def write_bills(folder, club, year):
    """Write the bills and give back their folder. A bill that is there already is written anew."""
    texts = {plot.number: text(club, plot, year) for plot in club.plots.values()}
    place = folder / "bills" / str(year)
    place.mkdir(parents=True, exist_ok=True)
    for number, words in texts.items():
        (place / f"plot-{number:02d}.txt").write_text(words, encoding="utf-8")
    return place


def text(club, plot, year):
    lines = [f"{words:<30}{show(amount):>10}" for words, amount in club.parts(plot, year)]
    lines.append(f"{'To pay':<30}{show(club.bill(plot, year)):>10}")
    return "\n".join([
        "The allotment club",
        "",
        f"{plot.name}, plot {plot.number}",
        "",
        f"Bill of {year}",
        "",
        *lines,
        "",
        f"Please pay by {club.rate(year).due}.",
        f'Write "Plot {plot.number}" in the text of the transfer.',
        "",
    ])
