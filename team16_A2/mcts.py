import math as math
import random
# Nodes of the MCTS tree
class Node():
    def __init__(self,move=None,parent=None,player=None):
        self.move = move        #Move that led here
        self.parent = parent
        self.children = []
        self.player = player    #Who played move
        self.untried = None     #Moves from here without children
        self.visits = 0         #How many times this node is visited
        self.value = 0          # sum of the results, seen from player

    def ucb(self, c):
        ucb = self.value / self.visits + c * math.sqrt(math.log(self.parent.visits)/self.visits)
        return ucb

class MCTS():
    def __init__(self, sudoku_ai, state, c=0.7):
        self.ai = sudoku_ai
        self.state = state
        self.c = c
        self.root = Node(player=3 - state.current_player)
        self.root.untried = sudoku_ai.moves_to_explore(state)
        

    #Helper for stuck players
    def legal_moves(self, node):
        moves = self.ai.moves_to_explore(self.state)
        if moves:
            return moves
        # stuck: skip, unless the previous player skipped too (game over)
        return [] if node.move is None else [None]

    def select(self,played):
        node = self.root
        while(not node.untried and len(node.children) > 0 ):
            node = max(node.children, key=lambda x: x.ucb(self.c))
            reward = self.ai.make_move(self.state,node.move)
            played.append((node.move,reward))
        return node

    def expand(self,node,played):
        if node.untried is None:
            node.untried = self.legal_moves(node)
        if not node.untried: #Nothing left to expand
            return node
        move = node.untried.pop(0)
        child = (Node(move,node,self.state.current_player))
        node.children.append(child)
        reward = self.ai.make_move(self.state,child.move)
        played.append((child.move,reward))
        return child

    def backpropagate(self, node, result):
        while(node is not None):
            node.visits +=1
            if node.player == 1: 
                node.value += result
            else: 
                node.value += 1- result
            node = node.parent

    def playout(self):
        state = self.state
        board = state.board
        N, m, n = board.N, board.m, board.n
        def units(r, c):
            return ("row", r), ("col", c), ("block", r // m, c // n)

        # Setup: our own copies, so the real state never changes
        empty = set()
        left = {}  # unit -> number of empty squares
        for k, v in enumerate(board.squares):
            if v == 0:
                r, c = divmod(k, N)
                empty.add((r, c))
                for unit in units(r, c):
                    left[unit] = left.get(unit, 0) + 1

        player = state.current_player
        options = {}  # player -> squares they can play now
        for p in (1, 2):
            state.current_player = p
            options[p] = set(state.player_squares())
        state.current_player = player
        scores = {1: state.scores[0], 2: state.scores[1]}

        # Play random moves until both players are stuck
        skips = 0
        while skips < 2:
            if not options[player]:
                skips += 1
                player = 3 - player
                continue
            skips = 0

            square = random.choice(list(options[player]))
            empty.remove(square)
            options[1].discard(square)
            options[2].discard(square)

            r, c = square
            completed = 0
            for unit in units(r, c):
                left[unit] -= 1
                if left[unit] == 0:
                    completed += 1
            scores[player] += [0, 1, 3, 7][completed]

            for i in range(r - 1, r + 2):
                for j in range(c - 1, c + 2):
                    if (i, j) in empty:
                        options[player].add((i, j))
            player = 3 - player

        if scores[1] > scores[2]:
            return 1
        if scores[1] < scores[2]:
            return 0
        return 0.5

    def iterate(self):
        played = []
        node = self.select(played)
        child = self.expand(node,played)
        result = self.playout()
        for move,reward in reversed(played):
            self.ai.undo_move(self.state,move,reward)
        self.backpropagate(child,result)

    def best_move(self):
        return max(self.root.children, key=lambda x: x.visits).move    


if __name__ == "__main__":
    from pathlib import Path
    from competitive_sudoku.sudoku import parse_game_state
    from team16_A2.sudokuai import SudokuAI

    state = parse_game_state(Path("boards/empty-2x2.txt").read_text(), "rows")
    before = str(state)

    tree = MCTS(SudokuAI(), state)
    a = Node("a", tree.root, 1)
    b = Node("b", a, 2)
    tree.backpropagate(b, 0.8)
    print([(n.visits, round(n.value, 2)) for n in (b, a, tree.root)])

    tree = MCTS(SudokuAI(), state)
    for _ in range(1000):
        tree.iterate()
    print(tree.root.visits, sum(n.visits for n in tree.root.children))
    print("state restored:", str(state) == before)
    print("best move:", tree.best_move())