# Heuristics plan

Status: all steps are implemented in `team16_A2/sudokuai.py`. `team16_A1` is unchanged.

## Game facts we rely on

- Points depend only on the square filled, never on the value: 0, 1, 3 or 7
  for completing 0, 1, 2 or 3 of its row, column and block.
- A legal-looking move that makes the sudoku unsolvable becomes taboo: the
  square stays empty, we score 0 and the turn ends.
- Repeating a value in a row, column or block, or playing a known taboo move,
  loses the game.
- A player with no reachable empty squares is stuck permanently.
- Movement is in 8 directions, so a diagonal wall does not block anyone.

## Heuristic 1: guaranteed moves

A move is guaranteed when:

- its square has one candidate left (naked single), or
- its value fits in one square of a row, column or block (hidden single).

Rules:

- Compute candidates for all empty squares, not only the reachable ones.
- Remove taboo values from the candidates.
- Explore all guaranteed moves, plus a random sample of uncertain squares with
  one value each. Start with 6.
- At the root, sample once and reuse the list at every depth.

## Heuristic 2: trapping

- `reach(player)`: flood-fill through empty squares from the squares the player
  can play now. This is everything they could ever reach.
- `territory` = squares only we can reach - squares only they can reach.
- Evaluation = score difference + `w` * territory.

## Rule for choosing between points and position

- Every row, column and block has 3 or more empty squares, or is full: high
  `w`, because no points are close.
- Any of them has 1 or 2 empty squares: low `w`. With 1 we can score now; with
  2, filling one may give the opponent the points.

**Result: lowering `w` did not help.** Versions with a lower `w` when points are
close lost more, so both weights are now 2 and the rule has no effect. It is
still in the code (`points_are_close`, `W_POSITION`, `W_POINTS`) to try other
values.

## Build order

1. `(move, child)` pairs, root alpha and move ordering: see [search.md](search.md)
2. `candidates` and `certain_moves`
3. `moves_to_explore` (guaranteed + sample)
4. `reach` and `territory`, with a fixed `w`
5. The rule that switches `w`
6. Replace `deepcopy` with make/undo moves (about two thirds of search time)

After each step, play a batch of games from both sides against the previous
version.

## Results

All on empty boards, half of the games from each side, 0.3s per move unless noted.

Final version (both weights 2) against `team16_A1`:

| Board | Won | Drawn | Lost | Average points |
|---|---|---|---|---|
| 2x2 | 12 | 0 | 0 | 14.9 - 4.1 |
| 2x3 | 12 | 0 | 0 | 20.6 - 7.6 |
| 3x3 | 11 | 1 | 0 | 31.2 - 8.6 |
| 3x4 | 6 | 0 | 0 | 42.7 - 9.8 |

Choosing the weights on 3x3 (`W_POSITION` / `W_POINTS`):

| Version | Against | Won | Lost | Time per move |
|---|---|---|---|---|
| 0.5 / 0.1 | 0 / 0 (no territory) | 10 | 2 | 0.3s |
| 0.5 / 0.1 | 0.5 / 0.5 | 3 | 9 | 0.3s |
| 1 / 0.5 | 1 / 1 | 2 | 14 | 0.2s |
| 1 / 1 | 2 / 2 | 4 | 12 | 0.2s |
| 2 / 2 | 2 / 1 | 10 | 2 | 0.3s |
| 2 / 2 | 4 / 4 | 11 | 7 | 0.3s |
| 2 / 2 | 4 / 2 | 10 | 8 | 0.3s |

The difference between 2 and 4 is too small to be sure about.

At 0.1s and 0.2s per move, a few games ended with "No move was supplied" while
several games ran at once. It happened to `team16_A1` too, so use 0.3s or more.
One of the 1 / 1 against 2 / 2 games ended this way.

## Ideas for later

- The agent still plays about 3 rejected moves per 3x3 game. Checking whether an
  uncertain value leaves another square or region without options would avoid some.
- The search assumes every move is accepted by the oracle.
- Territory counts squares, not the points available in them.
