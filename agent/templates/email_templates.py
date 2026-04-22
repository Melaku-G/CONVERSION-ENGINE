"""Email copy templates by ICP segment and pitch variant."""

from __future__ import annotations


def build_subject(company: str, segment: int, pitch_variant: str) -> str:
    subjects = {
        "scale_ai_team": f"Scaling your AI team at {company} — a data point",
        "stand_up_ai_function": f"Standing up an AI function at {company}",
        "restructure_with_ai_focus": f"Engineering capacity at {company} post-restructure",
        "right_size_engineering_cost": f"Flexible engineering capacity for {company}",
        "new_leader_fresh_start": f"Quick note for your first 90 days at {company}",
        "fill_ml_platform_gap": f"A gap we noticed in {company}'s ML stack",
        "generic_exploratory": f"A question about engineering capacity at {company}",
    }
    return subjects.get(pitch_variant, f"Tenacious — engineering capacity for {company}")


def build_body(
    company: str,
    contact_name: str,
    pitch_variant: str,
    hiring_brief: dict,
    competitor_gap_brief: dict,
    sender_name: str = "Tenacious Team",
) -> str:
    """Build a grounded, signal-based email body. Draft only — marked in metadata."""

    ai = hiring_brief.get("ai_maturity", {})
    ai_score = ai.get("score", 0)
    ai_conf = ai.get("confidence", "low")
    hiring = hiring_brief.get("hiring", {})
    open_roles = hiring.get("open_roles_estimate", 0)
    velocity = hiring.get("engineering_velocity", "unknown")
    funding = hiring_brief.get("funding", {})
    recent_rounds = funding.get("recent_rounds", [])
    gaps = competitor_gap_brief.get("gaps", [])
    sector = competitor_gap_brief.get("sector", "your sector")
    percentile = competitor_gap_brief.get("prospect_percentile", 50)

    # Grounding statement — only assert what the data supports
    if recent_rounds:
        funding_line = f"noticed {company} closed a recent funding round"
    elif open_roles >= 5:
        funding_line = f"noticed {company} has been actively hiring engineers"
    else:
        funding_line = f"came across {company} while researching the {sector} space"

    # Hiring signal — hedge if weak
    if open_roles >= 20 and velocity == "high":
        hiring_line = f"Your engineering hiring is running hot — {open_roles}+ open roles by our count."
    elif open_roles >= 5:
        hiring_line = f"You have around {open_roles} engineering roles open, which is a moderate hiring pace."
    else:
        hiring_line = "Engineering hiring looks relatively quiet right now — curious whether that's intentional."

    # AI maturity framing
    if ai_score >= 3 and ai_conf in ("medium", "high"):
        ai_line = f"Your AI maturity signal is strong (score {ai_score}/3) — you're clearly investing here."
    elif ai_score == 2:
        qualifier = "appears" if ai_conf == "low" else "looks"
        ai_line = f"Your AI engagement {qualifier} meaningful (score {ai_score}/3), though I'm working from public signals."
    elif ai_score == 1:
        ai_line = f"We see early AI signals at {company} (score {ai_score}/3) — exploring or just getting started."
    else:
        ai_line = f"We don't see much public AI signal at {company} yet — that may be intentional."

    # Competitor gap line
    gap_line = ""
    if gaps and percentile < 75:
        gap_list = " and ".join(gaps[:2])
        gap_line = (
            f"\n\nFor context: the top quartile of {sector} companies is actively using {gap_list}. "
            f"{company} sits around the {percentile}th percentile on our AI-maturity scan — "
            f"not a judgment, just a benchmark worth knowing."
        )

    body = f"""Hi {contact_name},

I {funding_line}.

{hiring_line} {ai_line}{gap_line}

The reason I'm reaching out: Tenacious provides dedicated engineering and data teams — typically 3–12 engineers — to B2B tech companies that need to move faster than in-house hiring allows. Our teams operate under our management but deliver directly to your product.

Worth a 30-minute call to see if there's a fit? I can share our current bench availability and a few case studies from similar-stage companies.

{sender_name}
Tenacious Consulting and Outsourcing
[DRAFT — not for external distribution]

---
Reply to this email or use the link below to book directly.
"""
    return body.strip()
