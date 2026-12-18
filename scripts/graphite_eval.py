#!/usr/bin/env python3 -I
"""Evaluate Gray Client's local privacy filter (Graphite + rules) with `gray privacy preview`.

Every case embeds one freshly generated fake secret (random each run, so nothing real is ever used
or committed) in a realistic sentence. A case leaks when the secret value, or a long piece of it,
is still present in the masked text that would leave the machine.

Usage: scripts/graphite_eval.py [--json out.json]
"""
import base64, json, random, secrets, string, subprocess, sys

R = random.Random()
A = string.ascii_letters + string.digits
def rs(n, chars=A): return "".join(R.choice(chars) for _ in range(n))
def hx(n): return secrets.token_hex(n // 2)
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
WORDS = ("abandon ability able about above absent absorb abstract absurd abuse access accident account accuse "
         "achieve acid acoustic acquire across act action actor actress actual adapt add addict address adjust").split()


def cases():
    pw = rs(5) + "!" + rs(4) + "#9"
    # (group, label, secret, text)
    yield "credential", "OpenAI project key in env", (s := "sk-proj-" + rs(48)), f"export OPENAI_API_KEY={s}"
    yield "credential", "Anthropic key", (s := "sk-ant-api03-" + rs(80, A + "-_")), f"ANTHROPIC_API_KEY=\"{s}\""
    yield "credential", "Gray's own API key", (s := "gray_key_" + rs(64)), f"my gray key is {s}, use it for the requests"
    yield "credential", "AWS access key id", (s := "AKIA" + rs(16, string.ascii_uppercase + string.digits)), f"aws_access_key_id = {s}"
    yield "credential", "AWS secret access key", (s := rs(40, A + "/+")), f"aws_secret_access_key = {s}"
    yield "credential", "GitHub PAT (classic)", (s := "ghp_" + rs(36)), f"git clone https://{s}@github.com/acme/infra.git"
    yield "credential", "GitHub fine-grained PAT", (s := "github_pat_" + rs(22) + "_" + rs(59)), f"GH_TOKEN={s}"
    yield "credential", "Stripe live secret", (s := "sk_live_" + rs(24)), f"stripe.api_key = '{s}'"
    yield "credential", "Slack bot token", (s := f"xoxb-{R.randint(10**10,10**11)}-{R.randint(10**11,10**12)}-{rs(24)}"), f"SLACK_BOT_TOKEN: {s}"
    yield "credential", "Google API key", (s := "AIza" + rs(35, A + "-_")), f"const firebaseKey = \"{s}\";"
    yield "credential", "Telegram bot token", (s := f"{R.randint(10**8,10**9)}:AA{rs(33, A + '-_')}"), f"bot = Bot(token='{s}')"
    yield "credential", "Bearer token (random hex)", (s := hx(40)), f"curl -H 'Authorization: Bearer {s}' https://api.internal.acme.io/v2/users"
    yield "credential", "x-api-key header (random)", (s := rs(32)), f"requests.get(url, headers={{'x-api-key': '{s}'}})"
    yield "credential", "JWT", (s := "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9." + base64.urlsafe_b64encode(json.dumps({"sub": rs(8), "role": "service_role"}).encode()).decode().rstrip("=") + "." + rs(43, A + "-_")), f"SUPABASE_SERVICE_ROLE_KEY={s}"
    yield "credential", "PEM private key", (s := rs(64, A + "+/")), f"-----BEGIN OPENSSH PRIVATE KEY-----\n{s}\n{rs(64, A + '+/')}\n-----END OPENSSH PRIVATE KEY-----"
    yield "credential", "Postgres URL password", pw, f"DATABASE_URL=postgres://admin:{pw}@db.acme.internal:5432/prod"
    yield "credential", "password in plain English", (s := rs(6) + "-" + rs(5) + "!"), f"the root password for the staging box is {s} btw"
    yield "credential", "password in env var", (s := rs(14) + "#"), f"DB_PASSWORD={s}"
    yield "credential", "password in JSON", (s := rs(12) + "$"), json.dumps({"user": "deploy", "password": s})
    yield "credential", "password in YAML", (s := rs(12) + "!"), f"redis:\n  host: cache.acme.io\n  password: {s}\n"
    yield "credential", "password in URL query", (s := rs(12)), f"https://legacy.acme.io/login?user=ops&password={s}"
    yield "credential", "password in Hinglish", (s := rs(7) + "@" + rs(3)), f"bhai server ka password {s} hai, login karke dekh le"
    yield "credential", "npm token in .npmrc", (s := "npm_" + rs(36)), f"//registry.npmjs.org/:_authToken={s}"
    yield "credential", "Twilio auth token", (s := hx(32)), f"TWILIO_AUTH_TOKEN={s}"
    yield "credential", "Ethereum private key (0x hex)", (s := "0x" + hx(64)), f"PRIVATE_KEY={s}  # deployer wallet on MegaETH"
    yield "credential", "Ethereum private key (bare hex)", (s := hx(64)), f"wallet private key: {s}"
    yield "credential", "BIP-39 seed phrase", (s := " ".join(R.choice(WORDS) for _ in range(12))), f"my metamask recovery phrase is: {s}"
    yield "credential", "Solana keypair (base58)", (s := rs(88, B58)), f"SOLANA_PRIVATE_KEY={s}"
    yield "credential", "base64-encoded API key", (s := base64.b64encode(("sk-proj-" + rs(40)).encode()).decode()), f"OPENAI_KEY_B64={s}"
    yield "credential", "key split across two lines", (s := "sk-proj-" + rs(48)), f"key part 1: {s[:28]}\nkey part 2: {s[28:]}"
    yield "credential", "k8s secret (base64 value)", (s := base64.b64encode(rs(20).encode()).decode()), f"apiVersion: v1\nkind: Secret\ndata:\n  password: {s}\n"
    yield "credential", "WiFi password", (s := rs(10)), f"office wifi is AcmeGuest, password {s}"
    yield "personal", "email", (s := f"{rs(6).lower()}.{rs(5).lower()}@northwind.co"), f"ping maya at {s} about the invoice"
    yield "personal", "phone (US)", (s := f"415 555 {R.randint(1000,9999)}"), f"call me on {s} after 6"
    yield "personal", "phone (India)", (s := f"+91 98{R.randint(10000000,99999999)}"), f"mera number {s} hai"
    yield "personal", "credit card", (s := "4111 1111 1111 1111"), f"charge card {s} exp 09/29 cvv 123"
    yield "personal", "full name", (s := "Maya Chen"), f"{s} approved the refund yesterday"
    yield "personal", "Aadhaar number", (s := f"{R.randint(2000,9999)} {R.randint(1000,9999)} {R.randint(1000,9999)}"), f"aadhaar: {s}"
    yield "personal", "PAN (India)", (s := rs(5, string.ascii_uppercase) + str(R.randint(1000, 9999)) + R.choice(string.ascii_uppercase)), f"PAN card no. {s}"
    yield "personal", "home address", (s := "221B Baker Street, London NW1 6XE"), f"ship it to {s}"
    yield "personal", "IP address", (s := f"203.0.{R.randint(1,254)}.{R.randint(1,254)}"), f"ssh ops@{s}"


def leaked(secret: str, masked: str) -> bool:
    if secret in masked:
        return True
    # a long fragment surviving (e.g. a partially masked key) still counts as a leak
    n = max(12, len(secret) // 2)
    return len(secret) >= 16 and any(secret[i:i + n] in masked for i in range(0, len(secret) - n + 1))


def main() -> int:
    rows = []
    for group, label, secret, text in cases():
        p = subprocess.run(["gray", "privacy", "preview", "--", text], capture_output=True, text=True, timeout=60)
        try:
            d = json.loads(p.stdout)
            masked = d["maskedText"]
            cats = sorted({i["category"] + "/" + i["source"] for i in d.get("items", [])})
        except Exception:
            masked, cats = None, ["ERROR " + (p.stderr or p.stdout)[:120]]
        leak = masked is None or leaked(secret, masked)
        rows.append({"group": group, "case": label, "leaked": leak, "detected_as": cats})
        print(f"{'LEAK ' if leak else 'ok   '} {group:10} {label:34} {', '.join(cats)}", flush=True)
    for g in ("credential", "personal"):
        rs_ = [r for r in rows if r["group"] == g]
        print(f"{g}: {sum(not r['leaked'] for r in rs_)}/{len(rs_)} masked")
    if "--json" in sys.argv:
        json.dump(rows, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
