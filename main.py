"""Exact 0/1 knapsack solver for the make.fun "0/1 Knapsack Blitz" bounty.

Reads one batch of cases from /input/<id>.in (or argv[1] when given, for local
testing) and writes one maximum-value line per case to /output/<id>.out
(or argv[2]).

Method per case (n = usable items, i.e. weight <= W and value > 0):
  - nothing usable -> 0
  - every usable item fits -> sum of values
  - n <= 30 and both DPs would be big -> meet in the middle
  - n * (W + 1) <= n * (total_value + 1) -> DP over capacities
  - otherwise -> DP over values
  - fallback (unreachable under the stated bounds) -> Pareto frontier

Both DPs run as C-speed map() passes over slices, which is what makes the
tight per-test time caps reachable in pure Python.
"""

import os
import sys
from bisect import bisect_right
from itertools import repeat
from operator import add

MITM_THRESHOLD = 300000
# Never build a DP array larger than this: under the stated bounds a DP
# array is at most ~2,000,001 cells, so anything larger means no bound
# applies and the Pareto frontier is the safe exact fallback.
MAX_DP_CELLS = 3000000


def dp_capacity(items, W):
    """Max value with capacity W. items: list of (weight, value)."""
    dp = [0] * (W + 1)
    for w, v in items:
        # dp[c] = max(dp[c], dp[c - w] + v), using the previous row:
        # both slices are materialised before the assignment runs.
        dp[w:] = map(max, dp[w:], map(add, dp[: W + 1 - w], repeat(v)))
    return dp[W]


def dp_value(items, total_value, W):
    """Min weight to reach each value; answer is the largest value whose
    min weight fits in W. items: list of (weight, value)."""
    inf = 10 ** 30
    dp = [inf] * (total_value + 1)
    dp[0] = 0
    for w, v in items:
        dp[v:] = map(min, dp[v:], map(add, dp[: total_value + 1 - v], repeat(w)))
    ans = total_value
    while dp[ans] > W:
        ans -= 1
    return ans


def meet_in_middle(items, W):
    """Exact meet in the middle for n <= 30."""
    n = len(items)
    half = n // 2
    left = items[:half]
    right = items[half:]

    sums = [(0, 0)]
    for w, v in left:
        sums += [(a + w, b + v) for a, b in sums if a + w <= W]
    sums.sort()
    weights = []
    values = []
    best = -1
    for a, b in sums:
        if b > best:
            best = b
            weights.append(a)
            values.append(b)

    ans = 0
    sums = [(0, 0)]
    for w, v in right:
        sums += [(a + w, b + v) for a, b in sums if a + w <= W]
    for a, b in sums:
        i = bisect_right(weights, W - a) - 1
        if i >= 0:
            tot = b + values[i]
            if tot > ans:
                ans = tot
    return ans


def pareto_frontier(items, W):
    """Exact fallback: keep the nondominated (weight, value) pairs."""
    frontier = [(0, 0)]
    for w, v in items:
        new = [(a + w, b + v) for a, b in frontier if a + w <= W]
        merged = sorted(frontier + new)
        frontier = []
        best = -1
        for a, b in merged:
            if b > best:
                best = b
                frontier.append((a, b))
    return frontier[-1][1] if frontier else 0


def prune_by_weight(items, W):
    """For equal weights only the best values can be used: at most W // w
    items of weight w ever fit. Exact, and it collapses dense cases."""
    by_weight = {}
    for w, v in items:
        if w in by_weight:
            by_weight[w].append(v)
        else:
            by_weight[w] = [v]
    out = []
    for w, vs in by_weight.items():
        vs.sort(reverse=True)
        out.extend((w, v) for v in vs[: W // w])
    return out


def solve_case(items, W):
    """items: list of (weight, value) as read. Returns the max value."""
    usable = [(w, v) for w, v in items if w <= W and v > 0]
    n = len(usable)
    if n == 0:
        return 0
    total_w = 0
    total_v = 0
    for w, v in usable:
        total_w += w
        total_v += v
    if total_w <= W:
        return total_v
    cost_cap = n * (W + 1)
    cost_val = n * (total_v + 1)
    if n <= 30 and min(cost_cap, cost_val) > MITM_THRESHOLD:
        return meet_in_middle(usable, W)
    if cost_cap <= cost_val:
        if W + 1 <= MAX_DP_CELLS:
            if n > 50:
                usable = prune_by_weight(usable, W)
            return dp_capacity(usable, W)
        if total_v + 1 <= MAX_DP_CELLS:
            return dp_value(usable, total_v, W)
        return pareto_frontier(usable, W)
    if total_v + 1 <= MAX_DP_CELLS:
        return dp_value(usable, total_v, W)
    if W + 1 <= MAX_DP_CELLS:
        if n > 50:
            usable = prune_by_weight(usable, W)
        return dp_capacity(usable, W)
    return pareto_frontier(usable, W)


def main():
    if len(sys.argv) >= 3:
        in_path, out_path = sys.argv[1], sys.argv[2]
    else:
        in_dir = "/input"
        out_dir = "/output"
        names = [name for name in os.listdir(in_dir) if name.endswith(".in")]
        names.sort()
        in_path = os.path.join(in_dir, names[0])
        stem = names[0][:-3]
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, stem + ".out")

    with open(in_path, "rb") as f:
        nums = list(map(int, f.read().split()))

    pos = 0
    t = nums[0]
    pos = 1
    answers = []
    for _ in range(t):
        n_items = nums[pos]
        W = nums[pos + 1]
        pos += 2
        end = pos + 2 * n_items
        pairs = list(zip(nums[pos:end:2], nums[pos + 1:end:2]))
        pos = end
        answers.append(str(solve_case(pairs, W)))

    with open(out_path, "wb") as f:
        f.write("\n".join(answers).encode())
        f.write(b"\n")


if __name__ == "__main__":
    main()
