"""Money, in whole cents."""

import re

from .files import Refused


def cents(text, where):
    """12.50 as 1250."""
    if not re.fullmatch(r"[0-9]+\.[0-9]{2}", text):
        raise Refused(f"{where}: {text!r} is no sum such as 12.50")
    return int(text.replace(".", ""))


def show(amount):
    """1250 as 12.50."""
    return f"{amount // 100}.{amount % 100:02d}"
