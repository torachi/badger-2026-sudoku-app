"""Number place solving and grading helpers for the offline puzzle generator (CPython).

Not deployed to the badge. Cells are indexed 0..80 row-major; digits are 1..9.
Candidates are 9-bit masks (bit d-1 set when digit d is possible).
"""

from itertools import combinations

ALL = 0x1FF

ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
BOXES = [
    [(br * 3 + r) * 9 + bc * 3 + c for r in range(3) for c in range(3)]
    for br in range(3)
    for bc in range(3)
]
UNITS = ROWS + COLS + BOXES
CELL_UNITS = [[u for u in UNITS if i in u] for i in range(81)]
PEERS = [sorted({p for u in CELL_UNITS[i] for p in u} - {i}) for i in range(81)]
PEER_SETS = [set(p) for p in PEERS]

POPCOUNT = [bin(m).count("1") for m in range(512)]
MASK_DIGITS = [[d + 1 for d in range(9) if m >> d & 1] for m in range(512)]

# Difficulty levels, matching docs/SPEC.md chapter 6.
EASY, MEDIUM, HARD, EXPERT, UNSOLVED = 1, 2, 3, 4, 5
LEVEL_NAMES = {EASY: "easy", MEDIUM: "medium", HARD: "hard", EXPERT: "expert"}


def parse(text):
    return [int(ch) if ch in "123456789" else 0 for ch in text]


def to_text(grid):
    return "".join(str(d) for d in grid)


# --------------------------------------------------------------------------
# Brute-force solver (uniqueness check and solution)
# --------------------------------------------------------------------------

def _initial_masks(grid):
    rows = [0] * 9
    cols = [0] * 9
    boxes = [0] * 9
    for i, d in enumerate(grid):
        if d:
            bit = 1 << (d - 1)
            r, c = divmod(i, 9)
            b = (r // 3) * 3 + c // 3
            if rows[r] & bit or cols[c] & bit or boxes[b] & bit:
                return None
            rows[r] |= bit
            cols[c] |= bit
            boxes[b] |= bit
    return rows, cols, boxes


def count_solutions(grid, limit=2):
    """Return (number of solutions found up to ``limit``, first solution or None)."""
    grid = list(grid)
    masks = _initial_masks(grid)
    if masks is None:
        return 0, None
    rows, cols, boxes = masks
    empties = [i for i in range(81) if grid[i] == 0]
    found = [0, None]

    def search():
        best = -1
        best_mask = 0
        best_count = 10
        for i in empties:
            if grid[i]:
                continue
            r, c = divmod(i, 9)
            m = ALL & ~(rows[r] | cols[c] | boxes[(r // 3) * 3 + c // 3])
            n = POPCOUNT[m]
            if n < best_count:
                best, best_mask, best_count = i, m, n
                if n <= 1:
                    break
        if best < 0:
            found[0] += 1
            if found[1] is None:
                found[1] = list(grid)
            return found[0] >= limit
        if best_count == 0:
            return False
        r, c = divmod(best, 9)
        b = (r // 3) * 3 + c // 3
        for d in MASK_DIGITS[best_mask]:
            bit = 1 << (d - 1)
            grid[best] = d
            rows[r] |= bit
            cols[c] |= bit
            boxes[b] |= bit
            stop = search()
            rows[r] &= ~bit
            cols[c] &= ~bit
            boxes[b] &= ~bit
            grid[best] = 0
            if stop:
                return True
        return False

    search()
    return found[0], found[1]


def random_solution(rng):
    """A uniformly shuffled complete grid."""
    grid = [0] * 81
    rows = [0] * 9
    cols = [0] * 9
    boxes = [0] * 9

    def fill(_depth):
        # Most-constrained cell first: plain row-major filling can thrash for
        # minutes on unlucky shuffles.
        i = -1
        best = 10
        for k in range(81):
            if grid[k]:
                continue
            r, c = divmod(k, 9)
            n = POPCOUNT[ALL & ~(rows[r] | cols[c] | boxes[(r // 3) * 3 + c // 3])]
            if n < best:
                i, best = k, n
                if n <= 1:
                    break
        if i < 0:
            return True
        r, c = divmod(i, 9)
        b = (r // 3) * 3 + c // 3
        digits = MASK_DIGITS[ALL & ~(rows[r] | cols[c] | boxes[b])][:]
        rng.shuffle(digits)
        for d in digits:
            bit = 1 << (d - 1)
            grid[i] = d
            rows[r] |= bit
            cols[c] |= bit
            boxes[b] |= bit
            if fill(_depth + 1):
                return True
            rows[r] &= ~bit
            cols[c] &= ~bit
            boxes[b] &= ~bit
        grid[i] = 0
        return False

    fill(0)
    return grid


# --------------------------------------------------------------------------
# Human-style grader
# --------------------------------------------------------------------------

class Grader:
    """Solve with human techniques; ``level`` is the hardest technique tier used."""

    def __init__(self, grid):
        self.grid = list(grid)
        self.cand = [0] * 81
        for i in range(81):
            if not self.grid[i]:
                m = ALL
                for p in PEERS[i]:
                    if self.grid[p]:
                        m &= ~(1 << (self.grid[p] - 1))
                self.cand[i] = m
        self.level = EASY

    # -- primitives --------------------------------------------------------
    def place(self, i, d):
        self.grid[i] = d
        self.cand[i] = 0
        bit = ~(1 << (d - 1))
        for p in PEERS[i]:
            self.cand[p] &= bit

    def eliminate(self, cells, mask):
        changed = False
        for i in cells:
            if self.cand[i] & mask:
                self.cand[i] &= ~mask
                changed = True
        return changed

    # -- tier 1 --------------------------------------------------------------
    def naked_single(self):
        for i in range(81):
            m = self.cand[i]
            if m and POPCOUNT[m] == 1:
                self.place(i, MASK_DIGITS[m][0])
                return True
        return False

    def hidden_single(self):
        for unit in UNITS:
            for d in range(9):
                bit = 1 << d
                spots = [i for i in unit if self.cand[i] & bit]
                if len(spots) == 1:
                    self.place(spots[0], d + 1)
                    return True
        return False

    # -- tier 2 --------------------------------------------------------------
    def locked_candidates(self):
        for box in BOXES:
            box_set = set(box)
            for d in range(9):
                bit = 1 << d
                spots = [i for i in box if self.cand[i] & bit]
                if len(spots) < 2:
                    continue
                for lines in (ROWS, COLS):
                    for line in lines:
                        if all(i in line for i in spots):
                            others = [i for i in line if i not in box_set]
                            if self.eliminate(others, bit):
                                return True
        for lines in (ROWS, COLS):
            for line in lines:
                line_set = set(line)
                for d in range(9):
                    bit = 1 << d
                    spots = [i for i in line if self.cand[i] & bit]
                    if len(spots) < 2:
                        continue
                    for box in BOXES:
                        if all(i in box for i in spots):
                            others = [i for i in box if i not in line_set]
                            if self.eliminate(others, bit):
                                return True
        return False

    def naked_subset(self, size):
        for unit in UNITS:
            cells = [i for i in unit if self.cand[i] and POPCOUNT[self.cand[i]] <= size]
            for combo in combinations(cells, size):
                union = 0
                for i in combo:
                    union |= self.cand[i]
                if POPCOUNT[union] == size:
                    others = [i for i in unit if i not in combo]
                    if self.eliminate(others, union):
                        return True
        return False

    # -- tier 3 --------------------------------------------------------------
    def hidden_subset(self, size):
        for unit in UNITS:
            positions = {}
            for d in range(9):
                spots = tuple(i for i in unit if self.cand[i] >> d & 1)
                if 2 <= len(spots) <= size:
                    positions[d] = spots
            for digits in combinations(positions, size):
                cells = set()
                for d in digits:
                    cells.update(positions[d])
                if len(cells) == size:
                    keep = 0
                    for d in digits:
                        keep |= 1 << d
                    changed = False
                    for i in cells:
                        if self.cand[i] & ~keep:
                            self.cand[i] &= keep
                            changed = True
                    if changed:
                        return True
        return False

    def fish(self, size):
        for d in range(9):
            bit = 1 << d
            for base, cover in ((ROWS, COLS), (COLS, ROWS)):
                lines = []
                for li, line in enumerate(base):
                    idx = tuple(k for k, i in enumerate(line) if self.cand[i] & bit)
                    if 2 <= len(idx) <= size:
                        lines.append((li, idx))
                for combo in combinations(lines, size):
                    union = set()
                    for _, idx in combo:
                        union.update(idx)
                    if len(union) != size:
                        continue
                    base_ids = {li for li, _ in combo}
                    targets = [
                        cover[k][li]
                        for k in union
                        for li in range(9)
                        if li not in base_ids
                    ]
                    if self.eliminate(targets, bit):
                        return True
        return False

    # -- tier 4 --------------------------------------------------------------
    def xy_wing(self):
        bivalue = [i for i in range(81) if POPCOUNT[self.cand[i]] == 2]
        for pivot in bivalue:
            pm = self.cand[pivot]
            wings = [i for i in PEERS[pivot] if POPCOUNT[self.cand[i]] == 2 and POPCOUNT[self.cand[i] & pm] == 1]
            for a, b in combinations(wings, 2):
                am, bm = self.cand[a], self.cand[b]
                if am & bm & pm or (am | bm) & pm != pm:
                    continue
                z = am & bm
                if POPCOUNT[z] != 1:
                    continue
                targets = [i for i in PEER_SETS[a] & PEER_SETS[b] if i != pivot]
                if self.eliminate(targets, z):
                    return True
        return False

    def xyz_wing(self):
        for pivot in range(81):
            pm = self.cand[pivot]
            if POPCOUNT[pm] != 3:
                continue
            wings = [i for i in PEERS[pivot] if POPCOUNT[self.cand[i]] == 2 and self.cand[i] & pm == self.cand[i]]
            for a, b in combinations(wings, 2):
                am, bm = self.cand[a], self.cand[b]
                if am == bm or (am | bm) != pm:
                    continue
                z = am & bm
                if POPCOUNT[z] != 1:
                    continue
                targets = [i for i in PEER_SETS[a] & PEER_SETS[b] & PEER_SETS[pivot]]
                if self.eliminate(targets, z):
                    return True
        return False

    TECHNIQUES = (
        (EASY, "naked_single"),
        (EASY, "hidden_single"),
        (MEDIUM, "locked_candidates"),
        (MEDIUM, "naked_pair"),
        (HARD, "hidden_pair"),
        (HARD, "naked_triple"),
        (HARD, "hidden_triple"),
        (HARD, "x_wing"),
        (EXPERT, "swordfish"),
        (EXPERT, "xy_wing"),
        (EXPERT, "xyz_wing"),
    )

    def naked_pair(self):
        return self.naked_subset(2)

    def naked_triple(self):
        return self.naked_subset(3)

    def hidden_pair(self):
        return self.hidden_subset(2)

    def hidden_triple(self):
        return self.hidden_subset(3)

    def x_wing(self):
        return self.fish(2)

    def swordfish(self):
        return self.fish(3)

    def solve(self, max_level=EXPERT):
        """Return the tier needed, or UNSOLVED if the techniques up to max_level stall."""
        while 0 in self.grid:
            for tier, name in self.TECHNIQUES:
                if tier <= max_level and getattr(self, name)():
                    if tier > self.level:
                        self.level = tier
                    break
            else:
                return UNSOLVED
        return self.level


def grade(grid, max_level=EXPERT):
    return Grader(grid).solve(max_level)
