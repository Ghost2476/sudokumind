"""SudokuMind - gui.py: Tkinter interface with animated search.
Layout: header (logo + title) | board + legend (left) | 4 steps (right):
  1 Choose a puzzle  2 Choose an algorithm  3 Animation  4 Results
The solver never imports Tkinter: it only calls on_step(r, c, v) after each action.
We record those steps, then replay them on screen (so the window never freezes).
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from solver import Solver, parse
from puzzles import PUZZLES
from generator import generate
from main import ALGOS

NAVY, ORANGE, BLUE, CREAM = "#0B3C6D", "#FF8417", "#0B66AA", "#FCF8EE"
BACK = "#FFE0C2"          # pale orange: cell just undone (backtrack)
CELL = 52                 # board cell size in pixels
LOGO_H = 56               # logo height in the header (any file size is scaled)
FONT = "Helvetica"
SPEEDS = {"Slow (1 step)": 1, "Normal (5 steps)": 5,
          "Fast (50 steps)": 50, "Turbo (500 steps)": 500}   # steps per refresh
HELP = {                  # one line shown under the algorithm menu
    "BT": "Backtracking (DFS): first empty cell, values 1-9. The baseline.",
    "BT+MRV": "MRV: picks the cell with the fewest legal values (fail-first).",
    "BT+MRV+FC": "Forward checking: removes the value from neighbours, cuts empty domains. Default.",
    "BT+MRV+FC+Order": "Adds the natural ordering: most frequent digit first.",
}
COLS = ("Algorithm", "Attempts", "Backtracks", "Depth", "Time (ms)")


class App:
    def __init__(self, root):
        self.root = root
        root.title("SudokuMind - goal-based Sudoku agent")
        root.configure(bg=CREAM)
        root.resizable(False, False)
        self.givens = parse(PUZZLES["Easy"])      # initial state (clues)
        self.grid = [row[:] for row in self.givens]
        self.solution, self.steps, self.pos = None, [], 0
        self.job, self.last, self.last_kind = None, None, None
        self.logo = self.icon = None
        self._build()
        self.set_puzzle(self.givens)

    # ---------- small widget helpers ----------
    def _button(self, parent, text, cmd, color, **kw):
        return tk.Button(parent, text=text, command=cmd, bg=color, fg="white",
                         activebackground=color, activeforeground="white",
                         relief="flat", padx=12, pady=5, cursor="hand2",
                         font=(FONT, 10, "bold"), **kw)

    def _section(self, parent, title, hint=""):
        tk.Label(parent, text=title.upper(), bg=CREAM, fg=ORANGE,
                 font=(FONT, 9, "bold")).pack(anchor="w", pady=(12, 0))
        if hint:
            self._label(parent, hint, font=(FONT, 8)).pack(anchor="w")
        frame = tk.Frame(parent, bg=CREAM)
        frame.pack(fill="x", pady=(2, 0))
        return frame

    def _label(self, parent, text, **kw):
        return tk.Label(parent, text=text, bg=CREAM, fg=NAVY, **kw)

    # ---------- layout ----------
    def _build(self):
        head = tk.Frame(self.root, bg=NAVY)
        head.pack(fill="x")
        try:                                      # same logo as the report
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.png")
            self.icon = tk.PhotoImage(file=path)  # keep references or Tk drops them
            self.root.iconphoto(True, self.icon)
            f = max(1, self.icon.height() // LOGO_H)
            self.logo = self.icon.subsample(f, f) if f > 1 else self.icon
            tk.Label(head, image=self.logo, bg=NAVY).pack(side="left", padx=10, pady=6)
        except tk.TclError:
            pass                                  # no logo file: GUI still works
        titles = tk.Frame(head, bg=NAVY)
        titles.pack(side="left")
        tk.Label(titles, text="SudokuMind", bg=NAVY, fg=CREAM,
                 font=(FONT, 22, "bold")).pack(anchor="w")
        tk.Label(titles, text="Sudoku AI  \u2022  State-Space Search", bg=NAVY,
                 fg=ORANGE, font=(FONT, 10)).pack(anchor="w")
        tk.Label(head, text="AI Foundations 2026-2027", bg=NAVY, fg=CREAM,
                 font=(FONT, 9)).pack(side="right", padx=14)

        body = tk.Frame(self.root, bg=CREAM)
        body.pack(padx=14, pady=12)

        # ----- left: board + legend -----
        left = tk.Frame(body, bg=CREAM)
        left.pack(side="left", anchor="n")
        size = 9 * CELL + 4
        self.canvas = tk.Canvas(left, width=size, height=size, bg="white",
                                highlightthickness=0)
        self.canvas.pack()
        legend = tk.Frame(left, bg=CREAM)
        legend.pack(fill="x", pady=(8, 0))
        for color, text in [(NAVY, "given clue"), (BLUE, "found by agent"),
                            (ORANGE, "latest assignment"), (BACK, "backtrack")]:
            tk.Label(legend, bg=color, width=2, relief="solid", bd=1).pack(side="left")
            self._label(legend, text, font=(FONT, 8)).pack(side="left", padx=(3, 10))
        self.status = tk.StringVar(value="")
        tk.Label(left, textvariable=self.status, bg=CREAM, fg=BLUE, wraplength=size,
                 justify="left", font=(FONT, 10, "bold")).pack(anchor="w", pady=(8, 0))

        # ----- right: the 4 steps -----
        right = tk.Frame(body, bg=CREAM)
        right.pack(side="left", anchor="n", padx=(18, 0))

        sec = self._section(right, "1. Choose a puzzle",
                            "Pick a ready level, generate a random one, or type your own.")
        self._label(sec, "Ready level").grid(row=0, column=0, sticky="w")
        self.level = ttk.Combobox(sec, values=list(PUZZLES), width=12, state="readonly")
        self.level.set("Easy")
        self.level.grid(row=0, column=1, padx=6, pady=2, sticky="w")
        self.level.bind("<<ComboboxSelected>>", lambda e: self.on_level())
        self._label(sec, "Random, clues").grid(row=1, column=0, sticky="w")
        self.clues = tk.Spinbox(sec, from_=17, to=60, width=5)
        self.clues.delete(0, "end")
        self.clues.insert(0, "30")
        self.clues.grid(row=1, column=1, padx=6, pady=2, sticky="w")
        self._button(sec, "Generate", self.on_generate, BLUE).grid(row=1, column=2)
        self._label(sec, "Your own").grid(row=2, column=0, sticky="w")
        self.entry = tk.Entry(sec, width=22)
        self.entry.grid(row=2, column=1, columnspan=2, padx=6, pady=2, sticky="w")
        self._button(sec, "Load", self.on_load, NAVY).grid(row=2, column=3, padx=4)
        self._label(sec, "81 characters, 0 or . = empty", font=(FONT, 8)).grid(
            row=3, column=1, columnspan=3, sticky="w", padx=6)

        sec = self._section(right, "2. Choose an algorithm, then solve",
                            "Same agent, four search strategies: compare them.")
        self.algo = ttk.Combobox(sec, values=list(ALGOS), width=20, state="readonly")
        self.algo.set("BT+MRV+FC")
        self.algo.grid(row=0, column=0, padx=(0, 8), pady=2, sticky="w")
        self.algo.bind("<<ComboboxSelected>>", lambda e: self.show_help())
        self.help = tk.StringVar()
        tk.Label(sec, textvariable=self.help, bg=CREAM, fg=BLUE, wraplength=400,
                 justify="left", font=(FONT, 8)).grid(row=1, column=0, columnspan=3,
                                                      sticky="w")
        self.show_help()
        row = tk.Frame(sec, bg=CREAM)
        row.grid(row=2, column=0, columnspan=3, pady=6, sticky="w")
        tk.Button(row, text="\u25B6  SOLVE WITH AGENT", command=self.solve, bg=ORANGE,
                  fg="white", activebackground=ORANGE, activeforeground="white",
                  relief="flat", padx=16, pady=8, cursor="hand2",
                  font=(FONT, 11, "bold")).pack(side="left", padx=(0, 8))
        self._button(row, "Compare all 4", self.compare, BLUE).pack(side="left", padx=3)
        self._button(row, "Reset", self.reset, NAVY).pack(side="left", padx=3)
        self._button(row, "Skip", self.skip, NAVY).pack(side="left", padx=3)

        sec = self._section(right, "3. Animation (display only)",
                            "Replays the search on the board. Speed never changes the results.")
        self.animate = tk.BooleanVar(value=True)
        tk.Checkbutton(sec, text="Animate the search", variable=self.animate,
                       bg=CREAM, fg=NAVY, activebackground=CREAM,
                       selectcolor="white").grid(row=0, column=0, sticky="w")
        self._label(sec, "Speed").grid(row=0, column=1, padx=(14, 4))
        self.speed = ttk.Combobox(sec, values=list(SPEEDS), width=16, state="readonly")
        self.speed.set("Normal (5 steps)")
        self.speed.grid(row=0, column=2)

        sec = self._section(right, "4. Results",
                            "One row per algorithm. Counts are deterministic; time depends on the PC.")
        self.cells, self.labels = {}, {}
        for j, col in enumerate(COLS):
            self._label(sec, col, font=(FONT, 9, "bold")).grid(
                row=0, column=j, padx=6, sticky="w" if j == 0 else "e")
        for i, name in enumerate(ALGOS, start=1):
            self.cells[name], self.labels[name] = [], []
            for j in range(len(COLS)):
                var = tk.StringVar(value=name if j == 0 else "-")
                lab = tk.Label(sec, textvariable=var, bg=CREAM, fg=NAVY,
                               font=(FONT, 10))
                lab.grid(row=i, column=j, padx=6, pady=1, sticky="w" if j == 0 else "e")
                self.cells[name].append(var)
                self.labels[name].append(lab)

    def show_help(self):
        self.help.set(HELP[self.algo.get()])

    # ---------- drawing ----------
    def draw(self):
        cv = self.canvas
        cv.delete("all")
        for r in range(9):
            for c in range(9):
                x, y = 2 + c * CELL, 2 + r * CELL
                v = self.grid[r][c]
                fill, color = "white", NAVY if self.givens[r][c] else BLUE
                if (r, c) == self.last:
                    if self.last_kind == "assign":
                        fill, color = ORANGE, "white"
                    else:
                        fill = BACK
                cv.create_rectangle(x, y, x + CELL, y + CELL, fill=fill, outline="")
                if v:
                    weight = "bold" if self.givens[r][c] else "normal"
                    cv.create_text(x + CELL // 2, y + CELL // 2, text=str(v),
                                   fill=color, font=(FONT, 21, weight))
        for i in range(10):                     # thick lines between 3x3 boxes
            w = 3 if i % 3 == 0 else 1
            p = 2 + i * CELL
            cv.create_line(2, p, 2 + 9 * CELL, p, width=w, fill=NAVY)
            cv.create_line(p, 2, p, 2 + 9 * CELL, width=w, fill=NAVY)

    # ---------- results table ----------
    def clear_results(self):
        for name in ALGOS:
            for j, var in enumerate(self.cells[name]):
                var.set(name if j == 0 else "-")
                self.labels[name][j].config(fg=NAVY, font=(FONT, 10))

    def fill_row(self, name, s, solved):
        vals = (name, f"{s.attempts:,}", f"{s.backtracks:,}",
                str(s.max_depth) if solved else "-", f"{s.time_ms:.2f}")
        for j, v in enumerate(vals):
            self.cells[name][j].set(v)

    # ---------- actions ----------
    def cancel(self):
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None

    def set_puzzle(self, grid):
        self.cancel()
        self.givens = [row[:] for row in grid]
        self.grid = [row[:] for row in grid]
        self.solution, self.steps, self.pos, self.last = None, [], 0, None
        self.clear_results()
        n = sum(1 for r in grid for v in r if v)
        self.status.set(f"{n} clues, {81 - n} empty cells. Choose an algorithm and press Solve.")
        self.draw()

    def on_level(self):
        self.set_puzzle(parse(PUZZLES[self.level.get()]))

    def on_generate(self):
        try:
            n = int(self.clues.get())
            if not 17 <= n <= 80:
                raise ValueError
        except ValueError:
            messagebox.showerror("Input error", "Clues must be a number from 17 to 80.")
            return
        self.status.set("Generating a puzzle with a unique solution...")
        self.root.update_idletasks()
        self.set_puzzle(generate(n))

    def on_load(self):
        try:
            self.set_puzzle(parse(self.entry.get()))
        except ValueError as e:
            messagebox.showerror("Input error", str(e))

    def reset(self):
        self.set_puzzle(self.givens)

    def solve(self):
        self.cancel()
        self.grid = [row[:] for row in self.givens]
        self.last = None
        name = self.algo.get()
        cfg = ALGOS[name]
        self.status.set(f"Searching with {name}...")
        self.root.update_idletasks()
        s = Solver(self.givens, *cfg)             # timed run, no callback
        self.solution = s.solve()
        for lab in self.labels[name]:
            lab.config(fg=ORANGE, font=(FONT, 10, "bold"))
        self.fill_row(name, s, self.solution is not None)
        if self.solution is None:
            self.status.set("The puzzle has no solution.")
            self.draw()
            return
        if not self.animate.get():
            self.skip()
            return
        rec = []                                  # second run only records steps
        Solver(self.givens, *cfg, on_step=lambda r, c, v: rec.append((r, c, v))).solve()
        self.steps, self.pos = rec, 0
        self.status.set(f"Animating {len(rec):,} steps...")
        self.tick()

    def compare(self):
        """Run the four variants on the current puzzle and fill the whole table."""
        self.cancel()
        self.grid = [row[:] for row in self.givens]
        self.last = None
        self.clear_results()
        self.draw()
        stats = {}
        for name, cfg in ALGOS.items():
            self.status.set(f"Comparing... running {name}")
            self.root.update_idletasks()
            s = Solver(self.givens, *cfg)
            res = s.solve()
            if res is None:
                self.status.set("The puzzle has no solution.")
                return
            self.solution = res
            self.fill_row(name, s, True)
            stats[name] = s.attempts
        best = min(stats, key=stats.get)          # fewest attempts in orange
        for lab in self.labels[best]:
            lab.config(fg=ORANGE, font=(FONT, 10, "bold"))
        self.skip()
        self.status.set(f"Compared 4 algorithms. Fewest attempts: {best}.")

    def tick(self):
        for _ in range(SPEEDS[self.speed.get()]):
            if self.pos >= len(self.steps):
                break
            r, c, v = self.steps[self.pos]
            self.grid[r][c] = v
            self.last, self.last_kind = (r, c), ("assign" if v else "undo")
            self.pos += 1
        self.draw()
        if self.pos < len(self.steps):
            self.job = self.root.after(40, self.tick)
        else:
            self.skip()

    def skip(self):
        self.cancel()
        if self.solution:
            self.grid = [row[:] for row in self.solution]
            self.last = None
            self.status.set("Goal reached: complete and consistent grid.")
            self.draw()


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()