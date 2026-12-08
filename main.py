#!/usr/bin/env python3
"""0/1 Knapsack Blitz — exact optimal solver (Python 3.13, stdlib only).

Reads one batch from the single file in /input (<id>.in) and writes one
answer line per case to /output/<id>.out. Standard input is closed and
standard output is not read, so all I/O goes through those files.

Per case the solver picks the cheapest exact method among:
  * all-fit       — total usable weight <= W: answer is the value sum
  * DP capacities — when n * W is small
  * DP values     — when n * total-value is small
  * meet-in-the-middle — when n <= 34
  * Pareto frontier — fallback (per the rules every case meets one of the
    four bounds above, so this should never be needed)
Zero-weight items are always taken; overweight and zero-value items are
dropped before solving. Dominated items are removed first.
"""

import os
from bisect import bisect_right

INF = float("inf")


def dp_capacities(items, W):
    """Max value with capacity W. items: (weight>=1, value>=1).

    dp[w] is the best value with total weight at most w. After the items
    processed so far (total weight lim), dp is flat beyond lim, so the
    stored entries past lim are stale-low: the update must read dp[lim]
    for those targets, not the stored entry.
    """
    dp = [0] * (W + 1)
    lim = 0
    for wt, val in items:
        hi = lim + wt
        if hi > W:
            hi = W
        if hi >= wt:
            if lim == W:
                # Steady state: dp is fully materialised, no patching.
                dp[wt:] = [
                    a if a >= b + val else b + val
                    for a, b in zip(dp[wt:], dp[:W + 1 - wt])
                ]
                continue
            if wt > lim:
                # Weights (lim, wt) cannot use this item; their true value
                # is dp[lim] (flat). Materialise it, else those entries
                # stay stale-low and poison later updates.
                dp[lim + 1:wt] = [dp[lim]] * (wt - lim - 1)
            if wt <= lim:
                base = dp[wt:lim + 1] + [dp[lim]] * (hi - lim)
            else:
                base = [dp[lim]] * (hi + 1 - wt)
            dp[wt:hi + 1] = [
                a if a >= b + val else b + val
                for a, b in zip(base, dp[:hi + 1 - wt])
            ]
        lim = hi
    # dp is flat beyond lim (no subset is heavier), so dp[lim] is the max.
    return dp[lim]


def dp_values(items, W, total_value):
    """Min weight to reach each value; answer is the largest value whose
    min weight fits in W. items: (weight>=1, value>=1)."""
    BIG = 1 << 62
    mn = [BIG] * (total_value + 1)
    mn[0] = 0
    lim = 0
    for wt, val in items:
        hi = lim + val
        if hi > total_value:
            hi = total_value
        if hi >= val:
            mn[val:hi + 1] = [
                a if a <= b + wt else b + wt
                for a, b in zip(mn[val:hi + 1], mn[:hi + 1 - val])
            ]
        lim = hi
    for v in range(total_value, -1, -1):
        if mn[v] <= W:
            return v
    return 0


def _subsets(part, W):
    subs = [(0, 0)]
    for wt, val in part:
        subs += [(w + wt, v + val) for w, v in subs if w + wt <= W]
    return subs


def meet_in_middle(items, W):
    n = len(items)
    half = n // 2
    left = _subsets(items[:half], W)
    right = _subsets(items[half:], W)
    right.sort()
    rw = []
    rv = []
    best = -1
    for w, v in right:
        if v > best:
            best = v
            rw.append(w)
            rv.append(v)
    ans = 0
    for w, v in left:
        i = bisect_right(rw, W - w) - 1
        if i >= 0:
            tot = v + rv[i]
            if tot > ans:
                ans = tot
    return ans


def pareto_frontier(items, W):
    """Dominance-pruned (weight, value) frontier; exact fallback."""
    fr = [(0, 0)]
    for wt, val in items:
        add = [(w + wt, v + val) for w, v in fr if w + wt <= W]
        if not add:
            continue
        merged = []
        i = j = 0
        lf, la = len(fr), len(add)
        while i < lf and j < la:
            if fr[i][0] <= add[j][0]:
                merged.append(fr[i])
                i += 1
            else:
                merged.append(add[j])
                j += 1
        if i < lf:
            merged.extend(fr[i:])
        if j < la:
            merged.extend(add[j:])
        pruned = []
        best = -1
        for w, v in merged:
            if v > best:
                best = v
                pruned.append((w, v))
        fr = pruned
    return fr[-1][1] if fr else 0


def solve_case(pairs, W):
    """pairs: list of (weight, value) as read. Returns max total value."""
    base = 0
    usable = []
    total_w = 0
    total_v = 0
    for w, v in pairs:
        if w > W:
            continue
        if w == 0:
            if v:
                base += v
            continue
        if v == 0:
            continue
        usable.append((w, v))
        total_w += w
        total_v += v
    if not usable:
        return base
    if total_w <= W:
        return base + total_v

    # NOTE: item-level dominance filtering is INVALID for 0/1 knapsack
    # (ex1 proves it: (4,40) "dominates" (6,30), yet the optimum 70 uses
    # both). Only state-level pruning (Pareto frontier) is safe, and the
    # DP methods below do that implicitly. So no item is dropped here
    # except the provably safe cases handled above.
    n = len(usable)

    # Pick the cheapest exact method.
    c_cap = n * (W + 1) if W <= 2_000_000 else INF
    c_val = n * (total_v + 1) if total_v <= 2_000_000 else INF
    c_mitm = (1 << (n // 2 + 1)) * 6 if n <= 34 else INF
    if c_cap <= c_val and c_cap <= c_mitm:
        return base + dp_capacities(usable, W)
    if c_val <= c_mitm:
        return base + dp_values(usable, W, total_v)
    if c_mitm != INF:
        return base + meet_in_middle(usable, W)
    return base + pareto_frontier(usable, W)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = sorted(
        name for name in os.listdir(in_dir) if name.endswith(".in")
    )
    in_path = os.path.join(in_dir, names[0])
    case_id = names[0][:-3]
    with open(in_path, "rb") as fh:
        nums = list(map(int, fh.read().split()))
    pos = 0
    t = nums[0]
    pos = 1
    out_lines = []
    append = out_lines.append
    for _ in range(t):
        n = nums[pos]
        w = nums[pos + 1]
        pos += 2
        pairs = []
        for _ in range(n):
            pairs.append((nums[pos], nums[pos + 1]))
            pos += 2
        append(str(solve_case(pairs, w)))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, case_id + ".out"), "wb") as fh:
        fh.write(("\n".join(out_lines) + "\n").encode())


if __name__ == "__main__":
    main()
