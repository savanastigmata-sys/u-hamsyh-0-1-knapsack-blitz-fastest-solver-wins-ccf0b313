[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/savanastigmata-sys/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/savanastigmata-sys/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

# 0/1 Knapsack Blitz — Fastest Solver Wins

An exact 0/1 knapsack solver in Python 3.13 (standard library only), built
for the [make.fun bounty](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313).

## How it runs

The entry is `main.py` at the repository root. For each test it reads the
batch of cases from the single file in `/input` (`<id>.in`) and writes one
answer line per case to `/output/<id>.out`. It never reads standard input
and never prints answers to standard output.

Input format: first line `T`, then per case a line `N W` followed by `N`
lines `weight value`. Every answer is the exact optimal total value.

## Method selection (per case)

Each case is guaranteed to meet at least one of four bounds, and the solver
picks the cheapest exact method for that case:

- **All-fit** — total usable weight ≤ `W`: the answer is the value sum.
- **DP over capacities** — when `n × W` is small.
- **DP over values** — when `n × total value` is small.
- **Meet-in-the-middle** — when `n ≤ 34`, with dominance-pruned halves.
- **Pareto frontier** — exact fallback (dominance-pruned weight/value
  states), used only if no bound above applies.

Zero-weight items are always taken; overweight and zero-value items are
dropped before solving. All DP loops are list-comprehension based and timed
under the grader profile (1 CPU, 1024 MB).

## Local check

```sh
mkdir -p /tmp/in /tmp/out
cp <case>.in /tmp/in/
MAKEFUN_INPUT_DIR=/tmp/in MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
diff /tmp/out/<case>.out <expected>.out
```

Public examples in the kit all pass; the 20-case practice test runs in
~0.05 s on one CPU locally (cap 1.6 s).
