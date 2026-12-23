#  (C) Copyright Wieger Wesselink 2021. Distributed under the GPL-3.0-or-later
#  Software License, (See accompanying file LICENSE or copy at
#  https://www.gnu.org/licenses/gpl-3.0.txt)

import copy
import random
from competitive_sudoku.sudoku import GameState, Move, SudokuBoard
import competitive_sudoku.sudokuai


class SudokuAI(competitive_sudoku.sudokuai.SudokuAI):
    """
    Sudoku AI that computes a move for a given sudoku configuration.

    It uses minimax with alpha-beta pruning and iterative deepening, plus two heuristics:
    1) guaranteed moves: prefer moves that must be part of the sudoku's solution
    2) trapping: value squares that only we can still reach
    """

    MAX_UNCERTAIN = 6  # how many not guaranteed moves we explore in each state
    # Weight of territory when no points are close, and when points are close. They are equal
    # because lowering W_POINTS made the agent lose more, see docs/heuristics-plan.md
    W_POSITION = 2.0
    W_POINTS = 2.0

    def __init__(self):
        super().__init__()
        self.territory_weight = self.W_POSITION

    # ---------- Heuristic 1: guaranteed moves ----------

    def candidates(self, state: GameState) -> dict:
        """
        The values that can still go in every empty square of the board. This includes the
        squares that the current player cannot reach, because certain_moves needs them all.
        """
        board = state.board
        N, m, n = board.N, board.m, board.n
        # values already used in every row, column and block
        rows = [set() for _ in range(N)]
        cols = [set() for _ in range(N)]
        blocks = [set() for _ in range(N)]
        empty = []
        for k, v in enumerate(board.squares):
            r, c = divmod(k, N)
            if v == SudokuBoard.empty:
                empty.append((r, c))
            else:
                rows[r].add(v)
                cols[c].add(v)
                blocks[(r // m) * m + c // n].add(v)

        values = set(range(1, N + 1))
        cands = {
            (r, c): values - rows[r] - cols[c] - blocks[(r // m) * m + c // n]
            for r, c in empty
        }
        for t in state.taboo_moves:  # a taboo value can never be correct later on
            if t.square in cands:
                cands[t.square].discard(t.value)
        return cands

    def certain_moves(self, board: SudokuBoard, cands: dict) -> dict:
        """
        The moves that must be part of the solution, as {square: value}. A move is certain if
        its square has one candidate left (naked single), or if its value fits in only one
        square of a row, column or block (hidden single).
        """
        m, n = board.m, board.n
        certain = {}
        places = {}  # (unit, value) -> squares of that unit where the value fits
        for (r, c), values in cands.items():
            if len(values) == 1:
                certain[(r, c)] = next(iter(values))
            for v in values:
                for unit in (("row", r), ("col", c), ("block", r // m, c // n)):
                    places.setdefault((unit, v), []).append((r, c))
        for (_, v), squares in places.items():
            if len(squares) == 1:
                certain[squares[0]] = v
        return certain

    def moves_to_explore(self, state: GameState) -> list:
        """
        All certain moves of the current player, plus a random sample of uncertain ones.
        We take one value per square, because points depend on the square and not on the value.
        """
        cands = self.candidates(state)
        certain = self.certain_moves(state.board, cands)
        safe, unsure = [], []
        for square in state.player_squares():
            if square in certain:
                safe.append(Move(square, certain[square]))
            elif cands[square]:
                unsure.append(Move(square, random.choice(sorted(cands[square]))))
        if len(unsure) > self.MAX_UNCERTAIN:
            unsure = random.sample(unsure, self.MAX_UNCERTAIN)
        # Moves that score are always certain. Trying them first makes pruning work better.
        safe.sort(key=lambda move: self.move_reward(state.board, move.square), reverse=True)
        return safe + unsure

    # ---------- Heuristic 2: trapping ----------

    def reach(self, state: GameState, player: int) -> set:
        """
        All empty squares the player could ever get to. Starts from the squares they can play
        now and keeps adding empty neighbours (flood fill).
        """
        saved = state.current_player
        state.current_player = player
        stack = state.player_squares()  # squares whose neighbours we still have to check
        state.current_player = saved

        N, squares = state.board.N, state.board.squares
        seen = set(stack)
        while stack:
            r, c = stack.pop()
            for i in range(max(0, r - 1), min(N, r + 2)):
                for j in range(max(0, c - 1), min(N, c + 2)):
                    if squares[N * i + j] == SudokuBoard.empty and (i, j) not in seen:
                        seen.add((i, j))
                        stack.append((i, j))
        return seen

    def points_are_close(self, board: SudokuBoard) -> bool:
        """
        True if a row, column or block has only 1 or 2 empty squares left. With 1 we can score
        now, with 2 filling one of them may give the points to the opponent.
        """
        N, m, n = board.N, board.m, board.n
        empty = {}
        for k, v in enumerate(board.squares):
            if v == SudokuBoard.empty:
                r, c = divmod(k, N)
                for unit in (("row", r), ("col", c), ("block", r // m, c // n)):
                    empty[unit] = empty.get(unit, 0) + 1
        return any(count <= 2 for count in empty.values())

    # ---------- Playing moves inside the search ----------

    def move_reward(self, board: SudokuBoard, square) -> int:
        """
        The points for filling an empty square: 0, 1, 3 or 7 for completing 0, 1, 2 or 3
        regions. A region gets completed if this square is its only empty one.
        """
        N, m, n = board.N, board.m, board.n
        squares = board.squares
        r, c = square
        br, bc = (r // m) * m, (c // n) * n  # top-left corner of the square's block
        row = squares[N * r : N * (r + 1)]
        col = squares[c::N]
        block = []
        for i in range(br, br + m):
            block += squares[N * i + bc : N * i + bc + n]
        completed = sum(unit.count(SudokuBoard.empty) == 1 for unit in (row, col, block))
        return [0, 1, 3, 7][completed]

    def make_move(self, state: GameState, move) -> int:
        """
        Plays a move on the state itself, which is much faster than copying the state.
        None means the player is stuck and skips. Returns the reward, undo_move needs it.
        """
        reward = 0
        if move is not None:
            reward = self.move_reward(state.board, move.square)
            state.scores[state.current_player - 1] += reward
            state.board.put(move.square, move.value)
            state.occupied_squares().append(move.square)
        state.current_player = 3 - state.current_player
        return reward

    def undo_move(self, state: GameState, move, reward: int) -> None:
        """Takes back the last move, so the state is exactly as before make_move."""
        state.current_player = 3 - state.current_player
        if move is not None:
            state.occupied_squares().pop()
            state.board.put(move.square, SudokuBoard.empty)
            state.scores[state.current_player - 1] -= reward

    # ---------- Search ----------

    def evaluate_state(self, state: GameState, me: int) -> float:
        """
        Score difference plus the weighted territory difference. If neither player can move
        anymore the game is over, and winning or losing outweighs everything else.
        """
        score_diff = state.scores[me - 1] - state.scores[2 - me]
        mine, theirs = self.reach(state, me), self.reach(state, 3 - me)
        if not mine and not theirs:
            if score_diff > 0:
                return score_diff + 1000
            if score_diff < 0:
                return score_diff - 1000
            return 0
        territory = len(mine - theirs) - len(theirs - mine)
        return score_diff + self.territory_weight * territory

    def ab_minimax(self, state: GameState, depth: int, alpha, beta, me: int) -> float:
        """The value of the state for player me, looking depth moves ahead."""
        if depth == 0:
            return self.evaluate_state(state, me)

        moves = self.moves_to_explore(state)
        if not moves:
            state.current_player = 3 - state.current_player
            opponent_moves = state.player_squares()
            state.current_player = 3 - state.current_player
            if not opponent_moves:
                return self.evaluate_state(state, me)  # nobody can move: game over
            moves = [None]  # only this player is stuck, so they skip

        maximizing = state.current_player == me
        best = float("-inf") if maximizing else float("inf")
        for move in moves:
            reward = self.make_move(state, move)
            value = self.ab_minimax(state, depth - 1, alpha, beta, me)
            self.undo_move(state, move, reward)
            if maximizing:
                best = max(best, value)
                alpha = max(alpha, value)
            else:
                best = min(best, value)
                beta = min(beta, value)
            if beta <= alpha:
                break
        return best

    def compute_best_move(self, game_state: GameState) -> None:
        state = copy.deepcopy(game_state)  # the search changes this copy, not the real game
        me = state.current_player

        # Sample once, so that every depth compares the same moves
        root = self.moves_to_explore(state)
        self.propose_move(root[0])  # safety net: a certain move if there is one

        # Choose the weight once per turn, otherwise values within a search are not comparable
        close = self.points_are_close(state.board)
        self.territory_weight = self.W_POINTS if close else self.W_POSITION

        empty = state.board.squares.count(SudokuBoard.empty)
        for depth in range(1, empty + 1):  # iterative deepening
            best_value, best_move = float("-inf"), None
            for move in root:
                reward = self.make_move(state, move)
                # best_value is passed as alpha: we can already get this much
                value = self.ab_minimax(state, depth - 1, best_value, float("inf"), me)
                self.undo_move(state, move, reward)
                if value > best_value:
                    best_value, best_move = value, move
            self.propose_move(best_move)
            # try the winner of this depth first at the next depth
            root = [best_move] + [move for move in root if move is not best_move]
