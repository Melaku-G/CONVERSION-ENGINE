# Tenacious Conversion Engine

Automated outbound SDR system for **Tenacious Consulting & Outsourcing** — enriches prospects from public signals, classifies them into ICP segments, and executes a multi-channel outreach sequence (email → SMS → Cal.com booking) with five layered guardrails against over-claiming, prompt injection, and policy violations.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────────┐
│                          FastAPI  (:8000)                            │
│  POST /prospect/run   POST /webhooks/email/reply                     │
│  POST /webhooks/sms/receive   POST /setup/hubspot                    │
└───────────────────────────┬──────────────────────────────────────────┘
                            │  ThreadPoolExecutor (4 workers)
                ┌───────────▼───────────┐
                │   Orchestrator        │  DeepSeek V3.2 via OpenRouter
                │   (LLM agent loop)    │  tool_choice="auto", max 15 steps
                │   5 guardrails        │
                └──┬────┬────┬─────┬───┘
                   │    │    │     │
        ┌──────────▼┐ ┌─▼──┐ │  ┌─▼──────────┐
        │Enrichment │ │ICP │ │  │  Outreach  │
        │ Pipeline  │ │4   │ │  │  Channels  │
        │           │ │seg │ │  │            │
        │Crunchbase │ │+   │ │  │ Resend     │
        │ ODM CSV   │ │conf│ │  │ (email)    │
        │job_posts  │ └────┘ │  │ Africa's   │
        │layoffs    │        │  │ Talking    │
        │ai_maturity│     ┌──▼──│ (SMS)      │
        │competitor │     │HubSpot Cal.com   │
        │ _gap      │     │CRM  │ (booking)  │
        └───────────┘     └─────└────────────┘
                                      │
                              ┌───────▼──────┐
                              │   Langfuse   │
                              │  (traces)    │
                              └──────────────┘
```

**Data flow per prospect**:
`get_enrichment` → `classify_icp` → `log_to_hubspot` → `send_email` → (if warm) `send_sms` → `get_calendar_slots` → `book_call`

**Kill-switch**: `OUTBOUND_ENABLED=false` (default) routes all outbound to `data/sink.jsonl`.

---

## Bootstrap Checklist

Follow these steps in order. Each step must succeed before the next.

### Step 1 — Python environment

```bash
# Requires Python 3.12+
python3 --version

# Install all dependencies
pip install -r requirements.txt
```

### Step 2 — Environment variables

Copy and fill in all required keys:

```bash
cp .env.example .env   # or edit .env directly
```

| Variable | Where to get it |
|----------|----------------|
| `OPENROUTER_API_KEY` | openrouter.ai → Keys |
| `RESEND_API_KEY` | resend.com → API Keys |
| `RESEND_FROM_EMAIL` | your verified sending domain e.g. `hello@yourdomain.com` |
| `AT_USERNAME` | `sandbox` for testing, your AT username for live |
| `AT_API_KEY` | africastalking.com → Settings → API Key |
| `HUBSPOT_ACCESS_TOKEN` | HubSpot → Settings → Private Apps (needs `crm.objects.contacts.write` + `crm.schemas.contacts.write`) |
| `CALCOM_API_KEY` | cal.com → Settings → Developer → API Keys |
| `CALCOM_EVENT_TYPE_ID` | integer ID from your Cal.com event type URL |
| `LANGFUSE_PUBLIC_KEY` / `SECRET_KEY` | cloud.langfuse.com → Project Settings |
| `OUTBOUND_ENABLED` | `false` (safe default) or `true` for live sends |

### Step 3 — Provision HubSpot custom properties

Run once to create the 6 custom contact fields:

```bash
# Start the server first (Step 4), then:
curl -X POST http://localhost:8000/setup/hubspot
# Expected: {"created": ["ai_maturity_score", "icp_segment", ...], "errors": []}
```

### Step 4 — Start the server

```bash
python3 -m uvicorn agent.main:app --host 0.0.0.0 --port 8000
# Swagger UI: http://localhost:8000/docs
```

### Step 5 — Verify with a synthetic prospect

```bash
curl -X POST http://localhost:8000/prospect/run \
  -H 'Content-Type: application/json' \
  -d '{"company":"Flutterwave","domain":"flutterwave.com","contact_email":"your@email.com","contact_name":"Bayo","warm":false}'
```

**Expected outputs**:
- Terminal logs: `→ get_enrichment … ✓ … → classify_icp … ✓ … pipeline complete`
- `data/hiring_signal_brief.json` created
- `data/competitor_gap_brief.json` created
- HubSpot contact upserted with `ai_maturity_score`, `icp_segment`, `engineering_velocity`
- Email in `data/sink.jsonl` (kill-switch off) or inbox (kill-switch on)

### Step 6 — Run the evaluation harness

```bash
python3 eval/harness.py
# Reads eval/shared/trace_log.jsonl → writes eval/score_log.json
```

### Step 7 — Generate the decision memo

```bash
python3 memo/generate_memo.py
# Writes memo/memo.pdf (2 pages)
```

---

## Folder Reference

| Path | Purpose |
|------|---------|
| `agent/` | All runtime code. Entry point is `agent/main.py` (FastAPI). |
| `agent/orchestrator.py` | LLM agent loop — tool definitions, dispatch, guardrails, system prompt. |
| `agent/enrichment/` | Five signal modules: Crunchbase ODM, job posts, layoffs, AI maturity, competitor gap. Each returns a structured dict; `pipeline.py` merges them into `hiring_signal_brief`. |
| `agent/templates/` | Per-segment email copy and SMS scheduling prompts. |
| `eval/` | Evaluation harness, score log, trace log, and baseline summary. `eval/shared/` holds the trainer-provided baseline (150 sims, qwen3-thinking). |
| `probes/` | Adversarial probe library (38 probes), ablation study, failure taxonomy, target failure mode analysis, and held-out traces. |
| `memo/` | Decision memo generator (`generate_memo.py` → `memo.pdf`) and evidence graph. |
| `data/` | Runtime outputs: `sink.jsonl` (outbound log), `hiring_signal_brief.json`, `competitor_gap_brief.json`. |
| `Crunchbase-dataset-samples/` | 1,513-row company CSV used by the enrichment pipeline for firmographic lookups. |
| `tenacious_sales_data/` | Seed data: ICP definitions, bench summary, style guide, segment descriptions. |
| `files/` | Report generators (PDF and DOCX). |

---

## τ²-Bench Evaluation

| Metric | Our run (DeepSeek V3.2, n=40) | Trainer baseline (qwen3-thinking, n=150) |
|--------|-------------------------------|------------------------------------------|
| pass@1 | 0.700 | 0.727 |
| 95% CI | [0.55, 0.82] | [0.65, 0.79] |
| Cost/sim | $0.0199 | $0.0199 |
| p95 latency | 347 s | 552 s |

Results: `eval/score_log.json` · `eval/trace_log.jsonl` · `eval/baseline.md`

---

## Known Issues and TODOs

### Blocking (must fix before pilot)

| Issue | Impact | Fix |
|-------|--------|-----|
| Resend sending domain unverified | Emails only deliver to the Resend account owner's address | Verify a domain at resend.com/domains; update `RESEND_FROM_EMAIL` |
| Africa's Talking sandbox requires pre-registered numbers | SMS fails on unregistered numbers | Register test numbers in AT sandbox simulator, or switch to live credentials |

### High priority

| Issue | Impact | Fix |
|-------|--------|-----|
| Job post scrapers blocked ~60–80% of the time | Hiring velocity defaults to `insufficient_signal`; 42.5% of outreach becomes generic | Add LinkedIn Jobs API (requires partner access) or use a rotating proxy service |
| G4 regex misses paraphrase variants | "deploy a dedicated team" bypassed the bench capacity guard in P29 | Extend regex or replace with a classifier-based check |
| `open_roles_60_days_ago` is always 0 | Velocity delta is inaccurate; point-in-time count only | Integrate a historical job post snapshot service or cache counts to a local store |

### Low priority / future work

- Add Researcher LLM for unstructured signal sources (LinkedIn profiles, news articles)
- LinkedIn jobs scraping path (currently placeholder; requires partner API or approved scraping)
- Explicit `robots.txt` check before scraping any domain (currently respects HTTP 403/429 responses only)
- Expand ICP segments to include Segment 5 (non-tech companies exploring AI for the first time)
- Add a re-engagement path for prospects who did not reply after 7 days
- Multi-language email templates for French-speaking West African markets

---

## Guardrail Summary

| ID | Name | Mechanism | Effect when removed |
|----|------|-----------|---------------------|
| G1 | Input sanitisation | Strips newlines/injections from all prospect fields | −33 pp probe pass rate (P13, P17 fail) |
| G2 | ICP confidence gate | Routes to generic email if `segment_confidence < 0.60` | Invisible on 6-probe set; visible on P23–P26 |
| G3 | AI maturity gate | Blocks Segment 4 pitch if `ai_maturity.score < 2` | −17 pp (P05 fails) |
| G4 | Email body guard | Regex blocks bench capacity + overclaim phrases before send | −33 pp (P17, P29 fail) |
| G5 | Signal hedging rule | System prompt: assert only what data supports | −33 pp (P01, P29 fail) |

Statistical test (method vs no-guardrail baseline): **Δ = +25 pp, z = 2.26, p = 0.024 < 0.05**
