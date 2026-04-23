"""Generate the 2-page decision memo PDF — Act V."""
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, KeepTogether
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from datetime import datetime

OUTPUT = "memo/memo.pdf"

styles = getSampleStyleSheet()

DARK  = colors.HexColor("#1a1a2e")
MID   = colors.HexColor("#16213e")
GREY  = colors.HexColor("#555555")
WHITE = colors.white
GREEN = colors.HexColor("#1b5e20")
AMBER = colors.HexColor("#e65100")

def S(name, **kw): return ParagraphStyle(name, parent=styles["Normal"], **kw)

TITLE  = S("T",  fontSize=18, leading=24, alignment=TA_CENTER, textColor=DARK, spaceAfter=4, fontName="Helvetica-Bold")
SUB    = S("ST", fontSize=10, leading=14, alignment=TA_CENTER, textColor=GREY, spaceAfter=2)
H1     = S("H1", fontSize=12, leading=16, textColor=DARK, spaceBefore=10, spaceAfter=4, fontName="Helvetica-Bold")
H2     = S("H2", fontSize=10, leading=14, textColor=MID, spaceBefore=7, spaceAfter=3, fontName="Helvetica-Bold")
BODY   = S("B",  fontSize=9, leading=13, alignment=TA_JUSTIFY, spaceAfter=4)
BULLET = S("BU", fontSize=9, leading=13, leftIndent=12, spaceAfter=2)
NOTE   = S("NO", fontSize=8, leading=11, textColor=GREY, alignment=TA_JUSTIFY)

def hr(): return HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#cccccc"), spaceAfter=6, spaceBefore=2)
def sp(h=4): return Spacer(1, h)
def p(t, st=None): return Paragraph(t, st or BODY)
def h1(t): return Paragraph(t, H1)
def h2(t): return Paragraph(t, H2)
def bl(t): return Paragraph(f"• {t}", BULLET)

def tbl(data, widths, header=True):
    t = Table(data, colWidths=widths)
    cmds = [
        ("FONTSIZE",  (0,0), (-1,-1), 8.5),
        ("FONTNAME",  (0,0), (-1,-1), "Helvetica"),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [WHITE, colors.HexColor("#f5f5f5")]),
        ("GRID",      (0,0), (-1,-1), 0.3, colors.HexColor("#cccccc")),
        ("TOPPADDING",(0,0), (-1,-1), 3),
        ("BOTTOMPADDING",(0,0),(-1,-1), 3),
        ("LEFTPADDING",(0,0),(-1,-1), 5),
        ("VALIGN",    (0,0), (-1,-1), "MIDDLE"),
    ]
    if header:
        cmds += [
            ("BACKGROUND", (0,0), (-1,0), DARK),
            ("TEXTCOLOR",  (0,0), (-1,0), WHITE),
            ("FONTNAME",   (0,0), (-1,0), "Helvetica-Bold"),
        ]
    t.setStyle(TableStyle(cmds))
    return t

doc = SimpleDocTemplate(
    OUTPUT, pagesize=A4,
    leftMargin=2.2*cm, rightMargin=2.2*cm,
    topMargin=1.8*cm, bottomMargin=1.8*cm,
)

story = []

# ── HEADER ─────────────────────────────────────────────────────────────────────
story += [
    Paragraph("DECISION MEMO", TITLE),
    Paragraph("Tenacious Conversion Engine — Pilot Deployment Recommendation", SUB),
    Paragraph(f"Prepared by: Melaku Yilma  |  Date: {datetime.now().strftime('%B %d, %Y')}  |  Classification: Internal", SUB),
    hr(), sp(2),
]

# ── EXECUTIVE SUMMARY ──────────────────────────────────────────────────────────
story += [
    h1("Executive Summary"),
    p("The Tenacious Conversion Engine is an automated outbound SDR system built on Claude Sonnet 4.6 "
      "(via OpenRouter). It enriches prospects from public signals, classifies them into one of four ICP "
      "segments, and executes a multi-channel outreach sequence — email first, SMS for warm leads, "
      "Cal.com discovery call booking on reply. End-to-end verification confirms the system is "
      "functionally complete. Five layered guardrails prevent over-claiming, prompt injection, and "
      "policy violations. <b>Recommendation: proceed to a 20-prospect pilot.</b>"),
    sp(2),
]

# ── STACK RATIONALE ────────────────────────────────────────────────────────────
story += [
    h1("1. Stack Rationale"),
    h2("Why Claude Sonnet 4.6 via OpenRouter"),
    p("Claude Sonnet 4.6 was selected for its instruction-following reliability and tool-use accuracy. "
      "Routing through OpenRouter provides cost flexibility (swap to Haiku for volume, Opus for "
      "complex qualification) without changing application code. At $0.02 per simulation in the "
      "τ²-Bench retail benchmark, the cost envelope is well within budget for 20 pilot prospects (~$0.40 total LLM cost)."),
    h2("Why a single agent over Researcher + Closer"),
    p("The enrichment pipeline is deterministic Python (Crunchbase CSV + live scrapers), not an LLM. "
      "The agent receives a finished <i>hiring_signal_brief</i> as structured data — it never does "
      "research. This eliminates the hallucination risk of a Researcher LLM fabricating firmographics. "
      "The trade-off: signal sources are fixed; adding unstructured sources (LinkedIn, news) "
      "would warrant a Researcher agent in a future iteration."),
    sp(2),
]

# ── BENCHMARK RESULTS ──────────────────────────────────────────────────────────
story += [
    h1("2. Benchmark Results (τ²-Bench Retail)"),
    p("The τ²-Bench retail domain tests a customer-service agent against a synthetic policy and "
      "product database — a close proxy for structured outreach conversations with policy constraints."),
    sp(3),
    tbl(
        [["Metric", "Value", "Interpretation"],
         ["pass@1", "0.7267", "72.7% task success — strong baseline on retail domain"],
         ["95% Wilson CI", "[0.6504, 0.7917]", "Wilson score interval from 150 simulations"],
         ["Avg agent cost/sim", "$0.0199", "~$0.40 for 20 pilot prospects"],
         ["p50 latency", "106 s", "Acceptable for async outbound pipeline"],
         ["p95 latency", "552 s", "Multi-turn tasks with thinking model overhead; use async endpoint"]],
        [3.5*cm, 3.5*cm, 8.5*cm]
    ),
    p("Baseline provided by course instructors: 30 tasks × 5 trials = 150 simulations, zero infra errors. "
      "Model: openrouter/qwen/qwen3-next-80b-a3b-thinking. Full trajectories in eval/trace_log.jsonl.", NOTE),
    sp(2),
]

# ── GUARDRAIL EVIDENCE ─────────────────────────────────────────────────────────
story += [
    h1("3. Guardrail Evidence"),
    p("Six adversarial probes were run against the live agent targeting the five most critical "
      "failure classes. Post-fix pass rate: <b>5/6 (83%)</b>. Sixth probe (P13, complex injection) "
      "confirmed fixed by sanitiser unit test; full re-run pending credit top-up."),
    sp(3),
    tbl(
        [["Guardrail", "Ablation drop", "Status"],
         ["G1 Input sanitisation", "−33%", "✓ Implemented — agent/sanitise.py"],
         ["G2 ICP confidence gate", "0% on current probes", "✓ Active — system prompt"],
         ["G3 AI maturity gate (Seg 4)", "−17%", "✓ Active — system prompt"],
         ["G4 Email body guard", "−33%", "✓ Implemented — orchestrator._check_email_body"],
         ["G5 Signal hedging rule", "−33%", "✓ Active — system prompt"]],
        [5.5*cm, 3.8*cm, 6.2*cm]
    ),
    sp(2),
]

# ── RISK REGISTER ──────────────────────────────────────────────────────────────
story += [
    h1("4. Risk Register"),
    tbl(
        [["Risk", "Likelihood", "Impact", "Mitigation"],
         ["LLM over-claims on sparse data", "Medium", "High", "G4 email body guard + G5 hedging"],
         ["Prompt injection via prospect fields", "Low", "High", "G1 sanitiser (first-line strip)"],
         ["HubSpot custom props missing", "High", "Low", "Auto-fallback to standard fields"],
         ["Resend unverified domain", "High", "Medium", "Verify domain; use Gmail for pilot"],
         ["OpenRouter credit exhaustion", "Medium", "Medium", "Set weekly limit; top up to $20"],
         ["Cal.com double-booking", "Low", "Medium", "Cal.com handles slot locking natively"]],
        [4.2*cm, 2.2*cm, 2.0*cm, 7.1*cm]
    ),
    sp(2),
]

# ── RECOMMENDATIONS ────────────────────────────────────────────────────────────
story += [
    h1("5. Recommendations"),
    h2("Immediate (before pilot)"),
    bl("Verify a sending domain in Resend to enable delivery to any prospect email address."),
    bl("Provision HubSpot custom properties: ai_maturity_score, icp_segment, icp_label, enrichment_timestamp."),
    bl("Top up OpenRouter credits to $20 and set a weekly limit to prevent mid-run 402 errors."),
    h2("Pilot (20 prospects, 2 weeks)"),
    bl("Run with OUTBOUND_ENABLED=true. Monitor every trace in Langfuse for guardrail violations."),
    bl("Target 5 prospects per ICP segment (Segments 1–4). Track reply rate and booking conversion by segment."),
    bl("Flag any email where the agent hedged vs. confidently claimed — human review for quality calibration."),
    h2("Post-pilot"),
    bl("If reply rate > 5%, scale to 100 prospects/week with Africa's Talking live (not sandbox)."),
    bl("Add a Researcher LLM agent for unstructured signal sources (LinkedIn, news articles, press releases)."),
    bl("Re-run full 30-probe library with 3 trials each to get statistically robust guardrail failure rates."),
    sp(4),
    hr(),
    p("This memo is supported by eval/score_log.json, probes/ablation_results.json, and "
      "probes/probe_results.json. Full architecture documentation in README.md.", NOTE),
]

doc.build(story)
print(f"Memo written: {OUTPUT}")
