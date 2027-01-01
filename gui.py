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

NAVY = "#0B3C6D"
ORANGE = "#FF8417"
BLUE = "#D96B0B"          # warm orange for values found by the agent
CREAM = "#FCF8EE"
CARD = "#FFFDF8"
BACK = "#FFE0C2"          # pale orange: cell just undone (backtrack)
MUTED = "#6F6257"
BORDER = "#E8B98F"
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


class OrangeSelector(tk.Frame):
    """Custom dropdown whose field and popup use the SudokuMind orange theme."""
    def __init__(self, parent, values, width=18, state="readonly", **kwargs):
        super().__init__(
            parent, bg=BORDER, bd=0, highlightthickness=0,
            takefocus=0
        )
        self.values = list(values)
        self.value = tk.StringVar()
        self._callback = None
        self._popup = None
        self._listbox = None

        self.display = tk.Button(
            self, textvariable=self.value, command=self._toggle,
            bg=CARD, fg=NAVY, activebackground=CREAM,
            activeforeground=NAVY, relief="flat", bd=0,
            highlightthickness=0, anchor="w", padx=9, pady=6,
            font=(FONT, 10), cursor="hand2",
            width=width, compound="right"
        )
        self.display.pack(fill="both", expand=True, padx=1, pady=1)

        self.arrow = tk.Label(
            self.display, text="▾", bg=CARD, fg=ORANGE,
            font=(FONT, 12, "bold"), padx=7
        )
        self.arrow.place(relx=1.0, rely=0.5, anchor="e")
        self.display.bind("<Enter>", self._hover_on)
        self.display.bind("<Leave>", self._hover_off)
        self.arrow.bind("<Button-1>", lambda _e: self._toggle())

    def get(self):
        return self.value.get()

    def set(self, value):
        self.value.set(value)

    def bind(self, sequence=None, func=None, add=None):
        # Preserve the small subset of ttk.Combobox's bind API used by this GUI.
        if sequence == "<<ComboboxSelected>>":
            self._callback = func
            return
        return super().bind(sequence, func, add)

    def _hover_on(self, _event=None):
        self.configure(bg=ORANGE)

    def _hover_off(self, _event=None):
        if self._popup is None:
            self.configure(bg=BORDER)

    def _toggle(self):
        if self._popup is not None:
            self._close()
        else:
            self._open()

    def _open(self):
        popup = tk.Toplevel(self)
        popup.withdraw()
        popup.overrideredirect(True)
        popup.configure(bg=ORANGE)
        popup.transient(self.winfo_toplevel())

        listbox = tk.Listbox(
            popup, height=min(len(self.values), 8),
            width=max(16, self.display.cget("width")),
            bg=CARD, fg=NAVY, selectbackground=ORANGE,
            selectforeground=CREAM, activestyle="none",
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=ORANGE, highlightcolor=ORANGE,
            font=(FONT, 10), exportselection=False
        )
        for item in self.values:
            listbox.insert("end", item)

        try:
            index = self.values.index(self.get())
            listbox.selection_set(index)
            listbox.see(index)
        except ValueError:
            pass

        listbox.pack(fill="both", expand=True, padx=1, pady=1)
        listbox.bind("<ButtonRelease-1>", self._choose)
        listbox.bind("<Return>", self._choose)
        listbox.bind("<Escape>", lambda _e: self._close())

        self._popup = popup
        self._listbox = listbox
        popup.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        popup.geometry(f"+{x}+{y}")
        popup.deiconify()
        popup.lift()
        listbox.focus_set()

    def _choose(self, _event=None):
        if self._listbox is None:
            return
        selection = self._listbox.curselection()
        if selection:
            self.value.set(self.values[selection[0]])
            callback = self._callback
            self._close()
            if callback:
                callback(None)
        else:
            self._close()

    def _close(self):
        popup = self._popup
        self._popup = None
        self._listbox = None
        if popup is not None and popup.winfo_exists():
            popup.destroy()
        self.configure(bg=BORDER)



class App:
    def __init__(self, root):
        self.root = root
        root.title("SudokuMind - goal-based Sudoku agent")
        root.configure(bg=CREAM)
        root.resizable(True, True)
        self.givens = parse(PUZZLES["Easy"])      # initial state (clues)
        self.grid = [row[:] for row in self.givens]
        self.solution, self.steps, self.pos = None, [], 0
        self.job, self.last, self.last_kind = None, None, None
        self.logo = self.icon = None
        self._build()
        self.set_puzzle(self.givens)

    # ---------- visual helpers ----------
    def _configure_styles(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            "Sudoku.Vertical.TScrollbar",
            background=ORANGE,
            troughcolor=CREAM,
            bordercolor=CREAM,
            arrowcolor=CREAM,
        )

    def _button(self, parent, text, cmd, color=ORANGE, **kw):
        # Allow individual buttons to override the default padding and font.
        padx = kw.pop("padx", 13)
        pady = kw.pop("pady", 7)
        font = kw.pop("font", (FONT, 9, "bold"))
        return tk.Button(
            parent, text=text, command=cmd,
            bg=color, fg=CREAM, activebackground=NAVY if color == ORANGE else ORANGE,
            activeforeground=CREAM, relief="flat", bd=0,
            padx=padx, pady=pady, cursor="hand2",
            font=font, **kw
        )

    def _label(self, parent, text, **kw):
        return tk.Label(parent, text=text, bg=CARD, fg=NAVY, **kw)

    def _section(self, parent, number, title, hint=""):
        outer = tk.Frame(parent, bg=BORDER, bd=0, highlightthickness=0)
        outer.pack(fill="x", pady=(0, 11))
        card = tk.Frame(outer, bg=CARD, padx=13, pady=10)
        card.pack(fill="both", expand=True, padx=1, pady=1)

        heading = tk.Frame(card, bg=CARD)
        heading.pack(fill="x")
        tk.Label(
            heading, text=number, bg=ORANGE, fg=CREAM,
            font=(FONT, 9, "bold"), padx=8, pady=3
        ).pack(side="left", padx=(0, 8))
        tk.Label(
            heading, text=title.upper(), bg=CARD, fg=NAVY,
            font=(FONT, 10, "bold")
        ).pack(side="left", anchor="w")
        if hint:
            tk.Label(
                card, text=hint, bg=CARD, fg=MUTED,
                font=(FONT, 8), wraplength=440, justify="left"
            ).pack(anchor="w", pady=(5, 8))
        content = tk.Frame(card, bg=CARD)
        content.pack(fill="x")
        return content

    def _field_label(self, parent, text):
        return tk.Label(parent, text=text, bg=CARD, fg=NAVY,
                        font=(FONT, 9, "bold"))

    # ---------- layout ----------
    def _build(self):
        self._configure_styles()
        # Start maximized on Windows; keep a sensible fallback elsewhere.
        self.root.minsize(1120, 760)
        try:
            self.root.state("zoomed")
        except tk.TclError:
            self.root.geometry("1440x900")

        # Header / brand bar
        head = tk.Frame(self.root, bg=NAVY, height=82)
        head.pack(fill="x")
        head.pack_propagate(False)

        logo_candidates = ("logo.png", "logo.PNG")
        for filename in logo_candidates:
            try:
                path = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
                self.icon = tk.PhotoImage(file=path)
                self.root.iconphoto(True, self.icon)
                factor = max(1, self.icon.height() // LOGO_H)
                self.logo = self.icon.subsample(factor, factor) if factor > 1 else self.icon
                tk.Label(head, image=self.logo, bg=NAVY).pack(
                    side="left", padx=(18, 12), pady=8
                )
                break
            except tk.TclError:
                self.icon = self.logo = None

        titles = tk.Frame(head, bg=NAVY)
        titles.pack(side="left", pady=12)
        tk.Label(titles, text="SudokuMind", bg=NAVY, fg=CREAM,
                 font=(FONT, 23, "bold")).pack(anchor="w")
        tk.Label(titles, text="SUDOKU AI  •  STATE-SPACE SEARCH",
                 bg=NAVY, fg=ORANGE, font=(FONT, 9, "bold")).pack(anchor="w")
        tk.Label(head, text="AI FOUNDATIONS 2026–2027", bg=NAVY, fg=CREAM,
                 font=(FONT, 9, "bold")).pack(side="right", padx=22)

        # Thin orange signature line
        tk.Frame(self.root, bg=ORANGE, height=4).pack(fill="x")

        body = tk.Frame(self.root, bg=CREAM)
        body.pack(fill="both", expand=True, padx=18, pady=16)

        # Left panel: board and legend
        left_shell = tk.Frame(body, bg=BORDER, padx=1, pady=1)
        left_shell.pack(side="left", anchor="n")
        left = tk.Frame(left_shell, bg=CARD, padx=12, pady=12)
        left.pack()
        tk.Label(left, text="PUZZLE BOARD", bg=CARD, fg=NAVY,
                 font=(FONT, 10, "bold")).pack(anchor="w", pady=(0, 9))

        size = 9 * CELL + 4
        self.canvas = tk.Canvas(left, width=size, height=size, bg="white",
                                highlightthickness=1, highlightbackground=BORDER)
        self.canvas.pack()

        legend = tk.Frame(left, bg=CARD)
        legend.pack(fill="x", pady=(10, 0))
        for color, text in [(NAVY, "Given"), (BLUE, "Agent"), (ORANGE, "Current"),
                            (BACK, "Backtrack")]:
            tk.Label(legend, bg=color, width=2, height=1,
                     relief="flat").pack(side="left")
            tk.Label(legend, text=text, bg=CARD, fg=MUTED,
                     font=(FONT, 8)).pack(side="left", padx=(4, 9))

        self.status = tk.StringVar(value="")
        tk.Label(left, textvariable=self.status, bg=CARD, fg=ORANGE,
                 wraplength=size, justify="left",
                 font=(FONT, 9, "bold")).pack(anchor="w", pady=(12, 0))

        # Right panel: scrollable workflow sections. This keeps the Results
        # section reachable on smaller displays while the window can maximize.
        right_shell = tk.Frame(body, bg=CREAM)
        right_shell.pack(side="left", fill="both", expand=True, padx=(18, 0))
        right_canvas = tk.Canvas(
            right_shell, bg=CREAM, highlightthickness=0, bd=0
        )
        right_scroll = ttk.Scrollbar(
            right_shell, orient="vertical", command=right_canvas.yview,
            style="Sudoku.Vertical.TScrollbar"
        )
        right_canvas.configure(yscrollcommand=right_scroll.set)
        right_scroll.pack(side="right", fill="y")
        right_canvas.pack(side="left", fill="both", expand=True)

        right = tk.Frame(right_canvas, bg=CREAM)
        right_window = right_canvas.create_window(
            (0, 0), window=right, anchor="nw"
        )

        def _sync_right_width(event):
            right_canvas.itemconfigure(right_window, width=event.width)

        def _sync_right_scroll(_event=None):
            right_canvas.configure(scrollregion=right_canvas.bbox("all"))

        right_canvas.bind("<Configure>", _sync_right_width)
        right.bind("<Configure>", _sync_right_scroll)

        def _wheel_scroll(event):
            # Windows wheel delta is normally +/-120.
            right_canvas.yview_scroll(int(-event.delta / 120), "units")

        right_canvas.bind("<Enter>", lambda _e: right_canvas.bind_all(
            "<MouseWheel>", _wheel_scroll
        ))
        right_canvas.bind("<Leave>", lambda _e: right_canvas.unbind_all(
            "<MouseWheel>"
        ))

        sec = self._section(
            right, "01", "Choose a puzzle",
            "Select a ready level, generate a new puzzle, or enter your own grid."
        )
        self._field_label(sec, "Ready level").grid(row=0, column=0, sticky="w", pady=4)
        self.level = OrangeSelector(
            sec, values=list(PUZZLES), width=15
        )
        self.level.set("Easy")
        self.level.grid(row=0, column=1, padx=(12, 18), pady=4, sticky="w")
        self.level.bind("<<ComboboxSelected>>", lambda e: self.on_level())

        self._field_label(sec, "Random clues").grid(row=1, column=0, sticky="w", pady=4)
        self.clues = tk.Spinbox(
            sec, from_=17, to=60, width=6, bg=CARD, fg=NAVY,
            buttonbackground=ORANGE, relief="flat", bd=1,
            highlightthickness=1, highlightbackground=BORDER,
            highlightcolor=ORANGE, font=(FONT, 10), justify="center"
        )
        self.clues.delete(0, "end")
        self.clues.insert(0, "30")
        self.clues.grid(row=1, column=1, padx=(12, 18), pady=4, sticky="w")
        self._button(sec, "＋  Generate", self.on_generate, ORANGE).grid(
            row=1, column=2, padx=4, sticky="w"
        )

        self._field_label(sec, "Your own grid").grid(row=2, column=0, sticky="w", pady=4)
        self.entry = tk.Entry(
            sec, width=27, bg=CREAM, fg=NAVY, insertbackground=ORANGE,
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=ORANGE,
            font=(FONT, 10)
        )
        self.entry.grid(row=2, column=1, columnspan=2, padx=(12, 8),
                        pady=5, sticky="ew", ipady=7)
        self._button(sec, "Load grid", self.on_load, NAVY).grid(
            row=2, column=3, padx=4, sticky="w"
        )
        tk.Label(
            sec,
            text="Enter 81 characters in row order (left to right, top to bottom). "
                 "Use 0 or . for an empty cell.",
            bg=CARD, fg=MUTED, font=(FONT, 8), wraplength=560, justify="left"
        ).grid(
            row=3, column=1, columnspan=3, sticky="w",
            padx=(12, 0), pady=(0, 3)
        )

        sec = self._section(
            right, "02", "Choose an algorithm",
            "Same agent, four search strategies. Select one strategy or compare all four."
        )
        self.algo = OrangeSelector(
            sec, values=list(ALGOS), width=24
        )
        self.algo.set("BT+MRV+FC")
        self.algo.grid(row=0, column=0, padx=(0, 10), pady=3, sticky="w")
        self.algo.bind("<<ComboboxSelected>>", lambda e: self.show_help())
        self.help = tk.StringVar()
        tk.Label(sec, textvariable=self.help, bg=CARD, fg=MUTED,
                 wraplength=480, justify="left", font=(FONT, 8)).grid(
            row=1, column=0, columnspan=4, sticky="w", pady=(5, 2)
        )
        self.show_help()

        actions = tk.Frame(sec, bg=CARD)
        actions.grid(row=2, column=0, columnspan=4, sticky="w", pady=(9, 2))
        self._button(actions, "▶  SOLVE WITH AGENT", self.solve, ORANGE,
                     padx=17, pady=9, font=(FONT, 10, "bold")).pack(side="left", padx=(0, 8))
        self._button(actions, "Compare all 4", self.compare, NAVY).pack(side="left", padx=3)
        self._button(actions, "Reset", self.reset, NAVY).pack(side="left", padx=3)
        self._button(actions, "Skip", self.skip, NAVY).pack(side="left", padx=3)

        sec = self._section(
            right, "03", "Animation settings",
            "Animation only changes how the search is replayed; it never changes the result."
        )
        self.animate = tk.BooleanVar(value=True)
        tk.Checkbutton(
            sec, text="Animate the search", variable=self.animate,
            bg=CARD, fg=NAVY, activebackground=CARD, activeforeground=ORANGE,
            selectcolor=CREAM, font=(FONT, 9), cursor="hand2"
        ).grid(row=0, column=0, sticky="w")
        self._field_label(sec, "Playback speed").grid(
            row=0, column=1, padx=(22, 8), sticky="e"
        )
        self.speed = OrangeSelector(
            sec, values=list(SPEEDS), width=18
        )
        self.speed.set("Normal (5 steps)")
        self.speed.grid(row=0, column=2, sticky="w")

        sec = self._section(
            right, "04", "Performance results",
            "Solve updates the selected algorithm. Compare all 4 fills every row; "
            "time is measured on this PC."
        )
        for j, col in enumerate(COLS):
            tk.Label(sec, text=col.upper(), bg=CARD, fg=ORANGE,
                     font=(FONT, 8, "bold")).grid(
                row=0, column=j, padx=7, pady=(2, 7),
                sticky="w" if j == 0 else "e"
            )
        self.cells, self.labels = {}, {}
        for i, name in enumerate(ALGOS, start=1):
            self.cells[name], self.labels[name] = [], []
            row_bg = CREAM if i % 2 == 0 else CARD
            for j in range(len(COLS)):
                var = tk.StringVar(value=name if j == 0 else "—")
                lab = tk.Label(
                    sec, textvariable=var, bg=row_bg, fg=NAVY,
                    font=(FONT, 9, "bold" if j == 0 else "normal"),
                    padx=7, pady=5
                )
                lab.grid(row=i, column=j, padx=1, pady=1,
                         sticky="ew" if j == 0 else "e")
                self.cells[name].append(var)
                self.labels[name].append(lab)
        for j in range(len(COLS)):
            sec.grid_columnconfigure(j, weight=1 if j == 0 else 0)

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
                var.set(name if j == 0 else "—")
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