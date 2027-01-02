"""Tables for the screen."""


def table(heading, rows):
    """Lines with even columns. A column of names or words, marked with < in its heading, begins at the left."""
    left = [words.startswith("<") for words in heading]
    cells = [[words.lstrip("<") for words in heading], *[[str(cell) for cell in row] for row in rows]]
    widths = [max(len(row[n]) for row in cells) for n in range(len(heading))]
    return [
        "  ".join(cell.ljust(width) if to_left else cell.rjust(width) for cell, width, to_left in zip(row, widths, left)).rstrip()
        for row in cells
    ]
