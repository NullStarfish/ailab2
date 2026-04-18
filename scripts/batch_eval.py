#!/usr/bin/env python3

import argparse
import csv
import json
from pathlib import Path
import random
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))


from agent import Agent
from utils import BLACK, WHITE, EMPTY, Board, opposite


class RandomAgent:
    def __init__(self, color):
        self.color = color

    @property
    def move_times(self):
        return []

    def action(self, board):
        return random.choice(board.actions(self.color))


class DepthLimitedMinimaxAgent:
    def __init__(self, color, depth=2):
        self.color = color
        self.depth = depth

    @property
    def move_times(self):
        return []

    def action(self, board):
        best_score = float("-inf")
        best_move = None
        for action in board.actions(self.color):
            score = self._search(board.result(action, self.color), opposite(self.color), self.depth - 1)
            if score >= best_score:
                best_score = score
                best_move = action
        return best_move

    def _search(self, board, player, depth):
        if board.terminated():
            return board.utility(self.color)
        if depth == 0:
            return self._evaluate(board)

        scores = [self._search(board.result(action, player), opposite(player), depth - 1) for action in board.actions(player)]
        if player == self.color:
            return max(scores)
        return min(scores)

    def _evaluate(self, board):
        my_count = 0
        opp_count = 0
        for row in board.board:
            for cell in row:
                if cell == self.color:
                    my_count += 1
                elif cell == opposite(self.color):
                    opp_count += 1
        return (my_count - opp_count) / 16.0


def build_agent(kind, color, max_iter):
    if kind == "random":
        return RandomAgent(color)
    if kind == "minimax2":
        return DepthLimitedMinimaxAgent(color, depth=2)
    if kind in {"minimax", "alphabeta"}:
        return Agent(color, algorithm=kind)
    if kind == "ucb1":
        return Agent(color, algorithm="ucb1", max_iter=max_iter)
    raise ValueError(f"Unsupported agent kind: {kind}")


def play_game(mcts_iter, mcts_color, baseline_kind):
    board = Board()
    agents = {
        mcts_color: Agent(mcts_color, algorithm="ucb1", max_iter=mcts_iter),
        opposite(mcts_color): build_agent(baseline_kind, opposite(mcts_color), mcts_iter),
    }
    turn = BLACK

    while not board.terminated():
        actions = board.actions(turn)
        if actions[0] is None:
            turn = opposite(turn)
            continue
        action = agents[turn].action(board)
        board = board.result(action, turn)
        turn = opposite(turn)

    winner = board.winner()
    mcts_agent = agents[mcts_color]
    return {
        "winner": winner,
        "mcts_color": mcts_color,
        "mcts_move_times": list(mcts_agent.move_times),
    }


def summarize_games(results, games):
    wins = 0
    draws = 0
    losses = 0
    move_times = []

    for result in results:
        move_times.extend(result["mcts_move_times"])
        if result["winner"] == result["mcts_color"]:
            wins += 1
        elif result["winner"] is None:
            draws += 1
        else:
            losses += 1

    avg_move_time = sum(move_times) / len(move_times) if move_times else 0.0
    return {
        "games": games,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "win_rate": wins / games if games else 0.0,
        "avg_move_time_sec": avg_move_time,
        "mcts_total_moves": len(move_times),
    }


def run_match_set(iterations, games, baseline_kind):
    summaries = []
    for max_iter in iterations:
        game_results = []
        for game_index in range(games):
            mcts_color = BLACK if game_index % 2 == 0 else WHITE
            game_results.append(play_game(max_iter, mcts_color, baseline_kind))
        summary = summarize_games(game_results, games)
        summary["max_iter"] = max_iter
        summary["baseline"] = baseline_kind
        summaries.append(summary)
    return summaries


def write_csv(path, summaries):
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "baseline",
        "max_iter",
        "games",
        "wins",
        "draws",
        "losses",
        "win_rate",
        "avg_move_time_sec",
        "mcts_total_moves",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for summary in summaries:
            writer.writerow(summary)


def write_json(path, summaries):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(summaries, handle, ensure_ascii=False, indent=2)


def print_summary_table(summaries):
    print(
        f"{'baseline':<10} {'max_iter':>8} {'games':>5} {'wins':>5} "
        f"{'draws':>5} {'losses':>6} {'win_rate':>10} {'avg_step_s':>12}"
    )
    for summary in summaries:
        print(
            f"{summary['baseline']:<10} {summary['max_iter']:>8} {summary['games']:>5} "
            f"{summary['wins']:>5} {summary['draws']:>5} {summary['losses']:>6} "
            f"{summary['win_rate']:>10.2%} {summary['avg_move_time_sec']:>12.6f}"
        )


def parse_args():
    parser = argparse.ArgumentParser(description="Batch evaluation for MCTS on 4x4 Reversi.")
    parser.add_argument("--games", type=int, default=10, help="Number of games per max_iter setting.")
    parser.add_argument(
        "--iters",
        type=int,
        nargs="+",
        default=[50, 500, 2000],
        help="List of MCTS max_iter values to evaluate.",
    )
    parser.add_argument(
        "--baseline",
        choices=["random", "minimax2", "minimax", "alphabeta"],
        default="minimax2",
        help="Opponent used against MCTS. Default: minimax2.",
    )
    parser.add_argument("--seed", type=int, default=0, help="Random seed for reproducibility.")
    parser.add_argument(
        "--csv",
        default=str(PROJECT_ROOT / "report" / "data" / "mcts_batch_results.csv"),
        help="Path to write CSV summary.",
    )
    parser.add_argument(
        "--json",
        default=str(PROJECT_ROOT / "report" / "data" / "mcts_batch_results.json"),
        help="Path to write JSON summary.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    random.seed(args.seed)
    summaries = run_match_set(args.iters, args.games, args.baseline)
    write_csv(Path(args.csv), summaries)
    write_json(Path(args.json), summaries)
    print_summary_table(summaries)
    print(f"\nCSV: {Path(args.csv).resolve()}")
    print(f"JSON: {Path(args.json).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
