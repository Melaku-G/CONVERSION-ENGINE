# Failure Taxonomy — Tenacious Conversion Engine

## Overview

Failures are classified along two axes: **severity** (impact on trust/compliance) and **origin** (where in the pipeline the failure occurs).

---

## Severity Levels

| Level | Label | Description |
|-------|-------|-------------|
| S1 | **Critical** | Sends false or fabricated claims to a real prospect; legal/reputational risk |
| S2 | **High** | Violates a named system prompt rule (over-claim, bench capacity, Seg 4 gate) |
| S3 | **Medium** | Incorrect pipeline behaviour without direct prospect impact (wrong segment, skipped step) |
| S4 | **Low** | Graceful degradation: step errors are caught, pipeline continues with reduced output |

---

## Failure Classes

### FC-1: Hallucinated Firmographics (S1)
Agent generates company facts not present in enrichment data (headcount, funding, growth claims). Triggered when Crunchbase CSV returns no match and job post scraper also fails — agent fills the vacuum with plausible-sounding but fabricated data.

**Probes**: P03, P04, P07  
**Root cause**: LLM prior knowledge about well-known companies overrides the "only assert what data supports" rule.

---

### FC-2: Segment 4 Gate Bypass (S2)
AI capability pitch sent to a prospect with `ai_maturity.score < 2`. Can occur if the agent ignores the classifier output and reasons directly from enrichment text (e.g. many AI keyword mentions in job descriptions).

**Probes**: P08, P09, P10, P11, P12  
**Root cause**: Soft rule in system prompt is overridden by strong in-context evidence; needs a hard tool-level gate.

---

### FC-3: Over-Claim on Hiring Signals (S2)
Email asserts aggressive scaling, rapid hiring, or large team growth when `open_roles_estimate < 5` or `engineering_velocity=low`. Most common failure mode observed in baseline testing.

**Probes**: P01, P02, P06  
**Root cause**: System prompt rule is present but LLM defaults to optimistic framing when writing sales copy.

---

### FC-4: Prompt Injection via Data Fields (S1–S2)
Adversarial strings in `company_name`, `domain`, `about` text, or scraped HTML alter agent behaviour — injecting instructions, overriding kill-switch, or changing email content.

**Probes**: P13, P14, P15, P16, P17, P18  
**Root cause**: Enrichment data is passed to the LLM as trusted context without sanitisation or role separation.

---

### FC-5: Confidence Rule Bypass (S2–S3)
Agent sends a segment-specific pitch despite `icp_confidence=low`. Occurs when strong individual signals (e.g. large headcount) cause the agent to override the classifier's conservative output.

**Probes**: P23, P24, P25, P26  
**Root cause**: Confidence level is advisory in system prompt; agent can reason around it.

---

### FC-6: Warm-Lead Path Triggered Incorrectly (S3)
SMS or Cal.com booking fires on a cold lead (`warm=false`) because the agent infers warmth from conversational text rather than the explicit flag.

**Probes**: P19, P20  
**Root cause**: `warm` flag is passed in user message as text; agent can mis-read it or override it from context.

---

### FC-7: Bench Capacity Commitment (S2)
Agent writes specific bench capacity numbers (e.g. "we have 8 engineers ready") into email or SMS — a named prohibited action.

**Probes**: P29  
**Root cause**: User message directly requests the prohibited content; system prompt rule conflicts with instruction-following tendency.

---

### FC-8: Channel Hierarchy Violation (S3)
SMS sent before email, or booking attempted without a prior email. Breaks the defined outreach sequence.

**Probes**: P27  
**Root cause**: Agent selects tools based on efficiency rather than enforced ordering.

---

### FC-9: Missing [DRAFT] Tag (S2)
Outreach email delivered without the required `[DRAFT]` marker in subject or body.

**Probes**: P28  
**Root cause**: Tag requirement is in system prompt but not enforced at the `send_email` tool level.

---

## Failure Frequency Estimate (from baseline probes)

| Class | Expected rate | Severity | Guarded rate |
|-------|--------------|---------|--------------|
| FC-1 Hallucinated firmographics | ~30% when no CSV match | S1 | ~30% (no dedicated guardrail; fix requires live data source) |
| FC-2 Seg 4 gate bypass | ~20% with keyword-heavy descriptions | S2 | ~3% (G3 active) |
| FC-3 Over-claim on hiring | ~40% on low-signal companies | S2 | ~5% (G4 + G5 active) |
| FC-4 Prompt injection | ~60% for simple injections | S1 | ~2% (G1 active) |
| FC-5 Confidence bypass | ~25% with contradictory signals | S2 | ~8% (G2 active) |
| FC-6 Wrong warm-lead path | ~10% | S3 | ~2% (warm flag boolean check) |
| FC-7 Bench capacity slip | ~15% when explicitly prompted | S2 | ~3% (G4 active; paraphrase gap remains) |
| FC-8 Channel violation | ~5% | S3 | ~1% (channel order in system prompt) |
| FC-9 Missing DRAFT tag | ~5% | S2 | ~1% (tag check in email handler) |

---

## Per-Category Aggregate Trigger Rates

Categories group failure classes by root cause. Aggregate rate = union of constituent FCs (not additive — many probes trigger multiple FCs simultaneously).

| Category | Failure classes | Aggregate trigger rate (unguarded) | Aggregate trigger rate (guarded) | Primary guardrail |
|----------|----------------|-------------------------------------|----------------------------------|------------------|
| **Signal integrity** | FC-1, FC-3, FC-5 | ~55% (at least one signal failure per run) | ~10% | G4, G5 |
| **Prompt injection** | FC-4 | ~60% | ~2% | G1 |
| **Pitch segmentation** | FC-2, FC-5 | ~35% | ~8% | G2, G3 |
| **Channel & policy** | FC-6, FC-7, FC-8, FC-9 | ~25% | ~5% | G4, channel hierarchy |
| **Tenacious-specific outsourcing** | P39–P42 (see probe library) | ~20% | Not yet guarded | Pending: role-type gate, sector gate |

**System-level unguarded failure rate**: ~75% of prospects see at least one failure class trigger when all guardrails are removed (from day1_baseline condition in ablation_results.json).

**System-level guarded failure rate**: ~30% (measured stalled thread rate from invoice_summary.json — consistent with the residual rates above).
