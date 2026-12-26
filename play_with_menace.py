"""Play as * against MENACE (X). Optional learning is saved only with --learn."""
import argparse
import random
from menace import EMPTY, MENACE, available_moves, check_winner, is_draw
from storage import load_from_excel, save_to_excel


def print_board(board):
    for i in (0, 3, 6):
        print(" | ".join(board[i:i+3].replace(".", " ")))
        if i != 6:
            print("---------")


def player_move(board):
    while True:
        try:
            r, c = map(int, input("Your move (row column, 0–2): ").split())
            if 0 <= r <= 2 and 0 <= c <= 2 and 3*r+c in available_moves(board):
                return 3*r+c
        except ValueError:
            pass
        print("Invalid move. Try again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="menace_learning.xlsx")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--learn", action="store_true", help="Update and save the selected model after the game")
    args = parser.parse_args()
    rng = random.Random(args.seed)
    model = MENACE(rng)
    load_from_excel(model, args.model)
    board, turn = EMPTY, "X"
    print_board(board)
    try:
        while True:
            move = model.make_move(board, learn=args.learn) if turn == "X" else player_move(board)
            board = board[:move] + turn + board[move+1:]
            print_board(board)
            winner = check_winner(board)
            if winner or is_draw(board):
                print(f"Winner: {winner}" if winner else "Draw")
                if args.learn:
                    model.game_over("win" if winner == "X" else "lose" if winner == "*" else "draw")
                    save_to_excel(model, args.model)
                return
            turn = "*" if turn == "X" else "X"
    except (KeyboardInterrupt, EOFError):
        print("\nGame abandoned; model not saved.")


if __name__ == "__main__":
    main()
