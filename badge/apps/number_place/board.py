"""Number Place board model: values, notes, conflicts and undo/redo.

Pure Python with no badge globals, so it runs under both MicroPython on the
badge and CPython in tests/. Cells are 0..80 row-major; digits are 1..9.
Notes are 9-bit masks (bit d-1 set means digit d is pencilled in).
"""

try:
    from array import array
except ImportError:  # pragma: no cover
    array = None


def _build_peers():
    peers = []
    for i in range(81):
        r, c = divmod(i, 9)
        br, bc = r - r % 3, c - c % 3
        s = set()
        for k in range(9):
            s.add(r * 9 + k)
            s.add(k * 9 + c)
            s.add((br + k // 3) * 9 + bc + k % 3)
        s.discard(i)
        peers.append(bytes(sorted(s)))
    return tuple(peers)


# For each cell, the 20 cells sharing its row, column or box.
PEERS = _build_peers()

UNDO_LIMIT = 200
HEX = "0123456789abcdef"


def _notes_array(values=None):
    if array is not None:
        return array("H", values if values is not None else [0] * 81)
    return list(values if values is not None else [0] * 81)


def is_grid_text(text):
    if not isinstance(text, str) or len(text) != 81:
        return False
    for ch in text:
        if ch < "0" or ch > "9":
            return False
    return True


class Board:
    def __init__(self, puzzle, solution, values=None, notes=None):
        self.given = bytearray(81)
        self.values = bytearray(81)
        self.solution = bytearray(81)
        for i in range(81):
            g = ord(puzzle[i]) - 48
            self.given[i] = g
            self.values[i] = g
            self.solution[i] = ord(solution[i]) - 48
        if values:
            for i in range(81):
                if not self.given[i]:
                    self.values[i] = ord(values[i]) - 48
        self.notes = _notes_array()
        if notes:
            for i in range(81):
                self.notes[i] = int(notes[i * 3:i * 3 + 3], 16) & 0x1FF
        self.conflicts = bytearray(81)
        self.wrong = bytearray(81)  # marked by check(); cleared when the cell changes
        self.counts = [0] * 10
        self._undo = []
        self._redo = []
        self._group = None
        self.refresh()

    # -- serialisation -----------------------------------------------------
    def puzzle_text(self):
        return "".join(chr(48 + d) for d in self.given)

    def solution_text(self):
        return "".join(chr(48 + d) for d in self.solution)

    def values_text(self):
        return "".join(chr(48 + d) for d in self.values)

    def notes_text(self):
        out = []
        for m in self.notes:
            out.append(HEX[m >> 8] + HEX[(m >> 4) & 15] + HEX[m & 15])
        return "".join(out)

    # -- derived state -----------------------------------------------------
    def refresh(self):
        """Recompute conflicts and digit counts (cheap; call after any change)."""
        values = self.values
        conflicts = self.conflicts
        counts = self.counts
        for d in range(10):
            counts[d] = 0
        for i in range(81):
            v = values[i]
            counts[v] += 1
            bad = 0
            if v:
                for p in PEERS[i]:
                    if values[p] == v:
                        bad = 1
                        break
            conflicts[i] = bad

    def remaining(self, d):
        return 9 - self.counts[d]

    def is_full(self):
        return self.counts[0] == 0

    def is_solved(self):
        return self.values == self.solution

    def is_given(self, i):
        return self.given[i] != 0

    # -- undo machinery ----------------------------------------------------
    def _begin(self):
        self._group = []

    def _touch(self, i):
        g = self._group
        for entry in g:
            if entry[0] == i:
                return
        g.append((i, self.values[i], self.notes[i]))

    def _commit(self):
        g = self._group
        self._group = None
        changed = []
        for i, v, n in g:
            if self.values[i] != v or self.notes[i] != n:
                changed.append((i, v, n, self.values[i], self.notes[i]))
        if not changed:
            return False
        self._undo.append(changed)
        if len(self._undo) > UNDO_LIMIT:
            self._undo.pop(0)
        self._redo = []
        for entry in changed:
            self.wrong[entry[0]] = 0
        self.refresh()
        return True

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        """Revert the last change. Returns the cell to focus, or -1."""
        if not self._undo:
            return -1
        group = self._undo.pop()
        for i, v, n, _nv, _nn in group:
            self.values[i] = v
            self.notes[i] = n
            self.wrong[i] = 0
        self._redo.append(group)
        self.refresh()
        return group[0][0]

    def redo(self):
        if not self._redo:
            return -1
        group = self._redo.pop()
        for i, _v, _n, nv, nn in group:
            self.values[i] = nv
            self.notes[i] = nn
            self.wrong[i] = 0
        self._undo.append(group)
        self.refresh()
        return group[0][0]

    # -- edits ---------------------------------------------------------------
    def set_value(self, i, d, auto_notes=True):
        """Place digit d (toggles it off if already there). Returns True if changed."""
        if self.given[i]:
            return False
        self._begin()
        self._touch(i)
        if self.values[i] == d:
            self.values[i] = 0
        else:
            self.values[i] = d
            if auto_notes:
                bit = 1 << (d - 1)
                for p in PEERS[i]:
                    if self.notes[p] & bit and not self.values[p]:
                        self._touch(p)
                        self.notes[p] &= ~bit
        return self._commit()

    def erase(self, i):
        """Clear the value, or the notes when the cell has no value."""
        if self.given[i]:
            return False
        self._begin()
        self._touch(i)
        if self.values[i]:
            self.values[i] = 0
        else:
            self.notes[i] = 0
        return self._commit()

    def toggle_note(self, i, d):
        if self.given[i] or self.values[i]:
            return False
        self._begin()
        self._touch(i)
        self.notes[i] ^= 1 << (d - 1)
        return self._commit()

    def candidates(self, i):
        m = 0x1FF
        for p in PEERS[i]:
            v = self.values[p]
            if v:
                m &= ~(1 << (v - 1))
        return m

    def fill_notes(self):
        """Pencil every possible candidate into each empty cell (one undo step)."""
        self._begin()
        for i in range(81):
            if not self.values[i]:
                m = self.candidates(i)
                if self.notes[i] != m:
                    self._touch(i)
                    self.notes[i] = m
        return self._commit()

    def reveal(self, i):
        """Write the solution digit into cell i (hint). Returns True if changed."""
        if self.given[i] or self.values[i] == self.solution[i]:
            return False
        self._begin()
        self._touch(i)
        d = self.solution[i]
        self.values[i] = d
        bit = 1 << (d - 1)
        for p in PEERS[i]:
            if self.notes[p] & bit and not self.values[p]:
                self._touch(p)
                self.notes[p] &= ~bit
        return self._commit()

    def check(self):
        """Mark filled cells that disagree with the solution. Returns how many."""
        n = 0
        for i in range(81):
            v = self.values[i]
            bad = 1 if (v and not self.given[i] and v != self.solution[i]) else 0
            self.wrong[i] = bad
            n += bad
        return n

    def clear_marks(self):
        for i in range(81):
            self.wrong[i] = 0

    def restart(self):
        self._begin()
        for i in range(81):
            if not self.given[i] and (self.values[i] or self.notes[i]):
                self._touch(i)
                self.values[i] = 0
                self.notes[i] = 0
        changed = self._commit()
        self._undo = []
        self._redo = []
        return changed

    def first_unsolved(self, start):
        """Next cell after ``start`` that is empty or wrong, wrapping; -1 if none."""
        for k in range(81):
            i = (start + k) % 81
            if self.values[i] != self.solution[i]:
                return i
        return -1
