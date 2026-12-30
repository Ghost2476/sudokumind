"""SudokuMind - generator.py: automatic grid generation with a unique solution.
1) build a random complete grid by backtracking (shuffled values)
2) remove clues one by one, keeping a removal only if the solution stays UNIQUE
"""
import random
from solver import PEERS, CELLS, DIGITS, is_consistent


def random_full_grid(rng):
    """Random complete consistent grid (goal state) via randomized backtracking."""
    grid = [[0] * 9 for _ in range(9)]

    def fill(k):
        if k == 81:
            return True
        r, c = CELLS[k]
        vals = list(DIGITS)
        rng.shuffle(vals)                      # random value order -> random grid
        for v in vals:
            if is_consistent(grid, r, c, v):
                grid[r][c] = v
                if fill(k + 1):
                    return True
                grid[r][c] = 0
        return False

    fill(0)
    return grid


def count_solutions(grid, limit=2):
    """Number of solutions, stopping at `limit` (MRV backtracking on a copy)."""
    g = [row[:] for row in grid]
    count = 0

    def rec():
        nonlocal count
        best, best_vals = None, None
        for r, c in CELLS:                     # MRV: fewest legal values
            if g[r][c] == 0:
                vals = [v for v in DIGITS if is_consistent(g, r, c, v)]
                if best is None or len(vals) < len(best_vals):
                    best, best_vals = (r, c), vals
                    if len(vals) <= 1:
                        break
        if best is None:
            count += 1                         # complete grid = one solution
            return
        r, c = best
        for v in best_vals:
            g[r][c] = v
            rec()
            g[r][c] = 0
            if count >= limit:
                return

    rec()
    return count


def generate(clues=30, seed=None):
    """Puzzle with exactly one solution and (at best) `clues` given digits."""
    rng = random.Random(seed)
    grid = random_full_grid(rng)
    order = CELLS[:]
    rng.shuffle(order)
    n = 81
    for r, c in order:
        if n <= clues:
            break
        v = grid[r][c]
        grid[r][c] = 0
        if count_solutions(grid) != 1:         # uniqueness lost -> put it back
            grid[r][c] = v
        else:
            n -= 1
    return grid