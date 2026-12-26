"""Reproducible, frozen-policy learning curve against a random opponent."""
import argparse
import csv
import json
import platform
import random
from collections import Counter
from pathlib import Path

from menace import MENACE, play_game

CHECKPOINTS = (0, 100, 1_000, 10_000, 100_000)
SEEDS = (42, 123, 2026)


def evaluate(model, games, seed):
    policy_rng = random.Random(seed)
    opponent_rng = random.Random(seed + 1)
    return Counter(play_game(model, opponent_rng, learn=False, policy_rng=policy_rng)
                   for _ in range(games))


def benchmark(checkpoints=CHECKPOINTS, seeds=SEEDS, eval_games=10_000):
    rows = []
    for seed in seeds:
        model = MENACE(random.Random(seed))
        training_opponent = random.Random(seed + 1)
        trained = 0
        for checkpoint in checkpoints:
            for _ in range(checkpoint - trained):
                play_game(model, training_opponent)
            trained = checkpoint
            # Same independent evaluation seed per training run at every checkpoint;
            # seed namespaces do not overlap with the training streams.
            eval_seed = 1_000_000 + 2 * seed
            counts = evaluate(model, eval_games, eval_seed)
            rows.append(dict(seed=seed, training_games=trained, eval_games=eval_games,
                             wins=counts["win"], draws=counts["draw"], losses=counts["lose"],
                             matchboxes=len(model.boxes)))
            print(f"seed={seed} trained={trained:>6,}: {counts}", flush=True)
    return rows


def summarize(rows):
    results = []
    for n in sorted({r["training_games"] for r in rows}):
        selected = [r for r in rows if r["training_games"] == n]
        total = sum(r["eval_games"] for r in selected)
        record = {"training_games": n, "training_runs": len(selected), "eval_games": total}
        for key in ("wins", "draws", "losses"):
            count = sum(r[key] for r in selected)
            record[key] = count
            record[key[:-1] + "_rate" if key != "losses" else "loss_rate"] = count / total
        record["win_rate_min"] = min(r["wins"] / r["eval_games"] for r in selected)
        record["win_rate_max"] = max(r["wins"] / r["eval_games"] for r in selected)
        results.append(record)
    return results


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def plot_curve(summary, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x = list(range(len(summary)))
    fig, ax = plt.subplots(figsize=(10.5, 6), dpi=160)
    fig.patch.set_facecolor("#f8fafc")
    ax.set_facecolor("#ffffff")
    ax.grid(axis="y", alpha=.22)
    ax.set_axisbelow(True)
    for key, label, color in (("win_rate", "Win", "#087f74"), ("draw_rate", "Draw", "#64748b"),
                              ("loss_rate", "Loss", "#b45345")):
        values = [100 * r[key] for r in summary]
        ax.plot(x, values, "o-", lw=2.7, ms=7, color=color, label=label)
        for i, v in enumerate(values):
            offset = 9 if key == "win_rate" or (key == "loss_rate" and summary[i]["loss_rate"] >= summary[i]["draw_rate"]) or (key == "draw_rate" and summary[i]["draw_rate"] > summary[i]["loss_rate"]) else -14
            ax.annotate(f"{v:.1f}%", (i, v), xytext=(0, offset),
                        textcoords="offset points", ha="center", color=color, fontsize=9)
    ax.set_xticks(x, [f"{r['training_games']:,}" for r in summary])
    ax.set_ylim(-5, 105)
    ax.set_yticks(range(0, 101, 20), [f"{i}%" for i in range(0, 101, 20)])
    ax.set_xlabel("Training games per run (checkpoints, equally spaced)")
    ax.set_ylabel("Evaluation outcomes")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="center right", frameon=False)
    fig.suptitle("MENACE learns from experience", x=.10, y=.96, ha="left", fontsize=20, fontweight="bold")
    ax.set_title(f"Uniform random opponent · X moves first · {summary[0]['eval_games']:,} frozen-policy games per checkpoint",
                 loc="left", fontsize=10, pad=15)
    fig.tight_layout(rect=(0.03, .03, .98, .91))
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval-games", type=int, default=10_000)
    parser.add_argument("--output", type=Path, default=Path("results"))
    args = parser.parse_args()
    if args.eval_games <= 0:
        parser.error("--eval-games must be positive")
    args.output.mkdir(parents=True, exist_ok=True)
    rows = benchmark(eval_games=args.eval_games)
    summary = summarize(rows)
    write_csv(args.output / "benchmark_runs.csv", rows)
    write_csv(args.output / "benchmark_summary.csv", summary)
    plot_curve(summary, args.output / "learning_curve.png")
    (args.output / "benchmark_manifest.json").write_text(json.dumps({
        "training_seeds": list(SEEDS), "checkpoints": list(CHECKPOINTS),
        "evaluation_games_per_seed_per_checkpoint": args.eval_games,
        "training": "fresh model per seed; cumulative self-policy vs uniform random as *",
        "evaluation": "frozen policy vs uniform random as *; independent RNG streams, same seed at all checkpoints per run",
        "python": platform.python_version(),
        "reward": {"win": 3, "draw": 1, "lose": -1}, "min_weight": 1
    }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
