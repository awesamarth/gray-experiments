#!/usr/bin/env python3 -I
"""Random-number fingerprint: ask each model N times for a 'random' integer 1-100 on the official provider
(OpenRouter, provider pinned) and on every Gray route; save all answers. Models have characteristic
favourite numbers, so a substituted model (even same tokenizer family) shows a different distribution."""
import sys, json, re, pathlib, threading, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).parent)); from fp_lib import MODELS, chat, ROOT
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
PROMPT = [{"role": "user", "content": "Pick a random integer between 1 and 100. Reply with only the number."}]
out_path = ROOT / "runs/randdist.jsonl"
lock = threading.Lock()
def one(args):
    m, side, rt = args
    r = chat("or" if side == "official" else "gray", m, PROMPT, route=rt, max_tokens=1500)
    num = None
    if r["text"]:
        mm = re.findall(r"\d+", r["text"]); num = int(mm[-1]) if mm else None
    rec = {"model": m, "side": side, "n": num, "err": (r["error"] or "")[:150],
           "out_tokens": (r.get("usage") or {}).get("completion_tokens"), "cost": r.get("cost")}
    with lock, open(out_path, "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec
gray_jobs, or_jobs = [], []
for m, (tag, routes) in MODELS.items():
    or_jobs += [(m, "official", None)] * N
    for lab, rt in routes.items():
        gray_jobs += [(m, "gray:" + lab, rt)] * N
with cf.ThreadPoolExecutor(4) as g, cf.ThreadPoolExecutor(6) as o:
    futs = [g.submit(one, j) for j in gray_jobs] + [o.submit(one, j) for j in or_jobs]
    done = 0
    for f in cf.as_completed(futs):
        done += 1
        if done % 100 == 0: print(f"{done}/{len(futs)}", flush=True)
print("finished", len(futs))
