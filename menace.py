"""One shared implementation of the original MENACE matchbox algorithm."""
from __future__ import annotations

import random
from functools import lru_cache

EMPTY = "........."
LINES = ((0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7),
         (2, 5, 8), (0, 4, 8), (2, 4, 6))
REWARDS = {"win": 3, "draw": 1, "lose": -1}


@lru_cache(maxsize=20000)
def available_moves(board: str) -> tuple[int, ...]:
    return tuple(i for i, cell in enumerate(board) if cell == ".")


@lru_cache(maxsize=20000)
def check_winner(board: str) -> str | None:
    for a, b, c in LINES:
        if board[a] != "." and board[a] == board[b] == board[c]:
            return board[a]
    return None


def is_draw(board: str) -> bool:
    return "." not in board and check_winner(board) is None


def initial_weight(n: int) -> int:
    if not 1 <= n <= 9:
        raise ValueError("A matchbox needs 1–9 legal moves")
    return 4 if n == 9 else 3 if n >= 7 else 2 if n >= 5 else 1


def validate_board(board: str) -> None:
    if not isinstance(board, str) or len(board) != 9 or set(board) - {".", "X", "*"}:
        raise ValueError("Board must contain nine cells: '.', 'X' or '*'")
    if board.count("X") != board.count("*") or check_winner(board) or "." not in board:
        raise ValueError("Board must be a nonterminal position with X to move")


class MENACE:
    """X always starts; matchboxes are indexed by exact board, not symmetry."""
    def __init__(self, rng: random.Random | None = None):
        self.rng = rng if rng is not None else random.Random()
        self.boxes: dict[str, dict[int, int]] = {}
        self.moves_history: list[tuple[str, int]] = []

    def make_move(self, board: str, *, learn: bool = True,
                  rng: random.Random | None = None) -> int:
        validate_board(board)
        moves = available_moves(board)
        box = self.boxes.get(board)
        if box is None:
            box = dict.fromkeys(moves, initial_weight(len(moves)))
            if learn:
                self.boxes[board] = box
        generator = rng if rng is not None else self.rng
        move = generator.choices(moves, weights=[box[m] for m in moves], k=1)[0]
        if learn:
            self.moves_history.append((board, move))
        return move

    def game_over(self, result: str) -> None:
        if result not in REWARDS:
            raise ValueError(f"Unknown result: {result!r}")
        reward = REWARDS[result]
        for board, move in self.moves_history:
            self.boxes[board][move] = max(1, self.boxes[board][move] + reward)
        self.moves_history.clear()


def play_game(menace: MENACE, opponent_rng: random.Random, *,
              learn: bool = True, policy_rng: random.Random | None = None) -> str:
    """A full game; evaluation requires its own RNG and never updates matchboxes."""
    if not learn and policy_rng is None:
        raise ValueError("Evaluation requires a separate policy RNG")
    if learn and menace.moves_history:
        raise ValueError("Previous game has not been finalized")
    board = EMPTY
    turn = "X"
    while True:
        move = (menace.make_move(board, learn=learn, rng=policy_rng)
                if turn == "X" else opponent_rng.choice(available_moves(board)))
        board = board[:move] + turn + board[move + 1:]
        winner = check_winner(board)
        if winner or is_draw(board):
            result = "win" if winner == "X" else "lose" if winner == "*" else "draw"
            if learn:
                menace.game_over(result)
            return result
        turn = "*" if turn == "X" else "X"
