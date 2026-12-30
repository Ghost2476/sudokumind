"""SudokuMind - main.py: command-line entry point.
Examples:
  python main.py --level Hard                      solve with BT+MRV+FC
  python main.py --level Hard --algo BT+MRV        choose a variant
  python main.py --level Hard --benchmark          compare the 4 variants
  python main.py --generate --clues 28 --seed 7    random puzzle, unique solution
  python main.py --batch 30 --clues 30             stats over seeds 0..29
"""
import argparse
from solver import Solver, parse, display, is_goal
from puzzles import PUZZLES
from generator import generate

# name -> (mrv, fc, order)
ALGOS = {
    "BT":               (False, False, False),
    "BT+MRV":           (True,  False, False),
    "BT+MRV+FC":        (True,  True,  False),
    "BT+MRV+FC+Order":  (True,  True,  True),
}


def run(grid, algo):
    s = Solver(grid, *ALGOS[algo])
    result = s.solve()
    return s, result


def benchmark(grid, repeats=3):
    """Same puzzle, four variants. Counts are deterministic; time = median of runs."""
    print(f"{'Algorithm':<18}{'Attempts':>10}{'Backtracks':>12}{'Depth':>7}{'Time ms':>10}")
    for name in ALGOS:
        times = []
        for _ in range(repeats):
            s, res = run(grid, name)
            times.append(s.time_ms)
            assert res is not None and is_goal(res), f"{name} failed"
        times.sort()
        print(f"{name:<18}{s.attempts:>10,}{s.backtracks:>12,}{s.max_depth:>7}"
              f"{times[len(times)//2]:>10.2f}")


def batch(n, clues):
    """Mean / median / worst attempts and mean time over seeds 0..n-1."""
    stats = {name: ([], []) for name in ALGOS}
    for seed in range(n):
        grid = generate(clues, seed)
        for name in ALGOS:
            s, res = run(grid, name)
            assert res is not None and is_goal(res)
            stats[name][0].append(s.attempts)
            stats[name][1].append(s.time_ms)
    print(f"{n} generated puzzles (seeds 0..{n-1}, {clues} clues)")
    print(f"{'Algorithm':<18}{'Mean att.':>11}{'Median':>9}{'Worst':>10}{'Mean ms':>9}")
    for name, (att, ms) in stats.items():
        a = sorted(att)
        print(f"{name:<18}{sum(a)/n:>11,.0f}{a[n//2]:>9,}{a[-1]:>10,}{sum(ms)/n:>9.2f}")


def main():
    ap = argparse.ArgumentParser(description="SudokuMind - goal-based Sudoku agent")
    ap.add_argument("--level", choices=PUZZLES, default="Easy")
    ap.add_argument("--puzzle", help="81 characters (0 or . = empty)")
    ap.add_argument("--algo", choices=ALGOS, default="BT+MRV+FC")
    ap.add_argument("--generate", action="store_true", help="random puzzle")
    ap.add_argument("--clues", type=int, default=30)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--batch", type=int, metavar="N", help="stats on N generated puzzles")
    ap.add_argument("--benchmark", action="store_true", help="compare the 4 variants")
    a = ap.parse_args()
    if a.batch:
        batch(a.batch, a.clues)
        return
    try:
        if a.generate:
            grid = generate(a.clues, a.seed)
        else:
            grid = parse(a.puzzle or PUZZLES[a.level])
    except ValueError as e:
        raise SystemExit(f"Input error: {e}")
    print("Puzzle:")
    print(display(grid))
    if a.benchmark:
        benchmark(grid)
        return
    s, res = run(grid, a.algo)
    if res is None:
        print("No solution.")
        return
    print(f"\nSolution ({a.algo}):")
    print(display(res))
    print(f"attempts={s.attempts:,} backtracks={s.backtracks:,} "
          f"depth={s.max_depth} time={s.time_ms:.2f} ms")


if __name__ == "__main__":
    main()