"""SudokuMind - solver.py
Goal-based agent: Sudoku as a CSP solved by state-space search (DFS/backtracking).
One shared recursive function _search serves all four variants.
"""
import time

DIGITS = range(1, 10)
CELLS = [(r, c) for r in range(9) for c in range(9)]


def _peers(r, c):
    """The 20 other cells sharing a row, column or 3x3 box with (r, c)."""
    p = {(r, j) for j in range(9)} | {(i, c) for i in range(9)}
    br, bc = 3 * (r // 3), 3 * (c // 3)
    p |= {(br + i, bc + j) for i in range(3) for j in range(3)}
    p.discard((r, c))
    return sorted(p)


# Constraint graph, built once: cell -> its 20 peers.
PEERS = {cell: _peers(*cell) for cell in CELLS}


def parse(text):
    """81 chars (digits, 0 or . = empty) -> 9x9 grid. Raises ValueError on bad input."""
    s = "".join(ch for ch in text if not ch.isspace())
    if len(s) != 81:
        raise ValueError(f"Puzzle must have 81 cells, got {len(s)}.")
    grid = []
    for r in range(9):
        row = []
        for c in range(9):
            ch = s[9 * r + c]
            if ch in "0.":
                row.append(0)
            elif ch in "123456789":
                row.append(int(ch))
            else:
                raise ValueError(f"Invalid character {ch!r} at row {r+1}, col {c+1}.")
        grid.append(row)
    for r, c in CELLS:  # conflicting clues?
        v = grid[r][c]
        if v:
            for pr, pc in PEERS[(r, c)]:
                if grid[pr][pc] == v:
                    raise ValueError(f"Conflict: {v} at row {r+1}, col {c+1} "
                                     f"and row {pr+1}, col {pc+1}.")
    return grid


def to_string(grid):
    return "".join(str(v) for row in grid for v in row)


def display(grid):
    """Console display of the grid."""
    lines = []
    for r in range(9):
        if r % 3 == 0:
            lines.append("+-------+-------+-------+")
        row = "|"
        for c in range(9):
            row += " " + (str(grid[r][c]) if grid[r][c] else ".")
            if c % 3 == 2:
                row += " |"
        lines.append(row)
    lines.append("+-------+-------+-------+")
    return "\n".join(lines)


def is_consistent(grid, r, c, v):
    """Constraint check: v appears in none of the 20 peers of (r, c)."""
    return all(grid[i][j] != v for i, j in PEERS[(r, c)])


def is_goal(grid):
    """Goal test: complete and consistent."""
    return all(grid[r][c] != 0 and
               all(grid[i][j] != grid[r][c] for i, j in PEERS[(r, c)])
               for r, c in CELLS)


class Solver:
    """mrv / fc / order switch the heuristics on or off.
    BT = (F,F,F) | BT+MRV = (T,F,F) | BT+MRV+FC = (T,T,F) | +Order = (T,T,T)"""

    def __init__(self, grid, mrv=False, fc=False, order=False, on_step=None):
        self.grid = [row[:] for row in grid]
        self.mrv, self.fc, self.order = mrv, fc, order
        self.on_step = on_step          # callback for GUI animation
        self.empty = [c for c in CELLS if self.grid[c[0]][c[1]] == 0]
        self.attempts = self.backtracks = self.max_depth = 0
        self.time_ms = 0.0
        self.domains = {}
        if fc:  # domain of each empty cell = digits not used by its peers
            for (r, c) in self.empty:
                used = {self.grid[i][j] for i, j in PEERS[(r, c)]}
                self.domains[(r, c)] = set(DIGITS) - used

    def solve(self):
        """Returns the solved grid, or None if no solution."""
        t0 = time.perf_counter()
        ok = self._search(0)
        self.time_ms = (time.perf_counter() - t0) * 1000
        return self.grid if ok else None

    def _legal(self, r, c):
        return [v for v in DIGITS if is_consistent(self.grid, r, c, v)]

    def _select_cell(self):
        """Variable choice. BT: first empty. MRV: fewest legal values (ties: reading order)."""
        free = [c for c in self.empty if self.grid[c[0]][c[1]] == 0]
        if not self.mrv:
            return free[0]
        if self.fc:
            return min(free, key=lambda c: len(self.domains[c]))
        return min(free, key=lambda c: len(self._legal(*c)))

    def _order_values(self, values):
        """Value choice. Natural order 1-9, or most frequent digit in grid first."""
        if not self.order:
            return sorted(values)
        count = {v: 0 for v in DIGITS}
        for row in self.grid:
            for v in row:
                if v:
                    count[v] += 1
        return sorted(values, key=lambda v: (-count[v], v))

    def _search(self, depth):
        if depth == len(self.empty):
            return True                          # goal test
        r, c = self._select_cell()
        values = self.domains[(r, c)] if self.fc else DIGITS
        for v in self._order_values(list(values)):
            self.attempts += 1
            if not is_consistent(self.grid, r, c, v):
                continue
            self.grid[r][c] = v                  # action: assign
            self.max_depth = max(self.max_depth, depth + 1)
            if self.on_step:
                self.on_step(r, c, v)
            removed, alive = [], True
            if self.fc:                          # forward checking
                for p in PEERS[(r, c)]:
                    if not self.grid[p[0]][p[1]] and v in self.domains[p]:
                        self.domains[p].remove(v)
                        removed.append(p)
                        if not self.domains[p]:
                            alive = False        # domain wipe-out
                            break
            if alive and self._search(depth + 1):
                return True
            for p in removed:                    # undo pruning
                self.domains[p].add(v)
            self.grid[r][c] = 0                  # undo assignment
            self.backtracks += 1
            if self.on_step:
                self.on_step(r, c, 0)
        return False
