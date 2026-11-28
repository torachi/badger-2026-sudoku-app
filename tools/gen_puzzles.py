#!/usr/bin/env python3
"""Generate graded number place puzzles for badge/apps/number_place/assets (CPython only).

Every puzzle has exactly one solution and can be solved without guessing,
using only the techniques of its difficulty tier (see docs/SPEC.md, chapter 6).

Output: one file per level, fixed-length 163-byte records:
    81 chars puzzle ('0' = blank) + 81 chars solution + '\\n'

Usage:
    python3 tools/gen_puzzles.py --count 200 --seed 2026
    python3 tools/gen_puzzles.py --verify          # re-check existing files
"""

import argparse
import multiprocessing as mp
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numplace_logic as sl  # noqa: E402

ASSET_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "badge", "apps", "number_place", "assets")
RECORD = 163

# Given-count window per level. Easy stops removing at its floor so the
# board stays approachable; harder levels remove as many clues as possible.
GIVENS = {
    sl.EASY: (36, 45),
    sl.MEDIUM: (28, 36),
    sl.HARD: (24, 32),
    sl.EXPERT: (22, 30),
}


def make_puzzle(target, rng):
    """Dig a random full grid down while staying unique and within ``target`` tier."""
    solution = sl.random_solution(rng)
    puzzle = solution[:]
    lo, hi = GIVENS[target]
    if target == sl.EASY:
        # Vary how far easy boards are dug so they don't all sit at the floor.
        lo = rng.randint(lo, lo + 4)
    pairs = list({tuple(sorted((i, 80 - i))) for i in range(81)})
    rng.shuffle(pairs)
    givens = 81
    for a, b in pairs:
        removed = 1 if a == b else 2
        if givens - removed < lo:
            continue
        saved = puzzle[a], puzzle[b]
        puzzle[a] = puzzle[b] = 0
        n, _ = sl.count_solutions(puzzle, 2)
        if n != 1 or sl.grade(puzzle, target) > target:
            puzzle[a], puzzle[b] = saved
            continue
        givens -= removed
    return puzzle, solution, givens


def worker(args):
    target, seed = args
    rng = random.Random(seed)
    lo, hi = GIVENS[target]
    while True:
        puzzle, solution, givens = make_puzzle(target, rng)
        if lo <= givens <= hi and sl.grade(puzzle) == target:
            return sl.to_text(puzzle) + sl.to_text(solution)


def generate(level, count, seed, procs):
    seeds = [(level, seed * 1_000_003 + level * 100_000 + k) for k in range(count * 50)]
    found = []
    seen = set()
    start = time.time()
    with mp.Pool(procs) as pool:
        for record in pool.imap_unordered(worker, seeds, chunksize=1):
            if record[:81] in seen:
                continue
            seen.add(record[:81])
            found.append(record)
            if len(found) % 25 == 0:
                print(f"  {sl.LEVEL_NAMES[level]}: {len(found)}/{count} ({time.time() - start:.0f}s)", flush=True)
            if len(found) >= count:
                pool.terminate()
                break
    found.sort()
    return found


def verify_record(record, level):
    puzzle = sl.parse(record[:81])
    solution = sl.parse(record[81:162])
    n, solved = sl.count_solutions(puzzle, 2)
    if n != 1 or solved != solution:
        return "not unique or wrong solution"
    if sl.grade(puzzle) != level:
        return f"graded {sl.grade(puzzle)}"
    lo, hi = GIVENS[level]
    givens = sum(1 for d in puzzle if d)
    if not lo <= givens <= hi:
        return f"{givens} givens"
    return None


def verify(asset_dir):
    ok = True
    for level, name in sl.LEVEL_NAMES.items():
        path = os.path.join(asset_dir, f"{name}.txt")
        data = open(path, "rb").read()
        if len(data) % RECORD:
            print(f"{name}: size {len(data)} is not a multiple of {RECORD}")
            ok = False
            continue
        records = [data[i:i + RECORD].decode() for i in range(0, len(data), RECORD)]
        bad = 0
        for k, rec in enumerate(records):
            if rec[-1] != "\n":
                problem = "missing newline"
            else:
                problem = verify_record(rec, level)
            if problem:
                bad += 1
                print(f"{name}[{k}]: {problem}")
        givens = [sum(1 for ch in r[:81] if ch != "0") for r in records]
        print(f"{name}: {len(records)} puzzles, {bad} bad, givens {min(givens)}-{max(givens)}")
        ok = ok and bad == 0
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--count", type=int, default=200, help="puzzles per level")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--procs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--levels", default="easy,medium,hard,expert")
    parser.add_argument("--out", default=ASSET_DIR)
    parser.add_argument("--verify", action="store_true", help="verify existing files and exit")
    args = parser.parse_args()

    if args.verify:
        sys.exit(0 if verify(args.out) else 1)

    os.makedirs(args.out, exist_ok=True)
    wanted = set(args.levels.split(","))
    for level, name in sl.LEVEL_NAMES.items():
        if name not in wanted:
            continue
        print(f"Generating {args.count} {name} puzzles...", flush=True)
        records = generate(level, args.count, args.seed, args.procs)
        with open(os.path.join(args.out, f"{name}.txt"), "w", newline="\n") as f:
            for rec in records:
                f.write(rec + "\n")


if __name__ == "__main__":
    main()
