import math as math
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
    def __init__(self, sudoku_ai, state, c=0.2, scale=20):
        self.ai = sudoku_ai
        self.state = state
        self.c = c
        self.root = Node(player=3 - state.current_player)
        self.root.untried = sudoku_ai.moves_to_explore(state)
        self.scale= scale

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

    def evaluate(self):
        x = self.ai.evaluate_state(self.state,1)
        return 0.5 + 0.5 * math.tanh(x / self.scale) #transform to [0,1]

    def backpropagate(self, node, result):
        while(node is not None):
            node.visits +=1
            if node.player == 1: 
                node.value += result
            else: 
                node.value += 1- result
            node = node.parent

    def iterate(self):
        played = []
        node = self.select(played)
        child = self.expand(node,played)
        result = self.evaluate()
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