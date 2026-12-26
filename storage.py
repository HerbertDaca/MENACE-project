"""Safe, validated Excel persistence, including the original NumPy board format."""
from __future__ import annotations

import re
from pathlib import Path
from openpyxl import Workbook, load_workbook
from menace import MENACE, available_moves, validate_board

CELL = r"'([ X*])'"
ROW = r"\[" + r"\s+".join([CELL] * 3) + r"\]"
LEGACY_BOARD = re.compile(r"\s*\[\s*" + r"\s+".join([ROW] * 3) + r"\s*\]\s*")
MOVE = re.compile(r"\(\s*([0-2])\s*,\s*([0-2])\s*\)")


def parse_board(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Board must be text")
    match = LEGACY_BOARD.fullmatch(value)
    board = "".join(match.groups()).replace(" ", ".") if match else value
    validate_board(board)
    return board


def parse_move(value: object) -> int:
    if isinstance(value, str) and (match := MOVE.fullmatch(value)):
        return 3 * int(match[1]) + int(match[2])
    raise ValueError("Move must be a coordinate pair (row, column), each 0–2")


def parse_weight(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Beads must be a nonnegative integer")
    if not (0 <= value < float("inf")) or int(value) != value:
        raise ValueError("Beads must be a nonnegative integer")
    # Old interactive code allowed zero; restore the training invariant.
    return max(1, int(value))


def load_from_excel(menace: MENACE, filename: str | Path) -> None:
    if menace.moves_history:
        raise ValueError("Cannot load during a game")
    workbook = load_workbook(filename, read_only=True, data_only=False)
    boxes: dict[str, dict[int, int]] = {}
    try:
        rows = iter(workbook.active.values)
        if next(rows, None) != ("Board", "Move", "Beads"):
            raise ValueError("Expected columns: Board, Move, Beads")
        for line, row in enumerate(rows, 2):
            try:
                if len(row) != 3:
                    raise ValueError("Expected exactly three columns")
                board = parse_board(row[0])
                move = parse_move(row[1])
                weight = parse_weight(row[2])
                if move not in available_moves(board):
                    raise ValueError("Move is not legal on this board")
                box = boxes.setdefault(board, {})
                if move in box:
                    raise ValueError("Duplicate board/move")
                box[move] = weight
            except ValueError as exc:
                raise ValueError(f"Excel row {line}: {exc}") from exc
        for board, box in boxes.items():
            if set(box) != set(available_moves(board)):
                raise ValueError(f"Incomplete matchbox: {board}")
    finally:
        workbook.close()
    # Transactional load: invalid input leaves the original policy intact.
    menace.boxes = boxes


def save_to_excel(menace: MENACE, filename: str | Path) -> None:
    if menace.moves_history:
        raise ValueError("Cannot save during a game")
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(("Board", "Move", "Beads"))
    for board, box in sorted(menace.boxes.items()):
        for move, weight in sorted(box.items()):
            # Write the legacy representation so the original Excel data format
            # stays recognizable, without requiring NumPy or executing strings.
            cells = board.replace(".", " ")
            legacy = "[" + "\n ".join(
                "[" + " ".join(repr(c) for c in cells[i:i+3]) + "]"
                for i in (0, 3, 6)) + "]"
            sheet.append((legacy, str(divmod(move, 3)), weight))
    try:
        workbook.save(filename)
    finally:
        workbook.close()
