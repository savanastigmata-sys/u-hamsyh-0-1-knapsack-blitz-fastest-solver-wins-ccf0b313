#!/usr/bin/env python3
"""0/1 Knapsack Blitz — exact optimal solver (Python 3.13, stdlib only).

Reads one batch from the single file in /input (<id>.in) and writes one
answer line per case to /output/<id>.out. Standard input is closed and
standard output is not read, so all I/O goes through those files.

Per case the solver picks the cheapest exact method among:
  * all-fit       — total usable weight <= W: answer is the value sum
  * SWAR packed DP over capacities — lanes of dp[] packed into one big
    int; one item costs ~12 bigint ops instead of W Python-level steps
  * SWAR packed DP over values — same trick for min-weight-per-value
  * list-comprehension DP over capacities / values (fallback for shapes
    where packing loses: tiny W with tiny n)
  * meet-in-the-middle — when n <= 34, with dominance-pruned halves
  * Pareto frontier — exact fallback (per the rules every case meets one
    of the four bounds, so this should never be needed)
Zero-weight items are always taken; overweight and zero-value items are
dropped before solving.

SWAR packing, per case: lane w holds a DP value in KB value bits plus one
guard bit (lane width L = KB+1). Adding an item shifts the packed int by
wt lanes and adds the item's value to every lane at once; the per-lane
max (or min) is a SWAR compare: d = (x|H) - y has its guard bit set
exactly where x >= y, and sel = (d&H) - ((d&H)>>KB) expands those guard
bits into full-lane masks. No lane ever overflows: a candidate
dp[w-wt] + val is a subset of all usable items, hence < 2**KB, and the
same holds for mn[v-val] + wt with KB sized from total weight + max
weight. Lanes below the shift hold 0 (max: identity) or INF (min:
unreachable, OR-ed in explicitly).
"""

import os
from bisect import bisect_right

INF = float("inf")


# ---------------------------------------------------------------- packed DP
def _pack_setup(nlanes, KB):
    """(R, H, LANEMASK) for nlanes lanes of KB value bits + 1 guard bit."""
    L = KB + 1
    R = ((1 << (nlanes * L)) - 1) // ((1 << L) - 1)
    H = R << KB
    LANEMASK = R * ((1 << KB) - 1)
    return R, H, LANEMASK


def packed_dp_cap(items, W, total_value):
    """Max value with capacity W, SWAR packed. items: (weight>=1, value>=1)."""
    KB = total_value.bit_length()
    L = KB + 1
    R, H, LANEMASK = _pack_setup(W + 1, KB)
    dp = 0
    for wt, val in items:
        # (dp[w] + val) <= total_value for every lane: dp[w] uses processed
        # items only, total_value sums ALL usable items, so no lane
        # overflows; the shift moves lane w to w+wt, zeroing lanes < wt.
        cand = (dp + val * R) << (wt * L)
        d = (dp | H) - cand
        m = d & H
        sel = m - (m >> KB)
        dp = (dp & sel) | (cand & (LANEMASK ^ sel))
    return (dp >> (W * L)) & ((1 << KB) - 1)


def packed_dp_val(items, W, total_value, total_weight):
    """Min weight per value, SWAR packed; answer = max value whose min
    weight fits in W. items: (weight>=1, value>=1)."""
    maxwt = 0
    for w, _ in items:
        if w > maxwt:
            maxwt = w
    KB = (total_weight + maxwt).bit_length()
    L = KB + 1
    R, H, LANEMASK = _pack_setup(total_value + 1, KB)
    INF = total_weight
    INFPACK = INF * R  # INF in every lane
    mn = INFPACK ^ INF  # INF in lanes 1.., 0 in lane 0
    for wt, val in items:
        s = val * L
        # (mn[v] + wt) <= total_weight + maxwt < 2**KB for every lane, so
        # no lane overflows; the shift moves lane v to v+val, zeroing
        # lanes < val, whose candidate is INF (OR-ed in: 0 would win
        # every min and corrupt the table).
        cand = (mn + wt * R) << s
        cand |= INFPACK & ((1 << s) - 1)
        d = (mn | H) - cand
        m = d & H
        sel = m - (m >> KB)
        # min: take cand where mn >= cand
        mn = (cand & sel) | (mn & (LANEMASK ^ sel))
    # Largest value v with mn[v] <= W: build the fit mask and read its
    # topmost set lane.
    T = W * R
    d = (T | H) - mn
    m = d & H
    sel = m - (m >> KB)
    if not sel:
        return 0
    return (sel.bit_length() - 1) // L


# ------------------------------------------------------- list-comprehension DP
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


# ------------------------------------------------------------------- MITM
def _subsets(part, W):
    """All Pareto-optimal (weight, value) subset pairs of part.

    Builds the frontier item by item: after each item, merge the old
    frontier with its shifted copy (both sorted by weight) and drop
    dominated pairs (a pair is dropped when a lighter-or-equal pair has
    at least its value — any completion of the dropped pair applies to
    the dominating pair with no more weight and no less value). The
    frontier stays tiny on real data (tens of points), which makes this
    ~100x faster than enumerating all 2**(n/2) subsets.
    """
    subs = [(0, 0)]
    for wt, val in part:
        new = [(w + wt, v + val) for w, v in subs if w + wt <= W]
        merged = []
        i = j = 0
        ls, ln = len(subs), len(new)
        while i < ls and j < ln:
            if subs[i][0] <= new[j][0]:
                merged.append(subs[i])
                i += 1
            else:
                merged.append(new[j])
                j += 1
        if i < ls:
            merged.extend(subs[i:])
        if j < ln:
            merged.extend(new[j:])
        pruned = []
        best = -1
        for w, v in merged:
            if v > best:
                best = v
                pruned.append((w, v))
        subs = pruned
    return subs


def meet_in_middle(items, W):
    n = len(items)
    half = n // 2
    left = _subsets(items[:half], W)
    right = _subsets(items[half:], W)
    rw = [w for w, _ in right]
    rv = [v for _, v in right]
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


# ------------------------------------------------------------- per-case solve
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

    # Estimated costs in microseconds (measured on 1 CPU, Python 3.12):
    #   list-comp DP  ~ n * dim * 0.055 + n * 0.5 (dim = W or total value)
    #   packed DP     ~ setup(bits * 0.0007) + n * (0.3 + bits * 0.0004)
    #   MITM (pruned frontiers) ~ 2**(n/2) * 0.5 + n * 10: deliberately
    #   conservative — on adversarial data (perfectly correlated weights
    #   and values) the pruned frontier can grow toward 2**(n/2), so the
    #   packed DP is preferred whenever it is remotely competitive; MITM
    #   is then chosen only where packing cannot run or is clearly dearer.
    kb_cap = total_v.bit_length()
    bits_cap = (W + 1) * (kb_cap + 1)
    c_packed_cap = bits_cap * 0.0007 + n * (0.3 + bits_cap * 0.0004)
    c_list_cap = n * (0.5 + (W + 1) * 0.055)
    kb_val = (total_w + max(w for w, _ in usable)).bit_length()
    bits_val = (total_v + 1) * (kb_val + 1)
    c_packed_val = bits_val * 0.0007 + n * (0.3 + bits_val * 0.0004)
    c_list_val = n * (0.5 + (total_v + 1) * 0.055)
    c_mitm = (1 << (n // 2)) * 0.5 + n * 10 if n <= 34 else INF

    best = min(c_packed_cap, c_list_cap, c_packed_val, c_list_val, c_mitm)
    if best == c_packed_cap and W <= 2_000_000:
        return base + packed_dp_cap(usable, W, total_v)
    if best == c_list_cap and W <= 2_000_000:
        return base + dp_capacities(usable, W)
    if best == c_packed_val and total_v <= 2_000_000:
        return base + packed_dp_val(usable, W, total_v, total_w)
    if best == c_list_val and total_v <= 2_000_000:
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
