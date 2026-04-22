"""
Classify a prospect into one of four Tenacious ICP segments with confidence.

Segment 1 — Recently funded startup (any AI maturity)
Segment 2 — Mid-market restructuring (headcount reduction signal)
Segment 3 — Engineering leadership transition (new CTO / VP Eng)
Segment 4 — Specialized capability gap (AI maturity >= 2 required)
"""

from __future__ import annotations
from dataclasses import dataclass


@dataclass
class ICPResult:
    segment: int          # 1–4
    label: str
    confidence: str       # low | medium | high
    match: bool           # True if the prospect fits this segment
    rationale: str
    pitch_variant: str    # what angle to use in outreach


def classify(hiring_signal_brief: dict) -> ICPResult:
    """Return the best-fit ICP segment for a prospect."""
    funding = hiring_signal_brief.get("funding", {})
    hiring = hiring_signal_brief.get("hiring", {})
    layoffs_data = hiring_signal_brief.get("layoffs", {})
    leadership = hiring_signal_brief.get("leadership_changes", [])
    ai = hiring_signal_brief.get("ai_maturity", {})

    recent_rounds = funding.get("recent_rounds", [])
    has_recent_funding = bool(recent_rounds)
    velocity = hiring.get("engineering_velocity", "low")
    has_layoff = layoffs_data.get("recent_event", False)
    has_leadership_change = bool(leadership)
    ai_score = ai.get("score", 0)
    ai_confidence = ai.get("confidence", "low")
    open_roles = hiring.get("open_roles_estimate", 0)

    scores: dict[int, float] = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}

    # Segment 1: recently funded + hiring
    if has_recent_funding:
        scores[1] += 2.0
    if velocity in ("high", "moderate"):
        scores[1] += 1.0
    if open_roles >= 5:
        scores[1] += 0.5

    # Segment 2: restructuring (layoff + mid-size + still hiring some roles)
    if has_layoff:
        scores[2] += 2.5
    if velocity == "moderate":
        scores[2] += 0.5

    # Segment 3: leadership change
    if has_leadership_change:
        scores[3] += 3.0

    # Segment 4: specialized AI/ML capability gap (requires ai_score >= 2)
    if ai_score >= 2:
        scores[4] += 1.5 * ai_score
    if velocity == "high" and ai_score >= 2:
        scores[4] += 1.0

    # Pick best segment
    best_seg = max(scores, key=lambda k: scores[k])
    best_score = scores[best_seg]

    # Guard: Segment 4 requires ai_score >= 2
    if best_seg == 4 and ai_score < 2:
        scores[4] = 0.0
        best_seg = max(scores, key=lambda k: scores[k])
        best_score = scores[best_seg]

    # Confidence based on signal strength
    if best_score >= 2.5:
        confidence = "high"
    elif best_score >= 1.0:
        confidence = "medium"
    else:
        confidence = "low"

    match = best_score >= 1.0

    labels = {
        1: "Recently Funded Startup",
        2: "Mid-Market Restructuring",
        3: "Engineering Leadership Transition",
        4: "Specialized Capability Gap",
    }

    pitches = _pitch_variant(best_seg, ai_score, ai_confidence, recent_rounds, has_layoff)

    return ICPResult(
        segment=best_seg,
        label=labels[best_seg],
        confidence=confidence,
        match=match,
        rationale=_rationale(best_seg, scores, hiring_signal_brief),
        pitch_variant=pitches,
    )


def _pitch_variant(seg: int, ai_score: int, ai_confidence: str,
                   recent_rounds: list, has_layoff: bool) -> str:
    if seg == 1:
        if ai_score >= 2:
            return "scale_ai_team"      # scale faster than in-house hiring
        return "stand_up_ai_function"   # stand up first AI function

    if seg == 2:
        if ai_score >= 2:
            return "restructure_with_ai_focus"
        return "right_size_engineering_cost"

    if seg == 3:
        return "new_leader_fresh_start"  # new leader defining tech strategy

    if seg == 4:
        return "fill_ml_platform_gap"   # targeted capability gap

    return "generic_exploratory"


def _rationale(seg: int, scores: dict, brief: dict) -> str:
    parts = []
    funding = brief.get("funding", {})
    hiring = brief.get("hiring", {})
    layoffs_data = brief.get("layoffs", {})
    leadership = brief.get("leadership_changes", [])

    if seg == 1:
        rr = funding.get("recent_rounds", [])
        parts.append(f"{len(rr)} funding round(s) in last 180 days")
        parts.append(f"engineering velocity={hiring.get('engineering_velocity','unknown')}")
    elif seg == 2:
        parts.append("layoff event detected in last 120 days")
        parts.append(f"engineering velocity={hiring.get('engineering_velocity','unknown')}")
    elif seg == 3:
        parts.append(f"{len(leadership)} leadership change(s) detected")
    elif seg == 4:
        parts.append(f"AI maturity score={brief.get('ai_maturity',{}).get('score',0)}")

    return "; ".join(parts) if parts else "weak signals across all segments"
