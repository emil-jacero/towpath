"""The file that the bank gives out: what went in and out of the account."""

import re
from dataclasses import dataclass
from datetime import date, datetime

from .files import Refused, rows


@dataclass
class Line:
    date: date
    payer: str
    text: str
    amount: int


def read_bank(path):
    """Every line of the file. An amount below zero went out."""
    return [
        Line(bank_day(day, where), payer, text, bank_cents(amount, where))
        for where, (day, payer, text, amount) in rows(path, ["Date", "Payer", "Text", "Amount"], delimiter=";")
    ]


def bank_day(text, where):
    try:
        if re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.2[0-9]{3}", text):
            return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        pass
    raise Refused(f"{where}: {text!r} is no day such as 30.06.2026")


def bank_cents(text, where):
    """85,50 as 8550."""
    if not re.fullmatch(r"-?[0-9]+,[0-9]{2}", text):
        raise Refused(f"{where}: {text!r} is no amount such as 85,50")
    return int(text.replace(",", ""))
