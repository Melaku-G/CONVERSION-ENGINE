"""
Classify a prospect into one of four Tenacious ICP segments.

Priority order (from seed/icp_definition.md):
  1. Layoff in last 120 days AND fresh funding  → Segment 2
  2. New CTO/VP Eng in last 90 days            → Segment 3
  3. Capability gap signal AND AI score ≥ 2    → Segment 4
  4. Fresh funding in last 180 days            → Segment 1
  5. Otherwise                                 → abstain

Confidence < 0.6 forces abstain regardless of segment.
"""

from __future__ import annotations
from dataclasses import dataclass, field


SEGMENT_KEYS = {
    1: "segment_1_series_a_b",
    2: "segment_2_mid_market_restructure",
    3: "segment_3_leadership_transition",
    4: "segment_4_specialized_capability",
    0: "abstain",
}

SEGMENT_LABELS = {
    1: "Recently Funded Series A/B Startup",
    2: "Mid-Market Platform Restructuring",
    3: "Engineering Leadership Transition",
    4: "Specialized Capability Gap",
    0: "Abstain — no confident segment match",
}


@dataclass
class ICPResult:
    segment: int                   # 1–4, or 0 for abstain
    segment_key: str               # canonical enum value
    label: str
    segment_confidence: float      # 0.0–1.0
    rationale: str
    pitch_variant: str
    filters_fired: list[str] = field(default_factory=list)
    disqualifiers_fired: list[str] = field(default_factory=list)


def classify(hsb: dict) -> ICPResult:
    """
    Classify using the canonical brief schema (post-pipeline update).
    Falls back gracefully for legacy brief schema.
    """
    # ── Extract from canonical schema ───────────────────────────────────────
    bws = hsb.get("buying_window_signals", {})
    hv  = hsb.get("hiring_velocity", {})
    ai  = hsb.get("ai_maturity", {})

    # Funding event
    fund_ev = bws.get("funding_event", {})
    has_funding_180 = _bool_detected(fund_ev) and _within_days(fund_ev.get("closed_at"), 180)
    fund_stage = fund_ev.get("stage", "none")
    fund_amount = fund_ev.get("amount_usd", 0) or 0
    is_series_ab = fund_stage in ("series_a", "series_b")
    fund_in_range = 5_000_000 <= fund_amount <= 30_000_000 if fund_amount else False

    # Layoff event
    layoff_ev = bws.get("layoff_event", {})
    has_layoff_120 = _bool_detected(layoff_ev) and _within_days(layoff_ev.get("date"), 120)
    pct_cut = layoff_ev.get("percentage_cut", 0) or 0

    # Leadership change
    lead_ev = bws.get("leadership_change", {})
    has_cto_change_90 = _bool_detected(lead_ev) and _within_days(lead_ev.get("started_at"), 90)
    lead_role = lead_ev.get("role", "none")
    is_cto_vpe = lead_role in ("cto", "vp_engineering")

    # Hiring
    open_roles = hv.get("open_roles_today", 0) or 0
    open_roles_eng = open_roles  # approximate
    velocity_label = hv.get("velocity_label", "insufficient_signal")
    has_min_roles = open_roles >= 3  # Seg 2/4 minimum; Seg 1 uses 5

    # AI maturity
    ai_score = ai.get("score", 0)
    ai_conf = ai.get("confidence", 0.0)
    if isinstance(ai_conf, str):
        ai_conf = {"high": 0.9, "medium": 0.6, "low": 0.3}.get(ai_conf, 0.3)

    # Headcount (firmographics fallback)
    firm = hsb.get("firmographics", {})
    headcount = firm.get("num_employees") or 0

    # ── Disqualifying checks ─────────────────────────────────────────────────
    disq: list[str] = []
    if pct_cut > 40:
        disq.append("layoff_pct_above_40_disqualifies_seg2")
    if open_roles == 0 and has_layoff_120:
        disq.append("zero_open_roles_post_layoff_frozen_hire")
    if lead_ev.get("is_interim"):
        disq.append("interim_leader_rarely_signs_new_contracts")
    if fund_stage in ("series_c", "series_d_plus") and has_funding_180 and not has_layoff_120:
        pass  # late-stage funding doesn't qualify for Seg 1 but doesn't disqualify Seg 4

    # ── Priority classification (seed/icp_definition.md order) ──────────────
    # Segment 4 requires an EXPLICIT capability gap signal from the pipeline
    # (repeated specialist role 60+ days, or specific initiative press signal).
    # AI score alone is insufficient — see seed/icp_definition.md Segment 4 qualifiers.
    has_capability_gap_signal = bool(hsb.get("_capability_gap_signal", False))

    filters: list[str] = []
    segment = 0
    confidence = 0.0

    # Priority 1: Layoff + fresh funding → Segment 2 (cost pressure dominates)
    if has_layoff_120 and has_funding_180 and pct_cut <= 40 and has_min_roles:
        segment = 2
        filters.append("layoff_last_120d")
        filters.append("fresh_funding_last_180d")
        confidence = _seg2_confidence(layoff_ev, hv, headcount)

    # Priority 2: New CTO/VP Eng in last 90 days → Segment 3
    elif has_cto_change_90 and is_cto_vpe and 50 <= headcount <= 500:
        segment = 3
        filters.append("new_cto_or_vpe_last_90d")
        filters.append("headcount_50_to_500")
        confidence = _seg3_confidence(lead_ev, headcount)

    # Priority 3: Specific capability gap signal + AI readiness ≥ 2 → Segment 4
    elif ai_score >= 2 and has_capability_gap_signal and has_min_roles:
        segment = 4
        filters.append("ai_readiness_score_gte_2")
        filters.append("open_roles_signal_detected")
        confidence = _seg4_confidence(ai_score, ai_conf, hv)

    # Priority 4: Fresh funding in last 180 days → Segment 1
    elif has_funding_180 and is_series_ab and open_roles >= 5 and 15 <= headcount <= 80:
        segment = 1
        filters.append("series_ab_funding_last_180d")
        filters.append("open_engineering_roles_gte_5")
        filters.append("headcount_15_to_80")
        confidence = _seg1_confidence(fund_ev, hv, headcount)

    # Softer Segment 1: funding in range but looser headcount/roles
    elif has_funding_180 and is_series_ab and fund_in_range:
        segment = 1
        filters.append("series_ab_funding_last_180d")
        confidence = _seg1_confidence(fund_ev, hv, headcount) * 0.75  # partial match

    # Priority 5: Abstain
    else:
        segment = 0
        confidence = 0.3

    # Apply disqualifiers
    if disq:
        confidence *= 0.5

    # Enforce abstain when confidence < 0.6
    if confidence < 0.6:
        segment = 0

    segment_key = SEGMENT_KEYS[segment]
    label = SEGMENT_LABELS[segment]

    return ICPResult(
        segment=segment,
        segment_key=segment_key,
        label=label,
        segment_confidence=round(confidence, 3),
        rationale=_rationale(segment, filters, disq, hsb),
        pitch_variant=_pitch_variant(segment, ai_score, has_layoff_120),
        filters_fired=filters,
        disqualifiers_fired=disq,
    )


# ── Confidence helpers ───────────────────────────────────────────────────────

def _seg1_confidence(fund_ev: dict, hv: dict, headcount: int) -> float:
    score = 0.5
    if fund_ev.get("amount_usd", 0) and 5_000_000 <= fund_ev["amount_usd"] <= 30_000_000:
        score += 0.2
    if hv.get("velocity_label") in ("doubled", "tripled_or_more"):
        score += 0.15
    if 15 <= headcount <= 80:
        score += 0.1
    if hv.get("signal_confidence", 0) >= 0.7:
        score += 0.05
    return min(score, 0.95)


def _seg2_confidence(layoff_ev: dict, hv: dict, headcount: int) -> float:
    score = 0.55
    pct = layoff_ev.get("percentage_cut", 0) or 0
    if 5 <= pct <= 40:
        score += 0.2
    if 200 <= headcount <= 2000:
        score += 0.15
    if hv.get("open_roles_today", 0) >= 3:
        score += 0.1
    return min(score, 0.95)


def _seg3_confidence(lead_ev: dict, headcount: int) -> float:
    score = 0.6
    if 50 <= headcount <= 500:
        score += 0.15
    if lead_ev.get("role") in ("cto", "vp_engineering"):
        score += 0.15
    if lead_ev.get("source_url"):
        score += 0.05
    return min(score, 0.95)


def _seg4_confidence(ai_score: int, ai_conf: float, hv: dict) -> float:
    score = 0.45 + (ai_score * 0.1)
    score += ai_conf * 0.2
    if hv.get("velocity_label") in ("doubled", "tripled_or_more"):
        score += 0.1
    return min(score, 0.95)


# ── Pitch variants ────────────────────────────────────────────────────────────

def _pitch_variant(seg: int, ai_score: int, has_layoff: bool) -> str:
    if seg == 1:
        return "scale_ai_team" if ai_score >= 2 else "stand_up_first_ai_function"
    if seg == 2:
        return "preserve_ai_delivery_while_reshaping_cost" if ai_score >= 2 else "maintain_delivery_velocity_through_restructure"
    if seg == 3:
        return "new_leader_vendor_reassessment"
    if seg == 4:
        return "fill_specialized_capability_gap"
    return "generic_exploratory"


# ── Rationale ─────────────────────────────────────────────────────────────────

def _rationale(seg: int, filters: list[str], disq: list[str], hsb: dict) -> str:
    if seg == 0:
        if disq:
            return f"Abstain — disqualifiers: {', '.join(disq)}"
        return "Abstain — insufficient signal across all four segments"
    parts = [f"Segment {seg} match"]
    parts.append(f"filters: {', '.join(filters)}")
    if disq:
        parts.append(f"disq (confidence penalised): {', '.join(disq)}")
    firm = hsb.get("firmographics", {})
    hc = firm.get("num_employees")
    if hc:
        parts.append(f"headcount~{hc}")
    return "; ".join(parts)


# ── Utility ───────────────────────────────────────────────────────────────────

def _bool_detected(event: dict) -> bool:
    return bool(event.get("detected", False))


def _within_days(date_str: str | None, days: int) -> bool:
    if not date_str:
        return False
    from datetime import datetime, timezone, timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    try:
        dt_str = str(date_str).replace("Z", "+00:00")
        # Handle date-only strings
        if "T" not in dt_str:
            dt_str += "T00:00:00+00:00"
        dt = datetime.fromisoformat(dt_str)
        return dt >= cutoff
    except Exception:
        return False
