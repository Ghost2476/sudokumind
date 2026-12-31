# SudokuMind

A goal-based AI agent that solves 9x9 Sudoku by **state-space search**.
AI Foundations 2026-2027, 4th year CS_ANGLO, University of Sousse.
Students: Rayen TURKI, Aissa LAHIOUEL. Teachers: F. SBIAA, N. OUERHANI.

No Sudoku-solving library is used. Everything is plain Python 3 (standard library + Tkinter).

## The agent

| Element | Definition |
|---|---|
| Type | Goal-based agent |
| Goal | A complete and consistent grid |
| Perceptions | The current grid (and, with Forward Checking, the current domains) |
| Actions | Assign a value to an empty cell (undone on backtrack) |
| Environment | Fully observable, deterministic, sequential, static, discrete, single agent |

The problem is modeled as a CSP: 81 variables (cells), a domain per cell, and
27 all-different constraints (9 rows, 9 columns, 9 boxes). Each cell has 20 peers.

## Algorithms (one shared recursive function, `Solver._search`)

| Variant | Cell choice | Values | Pruning |
|---|---|---|---|
| BT | first empty cell | 1 to 9 | constraint check |
| BT+MRV | fewest legal values | 1 to 9 | constraint check |
| BT+MRV+FC | fewest legal values | current domain | forward checking |
| BT+MRV+FC+Order | fewest legal values | most frequent digit first | forward checking |

Counters: attempts (values tried), backtracks (assignments undone), max depth, time (ms).

## Requirements

- Python 3.8 or newer
- Tkinter (only for the GUI)
  - Windows / macOS: included with the python.org installer
  - Ubuntu / Debian: `sudo apt install python3-tk`

## Run

On Windows use `python`; on Linux use `python3`.
