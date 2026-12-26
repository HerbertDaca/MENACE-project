"""Train MENACE from scratch against a uniformly random opponent."""
import argparse
import random

from menace import MENACE, play_game
from storage import save_to_excel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--games", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="trained.xlsx")
    args = parser.parse_args()
    if args.games < 0:
        parser.error("--games must be nonnegative")
    model = MENACE(random.Random(args.seed))
    opponent = random.Random(args.seed + 1)
    for _ in range(args.games):
        play_game(model, opponent)
    save_to_excel(model, args.output)
    print(f"Trained on {args.games:,} games; {len(model.boxes):,} matchboxes. Saved {args.output}")


if __name__ == "__main__":
    main()
