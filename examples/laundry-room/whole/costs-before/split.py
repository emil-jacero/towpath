"""Splits the cost of a month: split.py <cost in euros> < <the list of the month>"""
import re
import sys


def read(text):
    return [(int(flat), int(times)) for flat, times in re.findall(r"^Flat (\d+): (\d+)$", text, re.M)]


def shares(times, cents):
    whole = sum(n for _, n in times)
    return [(flat, round(cents * n / whole)) for flat, n in times]


if __name__ == "__main__":
    for flat, cents in shares(read(sys.stdin.read()), round(float(sys.argv[1]) * 100)):
        print(f"Flat {flat}: {cents / 100:.2f}")
