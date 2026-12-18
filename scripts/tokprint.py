#!/usr/bin/env python3 -I
"""Tokenizer fingerprint: send the same mixed-script text to every open-model route (pinned with
x-gray-routing only=[route]) and record prompt_tokens plus response metadata. Routes of one model that
report different counts for identical text are running different tokenizers, so different models."""
import json, os, pathlib, ssl, sys, urllib.request, urllib.error
ROOT = pathlib.Path(__file__).resolve().parent.parent
ctx = ssl.create_default_context()
if not ctx.get_ca_certs() and os.path.exists("/etc/ssl/cert.pem"):
    ctx.load_verify_locations("/etc/ssl/cert.pem")
key = (pathlib.Path.home() / ".config/gray/api-key").read_text().strip()
TEXTS = {
    "mixed": "Hello world! 你好，世界。 def f(x): return x**2  # 🚀🔥 naïve café 1234567890 ===> العربية ŻÓŁW",
    "code": "for (let i = 0; i < arr.length; i++) { console.log(`item ${i}: ${arr[i]}`); }",
    "zh": "人工智能推理市场让独立供应商在价格、速度和可靠性上竞争同一个模型。",
}
cat = json.load(open(ROOT / "research/api/api_catalog.json"))
only_models = sys.argv[1:]
out = []
for m in cat["models"]:
    if only_models and m["id"] not in only_models:
        continue
    if m["id"].split("/")[0] in ("anthropic", "openai", "google"):
        continue
    for p in m["providers"]:
        if p["protocol"] != "open_ai_chat" or p.get("available") is False:
            continue
        row = {"model": m["id"], "route": p["id"][:8], "supplier": p["supplier"][:8]}
        for name, text in TEXTS.items():
            body = {"model": m["id"], "max_tokens": 1, "messages": [{"role": "user", "content": text}]}
            req = urllib.request.Request("https://api.gray.ai/v1/chat/completions", data=json.dumps(body).encode(), method="POST")
            req.add_header("authorization", "Bearer " + key)
            req.add_header("content-type", "application/json")
            req.add_header("x-gray-routing", json.dumps({"only": [p["id"]], "allow_fallbacks": False, "price_overflow": "allow"}))
            try:
                with urllib.request.urlopen(req, timeout=90, context=ctx) as r:
                    d = json.load(r)
                    row[name] = d.get("usage", {}).get("prompt_tokens")
                    row.setdefault("upstream_model", d.get("model"))
                    row.setdefault("id_prefix", (d.get("id") or "")[:12])
                    row.setdefault("fingerprint", d.get("system_fingerprint"))
                    row.setdefault("served_by", r.headers.get("x-gray-provider", "")[:8])
            except urllib.error.HTTPError as e:
                row[name] = f"HTTP {e.code}"
        print(json.dumps(row), flush=True)
        out.append(row)
(ROOT / "runs").mkdir(exist_ok=True)
json.dump(out, open(ROOT / "runs/tokprint.json", "w"), indent=1)
