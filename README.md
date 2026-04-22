# Tenacious Conversion Engine

Automated lead generation and conversion system for **Tenacious Consulting and Outsourcing** (Week 10 challenge).

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                            │
│  POST /prospect/run  ·  POST /webhooks/email/reply              │
│  POST /webhooks/sms/receive                                     │
└────────────────────────┬────────────────────────────────────────┘
                         │
            ┌────────────▼────────────┐
            │  Orchestrator (Agent)   │
            │  Claude Sonnet 4.6      │
            │  via OpenRouter         │
            └────────┬────────────────┘
                     │
     ┌───────────────┼───────────────────────────┐
     │               │                           │
┌────▼─────┐  ┌──────▼──────┐  ┌───────────────▼──────────────┐
│Enrichment│  │ICP Classifier│  │  Outreach Channels           │
│ Pipeline │  │ Segment 1–4  │  │  Email (Resend)              │
│          │  │+ confidence  │  │  SMS (Africa's Talking)       │
│Crunchbase│  └─────────────┘  │  Cal.com (discovery call)    │
│Job posts │                   └──────────────────────────────┘
│Layoffs   │                           │
│AI Maturity│                  ┌───────▼─────────────┐
│Competitor │                  │  CRM (HubSpot)       │
│Gap Brief  │                  │  Langfuse traces     │
└───────────┘                  └─────────────────────┘
```

**Channel hierarchy**: Email (primary) → SMS for warm leads → Cal.com for discovery call booking.

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env .env.local   # already configured with your credentials
```

Required env vars:
- `OPENROUTER_API_KEY` — OpenRouter API key (routes to Claude Sonnet 4.6)
- `RESEND_API_KEY` — Resend email API key
- `AT_API_KEY` / `AT_USERNAME` — Africa's Talking SMS
- `HUBSPOT_ACCESS_TOKEN` — HubSpot Private App token
- `CALCOM_API_KEY` / `CALCOM_EVENT_TYPE_ID` — Cal.com REST API
- `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` — Langfuse observability

### 3. Kill-switch

**Default is OFF**: all outbound routes to `data/sink.jsonl`.

```bash
OUTBOUND_ENABLED=true  # set in .env to enable real sends
```

### 4. Run the server

```bash
uvicorn agent.main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. Run a synthetic prospect

```bash
curl -X POST http://localhost:8000/prospect/run \
  -H 'Content-Type: application/json' \
  -d '{"company": "Acme Corp", "domain": "acme.com", "contact_email": "test@sink.local", "contact_name": "Alex"}'
```

## τ²-Bench Baseline (Act I)

Benchmark setup is in `cal.com/tau2-bench/`. Evaluation harness is `eval/harness.py`.

```bash
cd cal.com/tau2-bench
# Full 30-task × 5-trial run:
python ../../eval/harness.py --run

# Post-process existing results:
python ../../eval/harness.py --process-only
```

Results: `eval/score_log.json` · `eval/trace_log.jsonl` · `eval/baseline.md`

**Model used**: `openrouter/deepseek/deepseek-chat-v3-0324` (dev tier)
**Eval model**: `anthropic/claude-sonnet-4-6-20250514` via OpenRouter (production agent)

## Data

- `Crunchbase-dataset-samples/crunchbase-companies-information.csv` — 1,513 company records
- `data/sink.jsonl` — outbound log when kill-switch is off
- `data/hiring_signal_brief.json` / `data/competitor_gap_brief.json` — per-prospect enrichment outputs

## Project Structure

```
agent/
  main.py             FastAPI app (webhooks + /prospect/run)
  orchestrator.py     Claude Sonnet 4.6 agent with tools
  email_handler.py    Resend integration
  sms_handler.py      Africa's Talking integration
  hubspot_client.py   HubSpot CRM
  calcom_client.py    Cal.com booking
  icp_classifier.py   ICP segment 1–4 with confidence
  enrichment/
    pipeline.py       Full enrichment orchestrator
    crunchbase.py     Crunchbase ODM CSV lookup
    job_posts.py      BuiltIn/Wellfound job post scraper
    layoffs.py        layoffs.fyi scraper
    ai_maturity.py    AI maturity scorer (0–3)
    competitor_gap.py Top-quartile peer gap brief
  templates/
    email_templates.py  Per-segment email copy
    sms_templates.py    SMS scheduling copy
eval/
  harness.py          tau2-bench wrapper + Langfuse
  score_log.json      Baseline metrics
  trace_log.jsonl     Full trajectories
  baseline.md         ≤400-word baseline summary
```
