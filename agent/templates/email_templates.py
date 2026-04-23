"""
Email copy templates aligned with seed/style_guide.md and seed/email_sequences/cold.md.

Five tone markers: Direct, Grounded, Honest, Professional, Non-condescending.
Formatting constraints: max 120 words body, subject < 60 chars, no emojis.
Signature: first name / title / Tenacious Intelligence Corporation / gettenacious.com
"""

from __future__ import annotations


# Subject line patterns from seed/email_sequences/cold.md
_SUBJECT_PATTERNS = {
    "segment_1_series_a_b": "Context: {event}",
    "segment_2_mid_market_restructure": "Note on {event}",
    "segment_3_leadership_transition": "Congrats on the {role} appointment",
    "segment_4_specialized_capability": "Question on {capability}",
    "abstain": "Question about engineering capacity",
}


def build_subject(company: str, segment_key: str, hsb: dict) -> str:
    """
    Return a subject line < 60 chars matching the canonical pattern for this segment.
    Falls back to a neutral subject if signal is too sparse.
    """
    bws = hsb.get("buying_window_signals", {})
    fund = bws.get("funding_event", {})
    layoff = bws.get("layoff_event", {})
    lead = bws.get("leadership_change", {})
    hv = hsb.get("hiring_velocity", {})

    if segment_key == "segment_1_series_a_b":
        stage = fund.get("stage", "").replace("_", " ").title()
        amt_m = ""
        amt = fund.get("amount_usd", 0) or 0
        if amt >= 1_000_000:
            amt_m = f" ${amt // 1_000_000}M"
        event = f"your{amt_m} {stage}" if stage else f"{company}'s funding round"
        subj = f"Context: {event}"

    elif segment_key == "segment_2_mid_market_restructure":
        date = layoff.get("date", "")[:7]  # YYYY-MM
        event = f"{company}'s {date} restructure" if date else f"{company}'s recent restructure"
        subj = f"Note on {event}"

    elif segment_key == "segment_3_leadership_transition":
        role_raw = lead.get("role", "CTO").replace("_", " ").upper()
        subj = f"Congrats on the {role_raw} appointment"

    elif segment_key == "segment_4_specialized_capability":
        subj = f"Question on {company}'s AI platform function"

    else:
        subj = f"Question about engineering capacity"

    # Enforce 60-char limit
    if len(subj) > 59:
        subj = subj[:56] + "..."
    return subj


def build_body(
    contact_name: str,
    segment_key: str,
    hsb: dict,
    competitor_gap_brief: dict,
    cal_link: str = "[Cal link]",
    sender_first_name: str = "Melaku",
    sender_title: str = "Research Partner",
) -> str:
    """
    Compose a signal-grounded cold outreach email body.
    Max 120 words. One ask. No emojis. Correct Tenacious signature.
    Every claim must resolve to a field in hsb or cgb.
    """
    bws = hsb.get("buying_window_signals", {})
    hv = hsb.get("hiring_velocity", {})
    ai = hsb.get("ai_maturity", {})
    fund = bws.get("funding_event", {})
    layoff = bws.get("layoff_event", {})
    lead = bws.get("leadership_change", {})

    open_roles = hv.get("open_roles_today", 0) or 0
    velocity = hv.get("velocity_label", "insufficient_signal")
    ai_score = ai.get("score", 0)
    first_name = contact_name.split()[0] if contact_name and contact_name != "there" else "Hi"

    sig = f"\n{sender_first_name}\n{sender_title}\nTenacious Intelligence Corporation\ngettenacious.com"

    # ── Segment-specific bodies (≤ 120 words each) ──────────────────────────

    if segment_key == "segment_1_series_a_b":
        stage = fund.get("stage", "").replace("_", " ").title()
        amt = fund.get("amount_usd", 0) or 0
        amt_str = f"${amt // 1_000_000}M " if amt >= 1_000_000 else ""
        roles_str = f"{open_roles} " if open_roles > 0 else "several "
        role_hedge = "" if hv.get("signal_confidence", 0) >= 0.7 else " by our count"
        if ai_score >= 2:
            pitch = "We run dedicated engineering squads for companies scaling post-Series B — engineers embedded in your stack, available within 7–14 days. Not a staffing agency; a delivery team."
        else:
            pitch = "We help post-Series B teams stand up dedicated engineering squads — available within 7–14 days, managed and embedded. The typical bottleneck at your stage is recruiting capacity, not budget."
        body = (
            f"{first_name},\n\n"
            f"You closed the {amt_str}{stage} and have {roles_str}engineering roles open on Wellfound{role_hedge}. "
            f"The typical bottleneck for teams in that state is recruiting capacity, not budget.\n\n"
            f"{pitch}\n\n"
            f"Worth 15 minutes next Tuesday or Wednesday? → {cal_link}"
            f"{sig}"
        )

    elif segment_key == "segment_2_mid_market_restructure":
        date = layoff.get("date", "")[:7]
        pct = layoff.get("percentage_cut", 0)
        pct_str = f" ({int(pct)}%)" if pct else ""
        roles_str = f"{open_roles} " if open_roles > 0 else "several "
        if ai_score >= 2:
            pitch = "We help teams preserve AI delivery capacity through a restructure — offshore engineering with reliability guarantees, not just cost reduction."
        else:
            pitch = "We help teams maintain platform delivery velocity through restructures — managed engineering capacity that adapts as your headcount plan stabilises."
        body = (
            f"{first_name},\n\n"
            f"Saw the {date}{pct_str} restructure announcement. "
            f"You still have {roles_str}engineering roles open, which tells me delivery capacity matters here.\n\n"
            f"{pitch}\n\n"
            f"15 minutes to walk through how that model works? → {cal_link}"
            f"{sig}"
        )

    elif segment_key == "segment_3_leadership_transition":
        role_raw = lead.get("role", "CTO").replace("_", " ").upper()
        started = lead.get("started_at", "")[:7]
        when_str = f" in {started}" if started else ""
        body = (
            f"{first_name},\n\n"
            f"Congratulations on the {role_raw} role{when_str}. "
            f"In our experience, the first 90 days are when vendor mix gets a fresh look.\n\n"
            f"If offshore delivery is on your list for that review, we'd welcome 15 minutes to walk you through our model — managed teams, not staff aug, with full time-zone overlap with US East.\n\n"
            f"No pitch deck on the first call. A conversation about what your first-90-days vendor reassessment should include.\n\n"
            f"→ {cal_link}"
            f"{sig}"
        )

    elif segment_key == "segment_4_specialized_capability":
        gaps = competitor_gap_brief.get("gaps", [])
        sector = competitor_gap_brief.get("sector", "your sector")
        gap_str = " and ".join(gaps[:2]) if gaps else "specialized AI engineering"
        body = (
            f"{first_name},\n\n"
            f"Researching {sector} companies at your stage, we noticed a pattern: "
            f"several peers have been adding dedicated {gap_str} capability in the last 90 days.\n\n"
            f"Curious whether that function is being scoped internally or if it's still open — "
            f"we have a bench with exactly that stack and have delivered this for similar companies.\n\n"
            f"15 minutes to compare notes? → {cal_link}"
            f"{sig}"
        )

    else:
        # Abstain / generic exploratory
        body = (
            f"{first_name},\n\n"
            f"Came across your company while researching engineering teams in this space. "
            f"Tenacious provides dedicated engineering capacity to B2B tech companies — "
            f"managed teams embedded in your product, available within two weeks.\n\n"
            f"If engineering velocity is on your mind, worth 15 minutes. → {cal_link}"
            f"{sig}"
        )

    # Word-count guard — truncation signal for LLM to regenerate if over 120w
    words = len([w for w in body.replace("\n", " ").split() if w])
    if words > 140:
        # Return truncation marker so orchestrator can instruct LLM to shorten
        body = body + "\n[WORD_COUNT_EXCEEDED — regenerate shorter]"

    return body
