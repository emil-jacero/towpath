"""What the tests share: a small club with three plots, and a way to give commands."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from dues.__main__ import main
from dues.files import Refused

PLOTS = """plot,name,area
3,Nadia Petrov,200
1,Berta Lind,250
12,Jonas Falk,300
"""
RATES = """year,base,per_m2,per_m3,due
2026,60.00,0.20,2.50,2026-06-30
"""
WATER = """year,plot,m3
2026,1,10
2026,3,8
2026,12,20
"""


class Garden(unittest.TestCase):
    """A new folder. The bills of 2026 are 135.00 for plot 1, 120.00 for plot 3 and 170.00 for plot 12."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.write("plots.csv", PLOTS)
        self.write("rates.csv", RATES)
        self.write("water.csv", WATER)

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.folder / name).read_text(encoding="utf-8")

    def run_command(self, *words):
        """What a command prints, as lines."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main([*map(str, words), "--data", str(self.folder)])
        return out.getvalue().splitlines()

    def refused(self, *words):
        """Why a command is refused."""
        with self.assertRaises(Refused) as caught:
            self.run_command(*words)
        return str(caught.exception)
