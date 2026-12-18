#!/usr/bin/env python3 -I
"""Tokenizer check against the official provider: send identical texts to Gray (each route) and to the
model's official provider via OpenRouter; compare reported prompt_tokens. Also cross-checks step-5 vs hy4."""
import sys, json, pathlib, concurrent.futures as cf
sys.path.insert(0, str(pathlib.Path(__file__).parent)); from fp_lib import MODELS, chat, ROOT
TEXTS = {
    "mixed": "Hello world! 你好，世界。 def f(x): return x**2  # 🚀🔥 naïve café 1234567890 ===> العربية ŻÓŁW",
    "code": "for (let i = 0; i < arr.length; i++) { console.log(`item ${i}: ${arr[i]}`); }",
    "zh": "人工智能推理市场让独立供应商在价格、速度和可靠性上竞争同一个模型。",
    "rare": "Pneumonoultramicroscopicsilicovolcanoconiosis, Llanfairpwllgwyngyll, Ꮳꮃꭹ, 𓀀𓁐, ﷽",
}
jobs = []
for m, (tag, routes) in MODELS.items():
    jobs.append((m, "official", None))
    for lab, rt in routes.items():
        jobs.append((m, "gray:" + lab, rt))
def run(j):
    m, side, rt = j
    row = {"model": m, "side": side}
    for name, t in TEXTS.items():
        r = chat("or" if side == "official" else "gray", m, [{"role": "user", "content": t}], route=rt, max_tokens=24)
        row[name] = (r.get("usage") or {}).get("prompt_tokens") if not r["error"] else "ERR"
    return row
rows = list(cf.ThreadPoolExecutor(8).map(run, jobs))
for r in rows:
    print(f"{r['model']:26} {r['side']:14}", *(f"{r[k]!s:>5}" for k in TEXTS))
json.dump(rows, open(ROOT / "results/tokenizer_vs_official.json", "w"), indent=1)
