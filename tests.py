"""SudokuMind - tests.py. Run: python -m unittest -v tests"""
import unittest
from solver import parse, Solver, is_goal, is_consistent, PEERS
from puzzles import PUZZLES
from main import ALGOS
from generator import generate, count_solutions


class TestModel(unittest.TestCase):
    def test_peers(self):
        self.assertTrue(all(len(p) == 20 for p in PEERS.values()))
        self.assertNotIn((4, 4), PEERS[(4, 4)])

    def test_consistent(self):
        g = parse(PUZZLES["Easy"])
        self.assertFalse(is_consistent(g, 0, 2, 5))   # 5 already in row 0
        self.assertTrue(is_consistent(g, 0, 2, 4))

    def test_bad_length(self):
        with self.assertRaises(ValueError):
            parse("123")

    def test_bad_char(self):
        with self.assertRaises(ValueError):
            parse("x" * 81)

    def test_conflicting_clues(self):
        with self.assertRaises(ValueError):
            parse("11" + "0" * 79)


class TestSolver(unittest.TestCase):
    def test_all_variants_solve_easy_and_medium(self):
        for level in ("Easy", "Medium"):
            for name, cfg in ALGOS.items():
                s = Solver(parse(PUZZLES[level]), *cfg)
                res = s.solve()
                self.assertTrue(res and is_goal(res), (level, name))

    def test_clues_unchanged(self):
        g = parse(PUZZLES["Hard"])
        res = Solver(g, True, True, False).solve()
        for r in range(9):
            for c in range(9):
                if g[r][c]:
                    self.assertEqual(res[r][c], g[r][c])

    def test_unsolvable_returns_none(self):
        g = parse("12345678." + "........9" + "0" * 63)
        self.assertIsNone(Solver(g, True, True, False).solve())

    def test_deterministic_counts(self):
        g = parse(PUZZLES["Easy"])
        a = Solver(g, True, True, False); a.solve()
        b = Solver(g, True, True, False); b.solve()
        self.assertEqual((a.attempts, a.backtracks), (b.attempts, b.backtracks))
        self.assertEqual(a.attempts, 51)   # matches the report (Easy, BT+MRV+FC)


class TestGenerator(unittest.TestCase):
    def test_unique_and_solvable(self):
        for seed in range(3):
            g = generate(30, seed)
            self.assertEqual(count_solutions(g), 1)
            self.assertTrue(is_goal(Solver(g, True, True, False).solve()))

    def test_reproducible(self):
        self.assertEqual(generate(30, 4), generate(30, 4))

    def test_clue_count(self):
        g = generate(30, 1)
        self.assertEqual(sum(1 for row in g for v in row if v), 30)


if __name__ == "__main__":
    unittest.main()