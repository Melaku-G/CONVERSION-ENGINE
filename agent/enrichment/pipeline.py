"""Enrichment pipeline: runs all signal sources and merges into canonical briefs."""

from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime, timezone

_DATA_DIR = Path(__file__).parents[2] / "data"
_BENCH_PATH = Path(__file__).parents[3] / "tenacious_sales_data" / "tenacious_sales_data" / "seed" / "bench_summary.json"

from . import crunchbase, job_posts, layoffs, ai_maturity, competitor_gap


def _load_bench() -> dict:
    try:
        return json.loads(_BENCH_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"stacks": {}}


def run(company_name: str, domain: str = "") -> dict:
    """
    Run full enrichment for a prospect.
    Returns {hiring_signal_brief, competitor_gap_brief}.
    hiring_signal_brief matches schemas/hiring_signal_brief.schema.json.
    """
    ts = datetime.now(timezone.utc).isoformat()
    sources_checked: list[dict] = []

    def _src(name: str, status: str, error: str = "") -> dict:
        rec = {"source": name, "status": status, "fetched_at": ts}
        if error:
            rec["error_message"] = error
        return rec

    # ── 1. Firmographics ─────────────────────────────────────────────────────
    try:
        firm = crunchbase.lookup(company_name=company_name, domain=domain)
        sources_checked.append(_src("crunchbase_odm", "success"))
    except Exception as exc:
        firm = {}
        sources_checked.append(_src("crunchbase_odm", "error", str(exc)))

    # ── 2. Job posts ─────────────────────────────────────────────────────────
    try:
        jobs = job_posts.scrape(domain=domain or firm.get("domain", ""), company_name=company_name)
        if not jobs.get("data_available", True):
            status = "blocked"
            jobs["engineering_velocity"] = "unknown"
        elif jobs.get("open_roles_estimate", 0) > 0:
            status = "success"
        else:
            status = "no_data"
        sources_checked.append(_src("builtin_jobs", status))
        sources_checked.append(_src("wellfound_jobs", "partial"))
    except Exception as exc:
        jobs = {"data_available": False}
        sources_checked.append(_src("builtin_jobs", "error", str(exc)))

    # ── 3. Layoffs ───────────────────────────────────────────────────────────
    try:
        layoff_data = layoffs.check(company_name)
        if not layoff_data.get("data_available", True):
            sources_checked.append(_src("layoffs_fyi", "blocked", layoff_data.get("error")))
        else:
            sources_checked.append(_src("layoffs_fyi", "success"))
    except Exception as exc:
        layoff_data = {"data_available": False}
        sources_checked.append(_src("layoffs_fyi", "error", str(exc)))

    # ── 4. AI maturity ───────────────────────────────────────────────────────
    ai_raw = ai_maturity.score(
        firmographics=firm,
        job_signals=jobs,
        about_text=firm.get("about", ""),
        tech_stack=firm.get("builtwith_tech", ""),
        news_text="",
    )
    sources_checked.append(_src("github_public_org", "no_data"))

    # Convert to canonical justifications array
    ai_justifications = _make_ai_justifications(ai_raw)
    ai_conf_float = {"high": 0.9, "medium": 0.6, "low": 0.3}.get(
        ai_raw.get("confidence", "low"), 0.3
    )

    # ── 5. Buying window signals ─────────────────────────────────────────────
    funding_rounds = firm.get("funding_rounds", [])
    recent_funding = _recent_rounds(funding_rounds, days=180)
    layoff_events = layoff_data.get("events", [])

    fund_ev = _latest_funding_event(recent_funding)
    layoff_ev = _latest_layoff_event(layoff_events)
    lead_ev = _latest_leadership_event(firm.get("leadership_hire", []))

    buying_window_signals = {
        "funding_event": fund_ev,
        "layoff_event": layoff_ev,
        "leadership_change": lead_ev,
    }

    # ── 6. Hiring velocity ───────────────────────────────────────────────────
    open_today = jobs.get("open_roles_estimate", 0)
    if not jobs.get("data_available", True):
        velocity_label = "insufficient_signal"
        hv_conf = 0.0
    else:
        velocity_label = _velocity_label(jobs.get("engineering_velocity", "low"), open_today)
        hv_conf = {"high": 0.85, "medium": 0.55, "low": 0.3}.get(
            jobs.get("confidence", "low"), 0.3
        )
    hiring_velocity = {
        "open_roles_today": open_today,
        "open_roles_60_days_ago": jobs.get("open_roles_60_days_ago", 0),
        "velocity_label": velocity_label,
        "signal_confidence": hv_conf,
        "sources": [s for s in ["builtin", "wellfound", "company_careers_page"]
                    if jobs.get("source") and s in str(jobs.get("source", ""))],
    }
    if not hiring_velocity["sources"]:
        hiring_velocity["sources"] = ["builtin"]

    # ── 7. Tech stack ────────────────────────────────────────────────────────
    tech_stack = _infer_tech_stack(firm, jobs, ai_raw)

    # ── 8. Bench-to-brief match ──────────────────────────────────────────────
    bench = _load_bench()
    b2b = _bench_match(tech_stack, bench)

    # ── 9. Honesty flags ─────────────────────────────────────────────────────
    honesty_flags = _compute_honesty_flags(
        ai_raw, jobs, fund_ev, layoff_ev, b2b, firm
    )

    # ── 10. ICP classification ───────────────────────────────────────────────
    # Capability gap signal: AI score >= 2 AND specific AI/ML roles open (proxy for
    # "repeated specialist role open 60+ days" per seed/icp_definition.md Segment 4)
    ai_adjacent_justifications = [
        j for j in ai_justifications
        if j.get("signal") == "ai_adjacent_open_roles" and j.get("confidence") in ("medium", "high")
    ]
    capability_gap_signal = (
        ai_raw["score"] >= 2
        and len(ai_adjacent_justifications) > 0
        and velocity_label in ("doubled", "tripled_or_more", "increased_modestly")
    )

    # Build a minimal brief to pass to classifier (will be enriched after)
    pre_brief = {
        "buying_window_signals": buying_window_signals,
        "hiring_velocity": hiring_velocity,
        "ai_maturity": {"score": ai_raw["score"], "confidence": ai_conf_float},
        "firmographics": {
            "num_employees": firm.get("num_employees"),
            "region": firm.get("region"),
        },
        "_capability_gap_signal": capability_gap_signal,
    }
    from agent.icp_classifier import classify as _classify
    icp = _classify(pre_brief)

    # ── 11. Assemble canonical hiring_signal_brief ───────────────────────────
    hsb: dict = {
        "prospect_domain": domain or firm.get("domain", ""),
        "prospect_name": firm.get("name") or company_name,
        "generated_at": ts,
        "primary_segment_match": icp.segment_key,
        "segment_confidence": icp.segment_confidence,
        "ai_maturity": {
            "score": ai_raw["score"],
            "confidence": ai_conf_float,
            "justifications": ai_justifications,
        },
        "hiring_velocity": hiring_velocity,
        "buying_window_signals": buying_window_signals,
        "tech_stack": tech_stack,
        "bench_to_brief_match": b2b,
        "data_sources_checked": sources_checked,
        "honesty_flags": honesty_flags,
        # Non-schema extras kept for orchestrator context
        "_capability_gap_signal": capability_gap_signal,
        "_icp_rationale": icp.rationale,
        "_pitch_variant": icp.pitch_variant,
        "_filters_fired": icp.filters_fired,
        "_disqualifiers": icp.disqualifiers_fired,
        "_firmographics": {
            "region": firm.get("region"),
            "country": firm.get("country"),
            "industries": firm.get("industries", []),
            "num_employees": firm.get("num_employees"),
            "founded_date": firm.get("founded_date"),
        },
    }

    # ── 12. Competitor gap brief ─────────────────────────────────────────────
    industries = firm.get("industries", [])
    sector = ""
    if isinstance(industries, list) and industries:
        first = industries[0]
        sector = first.get("value", "") if isinstance(first, dict) else str(first)
    size_band = competitor_gap._employee_band(firm.get("num_employees"))

    cgb = competitor_gap.generate(
        prospect_name=company_name,
        sector=sector,
        size_band=size_band,
        prospect_ai_score=ai_raw["score"],
    )

    _DATA_DIR.mkdir(exist_ok=True)
    (_DATA_DIR / "hiring_signal_brief.json").write_text(
        json.dumps(hsb, indent=2, default=str), encoding="utf-8"
    )
    (_DATA_DIR / "competitor_gap_brief.json").write_text(
        json.dumps(cgb, indent=2, default=str), encoding="utf-8"
    )

    return {"hiring_signal_brief": hsb, "competitor_gap_brief": cgb}


# ── Schema helpers ────────────────────────────────────────────────────────────

def _make_ai_justifications(ai_raw: dict) -> list[dict]:
    """Convert per_signal dict → canonical justifications array."""
    _SIGNAL_MAP = {
        "ai_ml_open_roles": "ai_adjacent_open_roles",
        "ml_leadership_title": "named_ai_ml_leadership",
        "data_ml_tech_stack": "modern_data_ml_stack",
        "exec_ai_commentary": "executive_commentary",
        "github_ml_activity": "github_org_activity",
    }
    result = []
    for internal_key, data in (ai_raw.get("per_signal") or {}).items():
        canonical = _SIGNAL_MAP.get(internal_key, internal_key)
        if canonical not in (
            "ai_adjacent_open_roles", "named_ai_ml_leadership", "github_org_activity",
            "executive_commentary", "modern_data_ml_stack", "strategic_communications"
        ):
            continue
        weight_val = data.get("value", 0)
        weight_str = "high" if weight_val >= 2 else ("medium" if weight_val == 1 else "low")
        result.append({
            "signal": canonical,
            "status": str(data.get("evidence", "no evidence found")),
            "weight": weight_str,
            "confidence": data.get("confidence", "low"),
        })
    return result


def _velocity_label(raw_velocity: str, open_roles: int) -> str:
    mapping = {
        "high": "doubled",
        "moderate": "increased_modestly",
        "low": "flat",
    }
    if open_roles == 0:
        return "insufficient_signal"
    return mapping.get(raw_velocity, "insufficient_signal")


def _latest_funding_event(rounds: list) -> dict:
    if not rounds:
        return {"detected": False}
    r = rounds[0]
    stage_raw = str(r.get("funding_type") or r.get("stage") or "other").lower()
    stage_map = {
        "series_a": "series_a", "series a": "series_a",
        "series_b": "series_b", "series b": "series_b",
        "series_c": "series_c", "series c": "series_c",
        "series_d": "series_d_plus", "seed": "seed",
        "angel": "seed", "pre_seed": "seed",
    }
    stage = stage_map.get(stage_raw, "other")
    amt = r.get("money_raised_usd") or r.get("raised_amount_usd") or 0
    try:
        amt = int(float(str(amt).replace(",", "").replace("$", "")))
    except Exception:
        amt = 0
    return {
        "detected": True,
        "stage": stage,
        "amount_usd": amt,
        "closed_at": str(r.get("announced_on") or r.get("date") or ""),
        "source_url": str(r.get("cb_url") or ""),
    }


def _latest_layoff_event(events: list) -> dict:
    if not events:
        return {"detected": False}
    ev = events[0]
    return {
        "detected": True,
        "date": str(ev.get("date") or ""),
        "headcount_reduction": int(ev.get("num_laid_off") or 0),
        "percentage_cut": float(ev.get("percentage_affected") or 0),
        "source_url": str(ev.get("url") or ""),
    }


def _latest_leadership_event(leadership_hire) -> dict:
    if not leadership_hire:
        return {"detected": False}
    hires = leadership_hire if isinstance(leadership_hire, list) else [leadership_hire]
    cto_roles = [h for h in hires if isinstance(h, dict) and
                 any(kw in str(h.get("title", "")).lower() for kw in ["cto", "vp eng", "vp of eng", "chief tech"])]
    target = cto_roles[0] if cto_roles else hires[0]
    role_title = str(target.get("title", "")).lower()
    if "cto" in role_title or "chief tech" in role_title:
        role_key = "cto"
    elif "vp eng" in role_title or "vp of eng" in role_title:
        role_key = "vp_engineering"
    else:
        role_key = "other"
    return {
        "detected": True,
        "role": role_key,
        "new_leader_name": str(target.get("name") or ""),
        "started_at": str(target.get("started_on") or ""),
        "source_url": str(target.get("cb_url") or ""),
    }


def _infer_tech_stack(firm: dict, jobs: dict, ai_raw: dict) -> list[str]:
    tech: list[str] = []
    builtwith = str(firm.get("builtwith_tech", "") or "")
    for token in builtwith.replace(",", " ").split():
        if len(token) > 2:
            tech.append(token)
    # From job signals
    stack_from_jobs = jobs.get("tech_stack", [])
    if isinstance(stack_from_jobs, list):
        tech.extend(stack_from_jobs)
    # Deduplicate, preserve order
    seen: set[str] = set()
    result: list[str] = []
    for t in tech:
        tl = t.strip()
        if tl and tl.lower() not in seen:
            seen.add(tl.lower())
            result.append(tl)
    return result[:12]


def _bench_match(tech_stack: list[str], bench: dict) -> dict:
    stacks = bench.get("stacks", {})
    tech_lower = [t.lower() for t in tech_stack]
    required: list[str] = []
    gaps: list[str] = []
    for stack_name in stacks:
        if stack_name in tech_lower or any(stack_name in t for t in tech_lower):
            required.append(stack_name)
            if stacks[stack_name].get("available_engineers", 0) == 0:
                gaps.append(stack_name)
    if not required:
        required = ["python"]  # default assumption
    return {
        "required_stacks": required,
        "bench_available": len(gaps) == 0,
        "gaps": gaps,
    }


def _compute_honesty_flags(ai_raw, jobs, fund_ev, layoff_ev, b2b, firm) -> list[str]:
    flags: list[str] = []
    if ai_raw.get("confidence") == "low":
        flags.append("weak_ai_maturity_signal")
    if jobs.get("confidence") == "low" or jobs.get("open_roles_estimate", 0) == 0:
        flags.append("weak_hiring_velocity_signal")
    if fund_ev.get("detected") and layoff_ev.get("detected"):
        flags.append("layoff_overrides_funding")
    if b2b.get("gaps"):
        flags.append("bench_gap_detected")
    if not firm.get("builtwith_tech"):
        flags.append("tech_stack_inferred_not_confirmed")
    return flags


def _recent_rounds(funding_rounds, days: int = 180) -> list:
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
            ds = str(date_str).replace("Z", "+00:00")
            if "T" not in ds:
                ds += "T00:00:00+00:00"
            if datetime.fromisoformat(ds) >= cutoff:
                recent.append(r)
        except Exception:
            pass
    return recent
