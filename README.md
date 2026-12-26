# MENACE — Matchbox Educable Noughts and Crosses Engine
![Tests](https://github.com/HerbertDaca/MENACE-project/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![Benchmark](https://img.shields.io/badge/Evaluation-150%2C000%20games-blue)
![Win rate](https://img.shields.io/badge/Win%20rate-88.68%25-brightgreen)
A tabular reinforcement learning experiment in Python, inspired by Donald Michie's MENACE. The agent learns tic-tac-toe through repeated games and weighted random action selection, without a neural network, search algorithm or hand-coded strategy.

This revision preserves the original matchbox learning rule and adds safe model loading, automated regression tests and a reproducible evaluation of learning progress.

## Results

![Learning curve](results/learning_curve.png)

Actual results from three independent training runs (seeds 42, 123 and 2026), with 10,000 evaluation games per run at each checkpoint. The table pools 30,000 evaluation games per checkpoint, with MENACE always playing X against a uniformly random opponent.

| Training games per run | Win rate | Draw rate | Loss rate |
| ---: | ---: | ---: | ---: |
| 0 | 58.08% | 13.01% | 28.91% |
| 100 | 61.07% | 12.34% | 26.58% |
| 1,000 | 66.23% | 11.81% | 21.95% |
| 10,000 | 79.78% | 9.14% | 11.08% |
| 100,000 | 88.68% | 7.01% | 4.31% |

Win rate increased by **30.59 percentage points**, and loss rate fell by **24.60 percentage points** (calculated from unrounded counts). The final win rates across the three training seeds ranged from 86.99% to 91.12%.

### Evaluation protocol

- Three fresh models, trained for 100,000 games each (300,000 training games overall).
- Cumulative checkpoints at 0, 100, 1,000, 10,000 and 100,000 training games.
- Each checkpoint is evaluated on separate games with frozen weights; unseen states receive temporary uniform weights. Evaluation cannot create persistent matchboxes, change weights, update move history or advance training RNGs.
- Training and evaluation use separate pseudo-random streams for MENACE and the opponent. Within each training run, evaluation streams are reset to the same seeds at each checkpoint for reproducible comparisons, so results across checkpoints are not independent samples.
- 150,000 evaluation games overall. The reported rates are counts divided by evaluated games; the range above summarizes between-run variability, not a confidence interval.
- The supplied historical Excel model is **not** used to initialize the benchmark.

Raw counts by seed: [benchmark_runs.csv](results/benchmark_runs.csv). Aggregated results: [benchmark_summary.csv](results/benchmark_summary.csv). Configuration: [benchmark_manifest.json](results/benchmark_manifest.json).

**Limitations:** X has a first-move advantage, which explains part of the strong untrained baseline. The benchmark measures performance against a random opponent, not optimal play, generalization to other opponents, or play as the second player. The algorithm retains exploration; it is not guaranteed to be unbeatable. Three seeds illustrate run-to-run variability but do not establish statistical significance. The x-axis uses equally spaced checkpoints, not a linear time scale.

## How MENACE learns

Each distinct board position is a matchbox. Every legal move has a positive integer weight, representing a number of beads. The initial weights follow the original implementation:

| Empty squares | Initial beads per move |
| --- | ---: |
| 9 | 4 |
| 7–8 | 3 |
| 5–6 | 2 |
| 1–4 | 1 |

A move is sampled with probability proportional to its number of beads:

`P(move | board) = weight(move) / sum(weights for legal moves)`

MENACE records each state–action pair in the current game. After a terminal result, it updates every selected action in the trajectory:

| Result | Change in beads |
| --- | ---: |
| Win | +3 |
| Draw | +1 |
| Loss | −1 |

The update is `max(1, old_weight + reward)`. This floor retains exploration and prevents all weights from becoming zero. It is the same floor as the original training script, now applied consistently in interactive learning too. Board positions are stored exactly, without rotational or reflection symmetry reduction. This is a reward-based tabular policy, not Q-learning: it has no Bellman update or estimated state-action value function.

## Quick start

Python 3.10+ (the benchmark recording includes the actual runtime version; CI is configured for Python 3.12).

```bash
python -m venv .venv
```

Activate on Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS/Linux: `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Train a fresh model (100,000 games by default):

```bash
python menace2.py --games 100000 --seed 42 --output trained.xlsx
```

Play against the included historical model, without changing its weights:

```bash
python play_with_menace.py
```

Or play against the newly trained model. Add `--learn` to update and save that model after a completed game:

```bash
python play_with_menace.py --model trained.xlsx --learn
```

Reproduce the benchmark:

```bash
python benchmark.py
```

For a quick smoke run with fewer evaluation games (but the same training checkpoints), use a separate output directory:

```bash
python benchmark.py --eval-games 100 --output smoke_results
```

## Repository structure

| File | Purpose |
| --- | --- |
| `menace.py` | Shared agent, game rules, training and frozen-policy evaluation |
| `storage.py` | Strict Excel parsing and saving, including the legacy file format |
| `menace2.py` | Training command-line interface |
| `play_with_menace.py` | Interactive game |
| `menace_learning.xlsx` | Original learned weights, preserved unchanged |
| `benchmark.py` | Multi-seed learning curve and plot generation |
| `results/` | Reproducible benchmark data, manifest and figure |
| `tests/test_menace.py` | Automated regression tests |
| `.github/workflows/tests.yml` | GitHub Actions configuration for regression tests |

## Engineering improvements

- A single agent implementation replaces the two previously duplicated classes.
- Removed execution of strings from Excel. A strict parser accepts the historical NumPy-style board format and validates coordinates, positive integral weights and complete matchboxes. Legacy zero weights migrate to 1; negative or fractional weights and invalid rows are rejected. Excel formula cells are rejected, not evaluated.
- Converted board representation from NumPy arrays to immutable nine-character strings internally; moves are integer indices, with the original Excel coordinate format retained. NumPy and pandas are no longer required.
- The original workbook is included as a compatibility fixture; interactive learning is opt-in to avoid modifying it accidentally.
- Importing a module no longer launches training or prompts for input.
- Deterministic RNG injection, independent evaluation and 20 automated regression tests cover game rules, rewards, weight floors, storage compatibility, malformed inputs and evaluation isolation.

The original policy and reward schedule are preserved; the exact random trajectory of the original unseeded implementation is not expected to be reproduced.
