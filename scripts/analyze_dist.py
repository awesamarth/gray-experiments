#!/usr/bin/env python3 -I
"""Compare random-number distributions: each Gray route vs the official provider of the same model,
and vs the official distributions of every other model (to see which model a route looks most like).
Uses total-variation distance (0 = identical, 1 = disjoint) and a permutation test for the
route-vs-own-official difference.

Usage: analyze_dist.py runs/randdist.jsonl            (OpenRouter official vs Gray)
       analyze_dist.py runs/oc_randdist.jsonl --oc    (OpenCode free vs Gray, DeepSeek)"""
import collections, json, random, sys

path = sys.argv[1]
oc = "--oc" in sys.argv
rows = [json.loads(l) for l in open(path)]
groups = collections.defaultdict(list)
errors = collections.Counter()
for r in rows:
    key = r["model"] if oc else (r["model"], r["side"])
    if r.get("n") is None:
        errors[str(key)] += 1
        continue
    groups[key].append(r["n"])


def tvd(a, b):
    ca, cb = collections.Counter(a), collections.Counter(b)
    return 0.5 * sum(abs(ca[k] / len(a) - cb[k] / len(b)) for k in set(ca) | set(cb))


def perm_p(a, b, iters=4000, seed=0):
    obs, pool, rnd, hits = tvd(a, b), a + b, random.Random(seed), 0
    for _ in range(iters):
        rnd.shuffle(pool)
        if tvd(pool[:len(a)], pool[len(a):]) >= obs:
            hits += 1
    return (hits + 1) / (iters + 1)


def top(a, k=4):
    return " ".join(f"{n}:{c}" for n, c in collections.Counter(a).most_common(k))


if oc:
    base_key = next(k for k in groups if k.startswith("opencode/"))
    base = groups[base_key]
    print(f"{'baseline ' + base_key:58} n={len(base):3}  top: {top(base)}")
    for k, v in sorted(groups.items()):
        if k == base_key:
            continue
        print(f"{k:58} n={len(v):3}  top: {top(v):28} TVD={tvd(v, base):.2f} p={perm_p(v, base):.3f}")
else:
    officials = {m: v for (m, s), v in groups.items() if s == "official"}
    for (m, s), v in sorted(groups.items()):
        if s == "official":
            print(f"{m:26} {'official':14} n={len(v):3}  top: {top(v)}")
    print()
    for (m, s), v in sorted(groups.items()):
        if s == "official" or m not in officials:
            continue
        own = officials[m]
        nearest = sorted((tvd(v, o), om) for om, o in officials.items())[:3]
        print(f"{m:26} {s:14} n={len(v):3}  top: {top(v):26} vs own official TVD={tvd(v, own):.2f} p={perm_p(v, own):.3f}"
              f" | closest: " + ", ".join(f"{om.split('/')[1]}={d:.2f}" for d, om in nearest))
if errors:
    print("\nunparsed/errors:", dict(errors))
