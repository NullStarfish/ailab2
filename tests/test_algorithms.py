import os
import random
import shutil
import sys
import tempfile
import unittest


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC_ROOT = os.path.join(PROJECT_ROOT, "src")
if SRC_ROOT not in sys.path:
    sys.path.insert(0, SRC_ROOT)


from agent import Agent
from utils import BLACK, EMPTY, WHITE, Board, Record


class BoardRuleTests(unittest.TestCase):
    def test_actions_detect_leftward_capture_near_edge(self):
        board = Board(
            [
                [EMPTY, EMPTY, EMPTY, EMPTY],
                [BLACK, WHITE, EMPTY, EMPTY],
                [EMPTY, EMPTY, EMPTY, EMPTY],
                [EMPTY, EMPTY, EMPTY, EMPTY],
            ]
        )

        self.assertIn((1, 2), board.actions(BLACK))

    def test_result_flips_leftward_pieces_on_same_row(self):
        board = Board(
            [
                [EMPTY, EMPTY, EMPTY, EMPTY],
                [BLACK, WHITE, EMPTY, EMPTY],
                [EMPTY, EMPTY, EMPTY, EMPTY],
                [EMPTY, EMPTY, EMPTY, EMPTY],
            ]
        )

        next_board = board.result((1, 2), BLACK)

        self.assertEqual(next_board.board[1][0], BLACK)
        self.assertEqual(next_board.board[1][1], BLACK)
        self.assertEqual(next_board.board[1][2], BLACK)


class AgentFeatureTests(unittest.TestCase):
    def test_mcts_action_records_timing(self):
        random.seed(0)
        agent = Agent(BLACK, algorithm="ucb1", max_iter=5, log_enabled=False)
        board = Board()

        move = agent.action(board)

        self.assertIn(move, board.actions(BLACK))
        self.assertEqual(len(agent.move_times), 1)
        self.assertGreaterEqual(agent.move_times[0], 0.0)

    def test_alphabeta_export_writes_dot_with_pruned_nodes(self):
        export_dir = tempfile.mkdtemp(prefix="ab-tree-", dir=PROJECT_ROOT)
        self.addCleanup(lambda: shutil.rmtree(export_dir, ignore_errors=True))

        agent = Agent(
            BLACK,
            algorithm="alphabeta",
            log_enabled=False,
            export_ab_tree=True,
            export_dir=export_dir,
        )
        board = Board()

        move = agent.action(board)

        self.assertIn(move, board.actions(BLACK))
        exported = os.path.join(export_dir, "alphabeta_tree_move_1.dot")
        self.assertTrue(os.path.exists(exported))
        with open(exported, "r", encoding="utf-8") as handle:
            dot = handle.read()
        self.assertIn("digraph AlphaBeta", dot)
        self.assertIn('fillcolor="lightgray"', dot)


class RecordTests(unittest.TestCase):
    def test_record_tracks_visits_and_average(self):
        record = Record([(0, 1)])

        record.update(1, (0, 1))
        record.update(-1, (0, 1))

        self.assertEqual(record.n, 2)
        self.assertEqual(record.times((0, 1)), 2)
        self.assertEqual(record.average((0, 1)), 0)


if __name__ == "__main__":
    unittest.main()
