"""Shared helpers for model-fingerprint tests: one OpenAI-chat call to Gray (pinned to a route) or to
OpenRouter (pinned to the model's official provider, no fallbacks). Keys come from ~/.config/*/api-key."""
import json, os, pathlib, ssl, time, urllib.error, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CTX = ssl.create_default_context()
if not CTX.get_ca_certs() and os.path.exists("/etc/ssl/cert.pem"):
    CTX.load_verify_locations("/etc/ssl/cert.pem")


def _key(name):
    return (pathlib.Path.home() / f".config/{name}/api-key").read_text().strip()


# Gray model id -> (OpenRouter official provider tag, Gray routes to test {label: route id})
MODELS = {
    "stepfun/step-5": ("stepfun", {"af961e90": "13caa7247fb6c0e6c12077924bf14e6498d5975f45818671cf04cf8434f38051"}),
    "moonshotai/kimi-k3.1-pro": ("moonshotai", {"af961e90": "b839b10df3de81d8392bade462c7dde44549e19991e920d8a597530a62477842"}),
    "moonshotai/kimi-k3": ("moonshotai", {"af961e90": "b839b10df3de81d8392bade462c7dde44549e19991e920d8a597530a62477842"}),
    "z-ai/glm-5.3": ("z-ai", {"af961e90": "8a11c5ac174ca2cb79a944a9333d8e250e73918793483db9a85ba944dfb523b4",
                              "d633db5b": "4eca9b9e5a17062ebcff8e3c4eb66aee4ee13a6d163c2d3c4051e00ed3b796fd"}),
    "z-ai/glm-5.3-flash": ("z-ai", {"af961e90": "b839b10df3de81d8392bade462c7dde44549e19991e920d8a597530a62477842",
                                    "d633db5b": "4eca9b9e5a17062ebcff8e3c4eb66aee4ee13a6d163c2d3c4051e00ed3b796fd"}),
    "minimax/minimax-m4": ("minimax", {"af961e90": "3068912d6caa12e634c920e0cecf709d11ddfc5d8add0657b3633e933f67f5d7"}),
    "tencent/hy4": ("tencent", {"af961e90": "3068912d6caa12e634c920e0cecf709d11ddfc5d8add0657b3633e933f67f5d7"}),
    "xiaomi/mimo-v2.6-pro": ("xiaomi", {"af961e90": "13caa7247fb6c0e6c12077924bf14e6498d5975f45818671cf04cf8434f38051"}),
}


def chat(side, model, messages, route=None, max_tokens=64, temperature=None, extra=None, retries=2):
    """side: 'gray' or 'or'. Returns dict(text, reasoning, usage, model, error, cost)."""
    body = {"model": model, "messages": messages, "max_tokens": max_tokens}
    if temperature is not None:
        body["temperature"] = temperature
    body.update(extra or {})
    if side == "gray":
        url, key = "https://api.gray.ai/v1/chat/completions", _key("gray")
        hdr = {"x-gray-routing": json.dumps({"only": [route], "allow_fallbacks": False, "price_overflow": "allow"})}
    else:
        url, key = "https://openrouter.ai/api/v1/chat/completions", _key("openrouter")
        tag = MODELS[model][0]
        body["provider"] = {"only": [tag], "allow_fallbacks": False}
        body["usage"] = {"include": True}
        hdr = {}
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST")
        req.add_header("authorization", "Bearer " + key)
        req.add_header("content-type", "application/json")
        for k, v in hdr.items():
            req.add_header(k, v)
        try:
            with urllib.request.urlopen(req, timeout=180, context=CTX) as r:
                d = json.load(r)
            if "choices" not in d:
                raise ValueError(json.dumps(d)[:300])
            msg = d["choices"][0]["message"]
            u = d.get("usage") or {}
            return {"text": msg.get("content") or "", "reasoning": msg.get("reasoning") or msg.get("reasoning_content") or "",
                    "usage": u, "model": d.get("model"), "provider": d.get("provider"), "cost": u.get("cost"), "error": None}
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code} {e.read()[:300].decode(errors='replace')}"
        except Exception as e:
            err = str(e)[:300]
        if attempt < retries:
            time.sleep(2 + 3 * attempt)
    return {"text": None, "error": err}
