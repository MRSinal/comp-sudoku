# Search: iterative deepening, root alpha and move ordering

Status: iterative deepening is in `team16_A1`. Root alpha and move ordering are
in `team16_A2`, which plays and undoes moves on one state instead of using
`(move, child)` pairs. The code below is the version for `team16_A1`.

## Iterative deepening (already there)

The framework kills `compute_best_move` after a time limit we are not told, and
plays the last move we proposed. So we search depth 1, then 2, then 3, and
propose a move after each finished depth. A half-finished depth is ignored,
because it has only compared some of the moves.

## Root alpha

The root is our own turn: we try every move and keep the best.
`alpha` means "the score I can already guarantee".

Example, searching 2 plies deep:

1. Move A: the opponent's best reply leaves us at +3. We can guarantee 3.
2. Move B: the opponent's first reply leaves us at +1. B is worth at most 1,
   so it is already worse than A. Its other replies can be skipped.

Now, the root passes `-inf` for every move. While checking B, the search has
not been told about A's 3, so it checks all of B's replies. The fix is to pass
the best value so far.

## Move ordering

Skipping only works once a good move has been seen. So the winner of depth 2
goes first at depth 3: it is probably still good, and gives a high alpha early.

## Code

In `children`, keep each move together with its state. This also keeps them
matched when we later sample moves at random.

- `result.append(child)` in the loop becomes `result.append((move, child))`
- `result.append(child)` for a stuck player becomes `result.append((None, child))`
- both loops in `ab_minimax` become `for _, child in children:`

Then `compute_best_move` becomes:

```python
def compute_best_move(self, game_state: GameState) -> None:
    me = game_state.current_player
    root = self.children(game_state)  # list of (move, child)
    self.propose_move(random.choice(root)[0])  # safety net
    empty = game_state.board.squares.count(SudokuBoard.empty)
    for depth in range(1, empty + 1):
        best_val, best = float("-inf"), None
        for pair in root:
            # best_val is passed as alpha: "I can already get this much"
            val = self.ab_minimax(pair[1], depth - 1, best_val, float("inf"), me)
            if val > best_val:
                best_val, best = val, pair
        self.propose_move(best[0])
        # try this depth's winner first at the next depth
        root = [best] + [p for p in root if p is not best]
```

## Measured effect

Calls to `ab_minimax` at the deepest level tested. The chosen move and its
value were the same in all three versions.

| Board | Depth | Now | Root alpha | Root alpha + ordering |
|---|---|---|---|---|
| empty 3x3 | 2 | 6561 | 241 | 241 |
| empty 2x2 | 5 | 13039 | 6029 | 6029 |
| board-2x3 | 3 | 2607 | 1892 | 1833 |

Root alpha gives nearly all the gain. Ordering did nothing on the empty boards,
where the first move was already the winner, and helped slightly on board-2x3.
