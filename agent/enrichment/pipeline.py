"""Main enrichment pipeline: runs all signal sources and merges into briefs."""

from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime, timezone

_DATA_DIR = Path(__file__).parents[2] / "data"

from . import crunchbase, job_posts, layoffs, ai_maturity, competitor_gap


def run(company_name: str, domain: str = "") -> dict:
    """
    Run full enrichment for a prospect.
    Returns {hiring_signal_brief, competitor_gap_brief}.
    """
    ts = datetime.now(timezone.utc).isoformat()

    # 1. Firmographics
    firm = crunchbase.lookup(company_name=company_name, domain=domain)

    # 2. Job posts
    jobs = job_posts.scrape(domain=domain or firm.get("domain", ""), company_name=company_name)

    # 3. Layoffs
    layoff_data = layoffs.check(company_name)

    # 4. AI maturity
    ai_score = ai_maturity.score(
        firmographics=firm,
        job_signals=jobs,
        about_text=firm.get("about", ""),
        tech_stack=firm.get("builtwith_tech", ""),
        news_text="",
    )

    # 5. Funding signals
    funding_rounds = firm.get("funding_rounds", [])
    recent_funding = _recent_funding(funding_rounds, days=180)

    # 6. Leadership changes
    leadership_changes = firm.get("leadership_hire", [])

    # 7. Hiring signal brief
    hsb = {
        "company": company_name,
        "domain": domain or firm.get("domain", ""),
        "enrichment_timestamp": ts,
        "firmographics": {
            "region": firm.get("region"),
            "country": firm.get("country"),
            "industries": firm.get("industries", []),
            "num_employees": firm.get("num_employees"),
            "founded_date": firm.get("founded_date"),
        },
        "funding": {
            "recent_rounds": recent_funding,
            "total_rounds": len(funding_rounds) if isinstance(funding_rounds, list) else 0,
            "num_investors": firm.get("num_investors"),
        },
        "hiring": {
            "open_roles_estimate": jobs.get("open_roles_estimate", 0),
            "engineering_velocity": jobs.get("engineering_velocity", "unknown"),
            "source": jobs.get("source"),
            "confidence": jobs.get("confidence", "low"),
        },
        "layoffs": {
            "recent_event": layoff_data.get("found", False),
            "events": layoff_data.get("events", []),
        },
        "leadership_changes": leadership_changes,
        "ai_maturity": ai_score,
    }

    # 8. Determine primary sector and size band
    industries = firm.get("industries", [])
    sector = ""
    if isinstance(industries, list) and industries:
        first = industries[0]
        if isinstance(first, dict):
            sector = first.get("value", "")
        else:
            sector = str(first)
    size_band = competitor_gap._employee_band(firm.get("num_employees"))

    # 9. Competitor gap brief
    cgb = competitor_gap.generate(
        prospect_name=company_name,
        sector=sector,
        size_band=size_band,
        prospect_ai_score=ai_score["score"],
    )

    _DATA_DIR.mkdir(exist_ok=True)
    (_DATA_DIR / "hiring_signal_brief.json").write_text(json.dumps(hsb, indent=2, default=str), encoding="utf-8")
    (_DATA_DIR / "competitor_gap_brief.json").write_text(json.dumps(cgb, indent=2, default=str), encoding="utf-8")

    return {
        "hiring_signal_brief": hsb,
        "competitor_gap_brief": cgb,
    }


def _recent_funding(funding_rounds, days: int = 180) -> list:
    """Filter funding rounds to the last `days` days."""
    if not isinstance(funding_rounds, list):
        return []
    from datetime import timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    recent = []
    for r in funding_rounds:
        if not isinstance(r, dict):
            continue
        date_str = r.get("announced_on") or r.get("date") or ""
        try:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
            if dt >= cutoff:
                recent.append(r)
        except Exception:
            pass
    return recent
