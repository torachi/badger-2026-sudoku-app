"""Unit tests for the badge-independent Number Place modules (run with pytest under CPython)."""

import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "badge", "apps", "number_place")
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import board as bd  # noqa: E402
import puzzles as pz  # noqa: E402
import numplace_logic as sl  # noqa: E402

ASSETS = os.path.join(APP, "assets")

# A record from our own generated bank (assets/medium.txt, index 0).
PUZZLE = "000000000705040800008073901407850000800000004000014602904260500006080407000000000"
SOLUTION = "149628375735149826628573941467852139812936754593714682984267513256381497371495268"

GIVEN = next(i for i in range(81) if PUZZLE[i] != "0")  # 9: digit 7
# Empty cells of row 0 (all empty) and two empty cells in different boxes.
E = [i for i in range(81) if PUZZLE[i] == "0"]


def sol(i):
    return int(SOLUTION[i])


def new_board():
    return bd.Board(PUZZLE, SOLUTION)


def test_peers():
    assert all(len(p) == 20 for p in bd.PEERS)
    assert 1 in bd.PEERS[0] and 9 in bd.PEERS[0] and 10 in bd.PEERS[0]
    assert 40 not in bd.PEERS[0]


def test_givens_are_locked():
    b = new_board()
    assert b.is_given(GIVEN)
    assert not b.set_value(GIVEN, 1)
    assert not b.erase(GIVEN)
    assert not b.toggle_note(GIVEN, 1)


def test_set_value_toggle_and_counts():
    b = new_board()
    assert b.remaining(4) == 9 - PUZZLE.count("4")
    assert b.set_value(0, 4)
    assert b.values[0] == 4
    assert b.remaining(4) == 9 - PUZZLE.count("4") - 1
    assert b.set_value(0, 4)  # same digit again clears it
    assert b.values[0] == 0


def test_conflicts():
    b = new_board()
    b.set_value(0, 7)  # 7 is given at cell 9 (same column and box)
    assert b.conflicts[0] and b.conflicts[9]
    b.undo()
    assert not b.conflicts[9]


def test_auto_notes_and_undo_group():
    b = new_board()
    b.toggle_note(2, 4)
    b.toggle_note(19, 4)  # row 2, box 0: not a peer of cell 3
    b.set_value(3, 4, auto_notes=True)  # row 0 contains cell 2
    assert not b.notes[2] & 0b1000
    assert b.notes[19] & 0b1000
    b.undo()
    assert b.values[3] == 0 and b.notes[2] & 0b1000
    b.redo()
    assert b.values[3] == 4 and not b.notes[2] & 0b1000


def test_notes_hidden_by_value_are_restored():
    b = new_board()
    b.toggle_note(2, 1)
    b.toggle_note(2, 2)
    b.set_value(2, 4)
    assert b.notes[2] == 0b11
    b.erase(2)
    assert b.values[2] == 0 and b.notes[2] == 0b11
    b.erase(2)
    assert b.notes[2] == 0


def test_toggle_note_ignored_on_filled_cell():
    b = new_board()
    b.set_value(2, 4)
    assert not b.toggle_note(2, 1)


def test_fill_notes_matches_candidates():
    b = new_board()
    assert b.fill_notes()
    g = sl.Grader(sl.parse(PUZZLE))
    for i in range(81):
        if PUZZLE[i] == "0":
            assert b.notes[i] == g.cand[i]
    b.undo()
    assert all(n == 0 for n in b.notes)


def test_reveal_check_and_solve():
    b = new_board()
    wrong = 1 if sol(2) != 1 else 2
    b.set_value(2, wrong)
    assert b.check() == 1 and b.wrong[2]
    b.set_value(2, sol(2))
    assert not b.wrong[2]
    i = b.first_unsolved(0)
    while i >= 0:
        b.reveal(i)
        i = b.first_unsolved(i)
    assert b.is_full() and b.is_solved()


def test_restart_clears_history():
    b = new_board()
    b.set_value(2, 4)
    b.toggle_note(3, 6)
    b.restart()
    assert b.values_text() == PUZZLE and not any(b.notes)
    assert not b.can_undo()


def test_serialisation_round_trip():
    b = new_board()
    b.set_value(2, 4)
    b.toggle_note(3, 6)
    b.toggle_note(3, 9)
    c = bd.Board(b.puzzle_text(), b.solution_text(), b.values_text(), b.notes_text())
    assert c.values == b.values and list(c.notes) == list(b.notes)
    assert len(b.notes_text()) == 243


def test_undo_limit():
    b = new_board()
    for k in range(bd.UNDO_LIMIT + 50):
        b.toggle_note(2, 1 + k % 9)
    assert len(b._undo) == bd.UNDO_LIMIT


def test_is_grid_text():
    assert bd.is_grid_text(PUZZLE)
    assert not bd.is_grid_text(PUZZLE[:-1])
    assert not bd.is_grid_text(PUZZLE[:-1] + "x")
    assert not bd.is_grid_text(None)


def test_transform_preserves_validity_and_level():
    rng = random.Random(1)
    rnd = rng.randrange
    p0 = sl.parse(PUZZLE)
    level = sl.grade(p0)
    for _ in range(30):
        p, s = pz.transform(PUZZLE, SOLUTION, rnd)
        grid = sl.parse(p)
        n, solved = sl.count_solutions(grid)
        assert n == 1 and sl.to_text(solved) == s
        assert sum(1 for d in grid if d) == sum(1 for d in p0 if d)
        assert sl.grade(grid) == level


def test_coprime_step_visits_all():
    rng = random.Random(3)
    for n in (1, 2, 7, 300):
        step = pz.coprime_step(n, rng.randrange)
        assert len({(5 + k * step) % n for k in range(n)}) == n


def test_puzzle_bank():
    """Every record: right size, unique solution, solution matches, graded level."""
    for level in range(4):
        n = pz.count(level, ASSETS)
        assert n >= 100
        sample = random.Random(level).sample(range(n), 40) + [0, n - 1]
        for idx in sample:
            p, s = pz.load(level, idx, ASSETS)
            assert bd.is_grid_text(p) and bd.is_grid_text(s)
            count, solved = sl.count_solutions(sl.parse(p))
            assert count == 1 and sl.to_text(solved) == s
            assert sl.grade(sl.parse(p)) == level + 1


# -- saved data -----------------------------------------------------------------

import store  # noqa: E402


def saved_game(b):
    return {"lv": 1, "p": b.puzzle_text(), "s": b.solution_text(), "val": b.values_text(),
            "notes": b.notes_text(), "cur": 40, "mode": 0, "ms": 1234, "hints": 0, "miss": 0}


def test_sanitize_accepts_valid_state():
    b = new_board()
    b.set_value(0, 4)
    loaded = store.defaults()
    loaded["game"] = saved_game(b)
    loaded["settings"]["timer"] = False
    loaded["order"]["2"] = [5, 7, 3, 300]
    loaded["stats"]["0"] = [2, 60000, 130000]
    state = store.sanitize(loaded)
    assert state["game"] == loaded["game"]
    assert state["settings"]["timer"] is False
    assert state["order"]["2"] == [5, 7, 3, 300]
    assert state["stats"]["0"] == [2, 60000, 130000]


def test_sanitize_rejects_damaged_data():
    b = new_board()
    for key, bad in (("p", "x" * 81), ("val", "1" * 81), ("notes", "zz"), ("cur", 81),
                     ("lv", 9), ("mode", True), ("ms", -1)):
        g = saved_game(b)
        g[key] = bad
        loaded = store.defaults()
        loaded["game"] = g
        assert store.sanitize(loaded)["game"] is None, key
    assert store.sanitize(None) == store.defaults()
    assert store.sanitize({"v": 99, "game": saved_game(b)})["game"] is None
    junk = {"v": 1, "settings": {"timer": "no"}, "order": {"0": [1, 2]}, "stats": {"1": "x"}}
    state = store.sanitize(junk)
    assert state["settings"]["timer"] is True and state["order"] == {} and state["stats"] == {}


def test_record_win_and_best():
    state = store.defaults()
    assert store.record_win(state, 0, 90000, 0)
    assert not store.record_win(state, 0, 95000, 0)
    assert not store.record_win(state, 0, 10000, 2)  # hints: no best time
    assert state["stats"]["0"] == [3, 90000, 195000]


def test_format_time():
    assert store.format_time(0) == "00:00"
    assert store.format_time(754000) == "12:34"
    assert store.format_time(3723000) == "1:02:03"
