"""The files of the club: CSV, with a heading, in UTF-8."""

import csv
import os
import re
from datetime import date


class Refused(Exception):
    """What was asked for cannot be done. The text says why, in one line."""


def rows(path, heading, delimiter=","):
    """Each row below the heading as (where it stands, its fields)."""
    try:
        with open(path, encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file, delimiter=delimiter, strict=True)
            if next(reader, None) != heading:
                raise Refused(f"{path.name}: the first line must be {delimiter.join(heading)}")
            found = []
            for fields in reader:
                where = f"{path.name}, line {reader.line_num}"
                if not fields:
                    continue
                if len(fields) != len(heading):
                    raise Refused(f"{where}: {len(heading)} fields are needed, and there are {len(fields)}")
                found.append((where, [" ".join(field.split()) for field in fields]))
            return found
    except FileNotFoundError:
        raise Refused(f"There is no file {path}") from None
    except UnicodeDecodeError:
        raise Refused(f"{path.name} is not written in UTF-8") from None
    except csv.Error as error:
        raise Refused(f"{path.name}, line {reader.line_num}: {error}") from None


def write_rows(path, heading, rows):
    """Write a file anew beside the old one, and then put it in its place in one step."""
    beside = path.with_name(path.name + ".new")
    with open(beside, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(heading)
        writer.writerows(rows)
        file.flush()
        os.fsync(file.fileno())
    os.replace(beside, path)


def whole(text, where):
    if not re.fullmatch(r"[0-9]{1,6}", text):
        raise Refused(f"{where}: {text!r} is no whole number")
    return int(text)


def day(text, where):
    try:
        if re.fullmatch(r"2[0-9]{3}-[0-9]{2}-[0-9]{2}", text):
            return date.fromisoformat(text)
    except ValueError:
        pass
    raise Refused(f"{where}: {text!r} is no day such as 2026-06-30")
