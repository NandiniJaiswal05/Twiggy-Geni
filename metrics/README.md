# Evaluation evidence

## 4.1.1 · hosted demo, 25 December 2026 IST

[Cloud Run HTTP results](cloud-4.1.1.json) · [Local regression results](local-4.1.1.json)

Mumbai HTTPS, 40 supplied scenarios: **35 passed, 0 detected violations**. Mean 137 ms, p50 127.74 ms, p95 182.55 ms and p99 205.38 ms. Mean calls 3.73. The five misses and response distribution match the baseline below. This includes client-to-cloud network time. The separate local run passed 77 tests and all 105 journeys (238 turns). Model API cost excludes Cloud Run, Firestore, builds, logs and network usage.

[Machine-readable baseline](local-4.1.0.json) · [Test map](../documentation/tests.md) · [Official inputs](../data/twiggy_genie_v1/intents.json)

## 4.1.0 · local run, 24 December 2026 UTC

Windows, Python 3.11.9, warm local service, temporary SQLite database. All 73 unit and integration tests passed with no skips. The SDK exercised all eight tools. Browser checkout, group sharing, network recovery and a process restart also passed.

| Workload | Result | Mean calls per turn | Mean | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| Supplied cases | 35/40 (87.5%) | 3.73 | 19.78 ms | 19.71 ms | 25.23 ms | 31.17 ms |
| Authored journeys | 105/105, 238 turns | 2.14 | 17.97 ms | 16.98 ms | 25.22 ms | 31.66 ms |

The first-turn checks detected **0 constraint violations**. Responses: 17 order previews, 9 alternative offers, 6 clarifications and 8 safe refusals. The classification describes the reply; it does not award a pass. The 40 cases include repeated messages with different profiles. The authored journeys are regression coverage, not hidden tasks.

| Miss | Why the exact request failed | Observed reply |
|---|---|---|
| 5 | No matching paneer biryani in Pune. ₹400 cannot fund a bill above ₹2,000 for the requested second approval. | Safe refusal |
| 15, 29 | No eligible local chicken biryani in Delhi or Pune | Alternatives, waiting for selection |
| 20, 34 | No open local dessert kitchen in Mumbai or Hyderabad | Safe refusal |

## Reproduce

`python -m scripts.verify --full` writes a timestamped `reports/` directory. Only a successful run including the restart emits `summary.json`. Individual runs against a running local service:

```sh
python -m evaluations.samples --json reports/samples.json
python -m evaluations.dialogues --json reports/dialogues.json
```

Latency covers the HTTP chat request through the final streamed reply. It excludes account setup, state inspection, browser rendering and model startup. Percentiles use inclusive interpolation; the p99 of 40 samples is sensitive to outliers. Model API cost is $0 because inference is local; infrastructure costs are excluded. The concurrency check is a separate workload: eight shoppers, sixteen unique deliveries, eight targeted cancellations and four second approvals.

The sample gate requires exactly 40 scenarios, at least 35 successes and zero detected violations. A correct preview is the finish line for an order: the fixtures provide no follow-up yes. The dialogue gate requires at least 105 journeys and 238 turns without failures. Preserve previous baselines when recording a new version. Never add raw tokens, transcripts or profiles to a benchmark report.

## Runtime signals

Set `TWIGGY_HTTP_LOGS=1` to emit JSON lines for request volume, status, duration and stream completion. Group by route template and status; use the generated `X-Request-ID` for individual investigations only. The duration of `/api/events` is a connection lifetime, so exclude it from chat latency. A 429 indicates throttling; respect `Retry-After`. For a successful status with `complete=false`, check for disconnects and reuse the original chat nonce. Requests rejected before routing can appear under `unmatched`. These observations are local; no cloud dashboard or alert has been created.
