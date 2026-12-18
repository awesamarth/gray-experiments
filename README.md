# gray-experiments

Independent experiments with [Gray](https://gray.ai), the "free market for AI inference" that MEGA launched on 2026-12-16.

Gray gives you one API (OpenAI-, Anthropic- and Gemini-compatible at `https://api.gray.ai/v1`) in front of many anonymous providers who compete on price for the same models. Its trust pitch, "Purified Intelligence", includes a local privacy filter (Graphite, in Gray Client), a TEE gateway, hidden buyer identity, and model-authenticity checks.

We tested some of those claims with small paid requests. Everything here is reproducible with a Gray API key and a few cents of credit. Some further findings have been shared with the Gray team directly and are not in this repo.

## 1. Graphite (local privacy filter): excellent on credentials, two caveats

We tested Gray Client 0.1.0 (Graphite 0.5.1 plus built-in rules) with freshly generated fake secrets ([`scripts/graphite_eval.py`](scripts/graphite_eval.py)) and non-secrets that must stay intact ([`scripts/graphite_fp.py`](scripts/graphite_fp.py)). We then pointed Gray Client at a local capture server to see the exact bytes that leave the machine.

- **Credentials: 32/32 masked.** This covers vendor keys (OpenAI, Anthropic, AWS, GitHub, Stripe, Slack, Google, npm), JWTs, PEM keys and database URLs. It also catches passwords written in English, Hinglish, JSON and YAML, hex and base58 wallet keys, seed phrases, base64-wrapped keys, and keys split across two lines. Secrets inside tool results are masked too.
- **False positives: 0/18.** Git SHAs, sha256 and docker digests, UUIDs, public EVM addresses and tx hashes, ETags and request ids all pass through untouched, so coding agents keep working.
- **Caveat: system prompts are never masked.** A `sk-proj-…` key or a password in the system prompt goes out in plain text: in `system` (Anthropic Messages), in a `system` message (OpenAI Chat) and in `instructions` (Responses). In the same request, the same password was masked inside a tool result. Gray documents this ("matches inside system or developer instructions only log a warning"), but agents such as pi put AGENTS.md and project context in the system prompt.
- **Personal data is off by default.** Emails, phone numbers, names, card numbers and IPs are sent unless you enable those groups in Gray Client (0/9 masked by default).

Results: [`results/graphite_masking.json`](results/graphite_masking.json), [`results/graphite_false_positives.txt`](results/graphite_false_positives.txt).

## 2. Send a session header, or prompt caching may not work

On the cheapest Claude route, identical requests sent without a client session header did not reuse the prompt cache. Each one was billed as a fresh cache write (1.25× the input price). With an `x-session-id` header that stays the same for the whole conversation, the cache worked as expected:

| identical requests (Claude Haiku 5.5) | cache writes | cache reads |
|---|---:|---:|
| ~1.9k tokens, 5 requests, no session header | 4 | 1 |
| ~1.9k tokens, 4 requests, `x-session-id: <uuid>` | 1 | 3 |
| ~6.4k tokens, 4 requests, no session header | 4 | 0 |
| ~6.4k tokens, 5 requests, `x-session-id: <uuid>` | 1 | 4 |

On the ~6.4k-token message, a cache write cost ~$0.00024 and a cache read ~$0.00002, so each repeat was about 12× cheaper with the header.

For an agent turn with 100k tokens of context, that is roughly the difference between ~$0.009 (cache read) and ~$0.148 (cache write) on this route.

**If you call Gray directly from an SDK or your own agent, send `x-session-id` and keep it constant per conversation.** Gray also accepts `x-claude-code-session-id`, `x-opencode-session-id` and `agent-session-id`. These are listed in Gray's OpenAPI spec, but not yet in the user docs. Claude Code launched via `gray cc` already sends one.

```sh
curl https://api.gray.ai/v1/messages \
  -H "x-api-key: $GRAY_API_KEY" -H "anthropic-version: 2023-06-01" \
  -H "x-session-id: $(uuidgen)" -H "content-type: application/json" \
  -d '{"model":"anthropic/claude-haiku-5.5","max_tokens":20,"messages":[{"role":"user","content":"..."}]}'
```

## 3. Open-weight models checked against the official APIs

Are the open models on Gray really the models they claim to be? We compared every open-model route on Gray with the model maker's own API (via OpenRouter, official provider pinned, no fallbacks). Models: GLM-5.3, GLM-5.3-flash, Kimi K3, Kimi K3.1 Pro, MiniMax M4, Step-5, HY4 and MiMo v2.6 Pro.

- **Tokenizers match exactly on all 8 models and 11 routes** ([`scripts/tokcompare.py`](scripts/tokcompare.py), [`results/tokenizer_vs_official.json`](results/tokenizer_vs_official.json)). Identical text gives identical prompt-token counts on Gray and on the official API, so no route serves a model from a different family.
- **Behavioural fingerprint:** we asked each route ~40 times for "a random integer between 1 and 100" and compared the answers with the official model's distribution ([`scripts/randdist.py`](scripts/randdist.py), [`scripts/analyze_dist.py`](scripts/analyze_dist.py)). Models have strong favourites (Step-5 says 47 about 80% of the time, MiniMax M4 says 73 half the time). Most routes were statistically indistinguishable from the official model. One route showed a significant difference, and we have reported it to Gray.

## 4. `gray-lane-verify` fails at random while two certificates are live

Gray's open-source receipt verifier pins the TLS key of `api.gray.ai`. Cloudflare currently serves two certificates for that host at the same time, so the verifier fails with `TLS peer SPKI mismatch` whenever the connection lands on the other one. That happened in about 1 of 6 runs on 2026-12-18, and in about 1 of 3 on 2026-12-17 with a different pair of certificates. Retrying works and costs nothing, since the verifier only fetches the receipt. Accepting every certificate in the current rotation would fix it.

```sh
# see which certificates are being served
for i in $(seq 8); do echo | openssl s_client -connect api.gray.ai:443 -servername api.gray.ai 2>/dev/null \
  | openssl x509 -noout -startdate; done | sort | uniq -c
```

## Disclaimer

Independent research, not affiliated with Gray or MEGA. All requests were made with our own paid account at normal rates. API keys are read from local files (`~/.config/gray/api-key`, `~/.config/openrouter/api-key`) and never committed.
