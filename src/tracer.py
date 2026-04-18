from __future__ import annotations

from dataclasses import dataclass
import os


class AgentTracer:
    def on_move_start(self, algorithm, board, player) -> None:
        pass

    def on_move_end(self, algorithm, board, player, move, score, duration) -> None:
        pass

    def on_mcts_timing(self, max_iter, duration) -> None:
        pass

    def start_alphabeta_trace(self, board, player):
        return None

    def add_alphabeta_child(self, parent_token, action, board, player, label=None, pruned=False):
        return None

    def update_alphabeta_node(self, node_token, board, player, value=None, alpha=None, beta=None) -> None:
        pass

    def record_alphabeta_prune(self, parent_token, board, player, action, alpha, beta, value, pruned_actions) -> None:
        pass

    @property
    def move_times(self):
        return []


class NullTracer(AgentTracer):
    def __init__(self):
        self._move_times = []

    @property
    def move_times(self):
        return self._move_times

    def on_move_end(self, algorithm, board, player, move, score, duration) -> None:
        self._move_times.append(duration)


@dataclass
class _TreeNode:
    node_id: str
    label: str
    fillcolor: str


@dataclass
class _TreeEdge:
    parent_id: str
    child_id: str
    label: str
    color: str
    style: str


class LoggingTracer(AgentTracer):
    def __init__(self, log_enabled=False, export_ab_tree=False, export_dir="artifacts"):
        self.log_enabled = log_enabled
        self.export_ab_tree = export_ab_tree
        self.export_dir = export_dir
        self._move_times = []
        self._move_index = 0
        self._ab_tree_nodes = []
        self._ab_tree_edges = []
        self._ab_prune_events = []
        self._ab_next_node_id = 0
        self._ab_root_id = None

    @property
    def move_times(self):
        return self._move_times

    def on_move_start(self, algorithm, board, player) -> None:
        if algorithm == "alphabeta":
            self._reset_alphabeta_tree(board, player)

    def on_move_end(self, algorithm, board, player, move, score, duration) -> None:
        self._move_times.append(duration)
        self._move_index += 1
        if algorithm == "alphabeta":
            self._log(
                f"[AlphaBeta summary] move={self._move_index} best_move={move} "
                f"score={score} prunes={len(self._ab_prune_events)}"
            )
            if self.export_ab_tree:
                self._export_alphabeta_tree()

    def on_mcts_timing(self, max_iter, duration) -> None:
        avg_duration = sum(self._move_times) / len(self._move_times) if self._move_times else duration
        self._log(
            f"[MCTS timing] move={self._move_index + 1} "
            f"duration={duration:.6f}s avg={avg_duration:.6f}s "
            f"max_iter={max_iter}"
        )

    def start_alphabeta_trace(self, board, player):
        return self._ab_root_id

    def add_alphabeta_child(self, parent_token, action, board, player, label=None, pruned=False):
        fillcolor = "lightgray" if pruned else "white"
        child_id = self._add_node(board, player, label=label, fillcolor=fillcolor)
        color = "gray" if pruned else "black"
        style = "dashed" if pruned else "solid"
        self._add_edge(parent_token, child_id, str(action), color=color, style=style)
        return child_id

    def update_alphabeta_node(self, node_token, board, player, value=None, alpha=None, beta=None) -> None:
        if node_token is None:
            return
        for index, node in enumerate(self._ab_tree_nodes):
            if node.node_id == node_token:
                player_label = "WHITE" if player == 0 else "BLACK"
                lines = [f"player={player_label}", self._board_label(board)]
                if alpha is not None and beta is not None:
                    lines.append(f"alpha={alpha}, beta={beta}")
                if value is not None:
                    lines.append(f"value={value}")
                self._ab_tree_nodes[index] = _TreeNode(node.node_id, "\\n".join(lines), node.fillcolor)
                return

    def record_alphabeta_prune(self, parent_token, board, player, action, alpha, beta, value, pruned_actions) -> None:
        state = (board.compact(), player)
        message = (
            f"[AlphaBeta prune] state={state} player={player} action={action} "
            f"alpha={alpha} beta={beta} value={value} pruned={pruned_actions}"
        )
        self._ab_prune_events.append(message)
        self._log(message)
        for pruned_action in pruned_actions:
            pruned_board = board.result(pruned_action, player)
            self.add_alphabeta_child(
                parent_token,
                pruned_action,
                pruned_board,
                1 - player,
                label=f"pruned action={pruned_action}",
                pruned=True,
            )

    def _reset_alphabeta_tree(self, board, player) -> None:
        self._ab_tree_nodes = []
        self._ab_tree_edges = []
        self._ab_prune_events = []
        self._ab_next_node_id = 0
        self._ab_root_id = self._add_node(board, player, label="root", fillcolor="lightblue")

    def _board_label(self, board) -> str:
        rows = ["".join("E" if cell is None else ("W" if cell == 0 else "B") for cell in row) for row in board.board]
        return "\\n".join(rows)

    def _add_node(self, board, player, label="", fillcolor="white") -> str:
        node_id = f"n{self._ab_next_node_id}"
        self._ab_next_node_id += 1
        player_label = "WHITE" if player == 0 else "BLACK"
        base = f"player={player_label}\\n{self._board_label(board)}"
        if label:
            base = f"{label}\\n{base}"
        self._ab_tree_nodes.append(_TreeNode(node_id, base, fillcolor))
        return node_id

    def _add_edge(self, parent_id, child_id, label, color="black", style="solid") -> None:
        if parent_id is None or child_id is None:
            return
        self._ab_tree_edges.append(_TreeEdge(parent_id, child_id, label, color, style))

    def _export_alphabeta_tree(self) -> None:
        os.makedirs(self.export_dir, exist_ok=True)
        path = os.path.join(self.export_dir, f"alphabeta_tree_move_{self._move_index}.dot")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("digraph AlphaBeta {\n")
            handle.write("  rankdir=TB;\n")
            handle.write('  node [shape=box, style="rounded,filled", fontname="Helvetica"];\n')
            for node in self._ab_tree_nodes:
                safe_label = node.label.replace('"', '\\"')
                handle.write(f'  {node.node_id} [label="{safe_label}", fillcolor="{node.fillcolor}"];\n')
            for edge in self._ab_tree_edges:
                safe_label = edge.label.replace('"', '\\"')
                handle.write(
                    f'  {edge.parent_id} -> {edge.child_id} [label="{safe_label}", color="{edge.color}", style="{edge.style}"];\n'
                )
            handle.write("}\n")
        self._log(f"[AlphaBeta export] wrote search tree to {path}")

    def _log(self, message: str) -> None:
        if self.log_enabled:
            print(message)


def build_tracer(log_enabled=False, export_ab_tree=False, export_dir="artifacts"):
    if log_enabled or export_ab_tree:
        return LoggingTracer(
            log_enabled=log_enabled,
            export_ab_tree=export_ab_tree,
            export_dir=export_dir,
        )
    return NullTracer()
