import copy
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from openpyxl import Workbook

from menace import (EMPTY, MENACE, available_moves, check_winner, initial_weight,
                    is_draw, play_game)
from storage import load_from_excel, parse_board, parse_move, parse_weight, save_to_excel
from benchmark import benchmark, evaluate, summarize

ROOT = Path(__file__).resolve().parents[1]


class GameTests(unittest.TestCase):
    def test_all_winning_lines(self):
        for line in ((0,1,2), (3,4,5), (6,7,8), (0,3,6), (1,4,7), (2,5,8), (0,4,8), (2,4,6)):
            for mark in ("X", "*"):
                board = "".join(mark if i in line else "." for i in range(9))
                self.assertEqual(check_winner(board), mark)

    def test_draw_not_win(self):
        self.assertTrue(is_draw("X*XX** *XX".replace(" ", "")))
        self.assertFalse(is_draw("XXX**X*X*"))
        self.assertFalse(is_draw(EMPTY))

    def test_available_moves(self):
        self.assertEqual(available_moves("X...*...."), (1,2,3,5,6,7,8))

    def test_initial_matchbox_weights(self):
        self.assertEqual([initial_weight(n) for n in range(1,10)], [1,1,1,1,2,2,3,3,4])
        model = MENACE(random.Random(4))
        model.make_move(EMPTY)
        self.assertEqual(model.boxes[EMPTY], dict.fromkeys(range(9), 4))

    def test_weighted_selection(self):
        rng = Mock()
        rng.choices.return_value = [4]
        model = MENACE(rng)
        model.boxes[EMPTY] = dict.fromkeys(range(9), 1)
        model.boxes[EMPTY][4] = 100
        self.assertEqual(model.make_move(EMPTY), 4)
        rng.choices.assert_called_once_with(tuple(range(9)), weights=[1,1,1,1,100,1,1,1,1], k=1)

    def test_rewards_only_selected_moves(self):
        for result, expected in (("win",7), ("draw",5), ("lose",3)):
            model = MENACE(random.Random(5))
            move = model.make_move(EMPTY)
            model.game_over(result)
            self.assertEqual(model.boxes[EMPTY][move], expected)
            self.assertTrue(all(w == 4 for m,w in model.boxes[EMPTY].items() if m != move))
            self.assertEqual(model.moves_history, [])

    def test_loss_never_eliminates_move(self):
        model = MENACE(random.Random(6))
        model.boxes[EMPTY] = dict.fromkeys(range(9), 1)
        for _ in range(100):
            model.make_move(EMPTY)
            model.game_over("lose")
        self.assertEqual(model.boxes[EMPTY], dict.fromkeys(range(9), 1))

    def test_unknown_result_is_not_draw(self):
        model = MENACE()
        model.make_move(EMPTY)
        before = copy.deepcopy(model.boxes)
        with self.assertRaises(ValueError):
            model.game_over("typo")
        self.assertEqual(model.boxes, before)
        self.assertEqual(len(model.moves_history), 1)

    def test_reinforce_entire_trajectory(self):
        model = MENACE(random.Random(4))
        first = model.make_move(EMPTY)
        # X plays first, opponent plays an unoccupied cell.
        other = next(i for i in range(9) if i != first)
        board = "".join("X" if i == first else "*" if i == other else "." for i in range(9))
        second = model.make_move(board)
        model.game_over("win")
        self.assertEqual(model.boxes[EMPTY][first], 7)
        self.assertEqual(model.boxes[board][second], 6)

    def test_illegal_terminal_board_rejected(self):
        model = MENACE()
        for board in ("X", "X........", "XXX***...", ".........z"):
            with self.assertRaises(ValueError):
                model.make_move(board)

    def test_evaluation_does_not_change_any_training_state(self):
        model = MENACE(random.Random(42))
        opponent = random.Random(43)
        for _ in range(100):
            play_game(model, opponent)
        before = copy.deepcopy(model.boxes)
        rng = model.rng.getstate()
        opponent_state = opponent.getstate()
        counts = evaluate(model, 250, 1_000_084)
        self.assertEqual(sum(counts.values()), 250)
        self.assertEqual(model.boxes, before)
        self.assertEqual(model.moves_history, [])
        self.assertEqual(model.rng.getstate(), rng)
        self.assertEqual(opponent.getstate(), opponent_state)
        new = MENACE()
        evaluate(new, 10, 100)
        self.assertEqual(new.boxes, {})

    def test_eval_requires_independent_rng(self):
        with self.assertRaises(ValueError):
            play_game(MENACE(), random.Random(1), learn=False)

    def test_small_benchmark_reproducibility(self):
        rows = benchmark((0,10), (42,), 20)
        self.assertEqual(rows, benchmark((0,10), (42,), 20))
        self.assertEqual(rows[0]["matchboxes"], 0)
        for r in summarize(rows):
            self.assertEqual(r["wins"]+r["draws"]+r["losses"], 20)
            self.assertTrue(math.isclose(r["win_rate"]+r["draw_rate"]+r["loss_rate"], 1))


class StorageTests(unittest.TestCase):
    def test_legacy_board_and_move(self):
        self.assertEqual(parse_board("[['X' ' ' ' ']\n [' ' '*' ' ']\n [' ' ' ' ' ']]"), "X...*....")
        self.assertEqual(parse_move("(1, 2)"), 5)

    def test_reject_expressions(self):
        for parser in (parse_board, parse_move):
            with self.assertRaises(ValueError):
                parser("__import__('os').system('echo unsafe')")
        for move in ("(3, 0)", "(0, -1)", "(0, 0) + (1, 1)"):
            with self.assertRaises(ValueError):
                parse_move(move)

    def test_weight_validation(self):
        self.assertEqual(parse_weight(0), 1)
        self.assertEqual(parse_weight(4.0), 4)
        for value in (True, -1, 1.5, None, "3", float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                parse_weight(value)

    def test_original_workbook(self):
        model = MENACE()
        load_from_excel(model, ROOT / "menace_learning.xlsx")
        self.assertEqual(len(model.boxes), 2337)
        self.assertEqual(sum(len(b) for b in model.boxes.values()), 8305)
        self.assertEqual(model.boxes[EMPTY][4], 241749)

    def test_excel_roundtrip(self):
        model = MENACE(random.Random(7))
        for _ in range(20):
            play_game(model, random.Random(8))
        with tempfile.TemporaryDirectory() as d:
            filename = Path(d) / "model.xlsx"
            save_to_excel(model, filename)
            restored = MENACE()
            load_from_excel(restored, filename)
            self.assertEqual(model.boxes, restored.boxes)

    def test_bad_workbook_leaves_existing_model_unchanged(self):
        model = MENACE(random.Random(2))
        play_game(model, random.Random(3))
        before = copy.deepcopy(model.boxes)
        for rows in (
            [(EMPTY, "(0, 0)", 1)],  # incomplete
            [(EMPTY, "(0, 0)", 1), (EMPTY, "(0, 0)", 1)],  # duplicate
            [("X...*....", "(0, 0)", 1)],  # occupied
            [(EMPTY, "(0, 0)", "=1+2")],  # formula
        ):
            with tempfile.TemporaryDirectory() as d:
                filename = Path(d) / "bad.xlsx"
                workbook = Workbook()
                workbook.active.append(("Board","Move","Beads"))
                for row in rows:
                    workbook.active.append(row)
                workbook.save(filename)
                workbook.close()
                with self.assertRaises(ValueError):
                    load_from_excel(model, filename)
                self.assertEqual(model.boxes, before)

    def test_import_has_no_side_effects(self):
        result = subprocess.run([sys.executable, "-c", "import menace2, play_with_menace, benchmark"],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
