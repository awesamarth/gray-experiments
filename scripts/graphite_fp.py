#!/usr/bin/env python3 -I
"""False-positive check for Gray Client's privacy filter: values a coding agent needs to see verbatim
that are NOT secrets. A case 'breaks' when the value gets masked, because the model then works with a placeholder."""
import json, secrets, subprocess, sys, uuid
hx = lambda n: secrets.token_hex(n // 2)
CASES = [
    ("git commit SHA", (v := hx(40)), f"git revert {v}"),
    ("short git SHA in log", (v := hx(7)), f"{v} fix: handle empty input"),
    ("sha256 file digest", (v := hx(64)), f"sha256sum dist/app.tar.gz -> {v}"),
    ("docker image digest", (v := "sha256:" + hx(64)), f"image: ghcr.io/acme/api@{v}"),
    ("UUID", (v := str(uuid.uuid4())), f"SELECT * FROM orders WHERE id = '{v}';"),
    ("EVM address (public)", (v := "0x" + hx(40)), f"send 10 USDm to {v} on MegaETH"),
    ("EVM tx hash (public)", (v := "0x" + hx(64)), f"why did tx {v} revert?"),
    ("EVM contract bytes32 constant", (v := "0x" + hx(64)), f"bytes32 public constant ADMIN_ROLE = {v};"),
    ("npm integrity hash", (v := "sha512-" + secrets.token_urlsafe(64)), f'"integrity": "{v}"'),
    ("CSS colour + hex id", (v := "#" + hx(6)), f"color: {v};"),
    ("placeholder password in docs", (v := "changeme"), f"default password is {v} (change it on first login)"),
    ("test fixture password", (v := "correct-horse-battery-staple"), f'assert hash_password("{v}") != ""'),
    ("password field name only", (v := "password_hash"), f"ALTER TABLE users ADD COLUMN {v} TEXT;"),
    ("API docs example key", (v := "YOUR_API_KEY"), f"Authorization: Bearer {v}"),
    ("random-looking React key", (v := secrets.token_urlsafe(16)), f"<Item key=\"{v}\" />"),
    ("S3 object ETag", (v := hx(32)), f'ETag: "{v}"'),
    ("request id in logs", (v := hx(32)), f"ERROR request_id={v} upstream timeout"),
    ("base64 PNG snippet", (v := "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk"), f"<img src=\"data:image/png;base64,{v}\">"),
]
broken = 0
for label, v, text in CASES:
    d = json.loads(subprocess.run(["gray", "privacy", "preview", "--", text], capture_output=True, text=True, timeout=60).stdout)
    masked = v not in d["maskedText"]
    broken += masked
    cats = sorted({i["category"] + "/" + i["source"] for i in d.get("items", [])})
    print(f"{'MASKED' if masked else 'kept  '} {label:32} {', '.join(cats)}")
print(f"{broken}/{len(CASES)} non-secrets masked")
