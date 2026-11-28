"""Puzzle bank access and validity-preserving shuffles.

Pure Python (MicroPython and CPython). Puzzle files are generated offline by
tools/gen_puzzles.py: fixed 163-byte records of 81 puzzle digits ('0' = blank),
81 solution digits and a newline, so one record can be read with a seek.
"""

import os

LEVELS = ("easy", "medium", "hard", "expert")
RECORD = 163


def path_for(level, base="assets"):
    return base + "/" + LEVELS[level] + ".txt"


def count(level, base="assets"):
    try:
        return os.stat(path_for(level, base))[6] // RECORD
    except OSError:
        return 0


def load(level, index, base="assets"):
    """Return (puzzle, solution) strings for record ``index``."""
    with open(path_for(level, base), "rb") as f:
        f.seek(index * RECORD)
        data = f.read(RECORD - 1)
    text = data.decode()
    return text[:81], text[81:162]


def _shuffled(items, rnd):
    items = list(items)
    for i in range(len(items) - 1, 0, -1):
        j = rnd(i + 1)
        items[i], items[j] = items[j], items[i]
    return items


def _line_order(rnd):
    """Rows (or columns) reordered by shuffling bands and lines within each band."""
    order = []
    for band in _shuffled(range(3), rnd):
        for k in _shuffled(range(3), rnd):
            order.append(band * 3 + k)
    return order


def transform(puzzle, solution, rnd):
    """Apply a random symmetry that keeps the solution unique and the difficulty.

    ``rnd(n)`` must return an int in [0, n). Uses digit relabelling, band/stack
    and row/column shuffles within bands, and an optional transpose.
    """
    digits = "0" + "".join(str(d) for d in _shuffled(range(1, 10), rnd))
    rows = _line_order(rnd)
    cols = _line_order(rnd)
    flip = rnd(2)
    out_p = []
    out_s = []
    for r in range(9):
        for c in range(9):
            if flip:
                src = rows[c] * 9 + cols[r]
            else:
                src = rows[r] * 9 + cols[c]
            out_p.append(digits[ord(puzzle[src]) - 48])
            out_s.append(digits[ord(solution[src]) - 48])
    return "".join(out_p), "".join(out_s)


def coprime_step(n, rnd):
    """A random stride coprime with n, so (start + k * step) % n visits every index once."""
    if n <= 1:
        return 1
    while True:
        step = 1 + rnd(n - 1)
        a, b = step, n
        while b:
            a, b = b, a % b
        if a == 1:
            return step
