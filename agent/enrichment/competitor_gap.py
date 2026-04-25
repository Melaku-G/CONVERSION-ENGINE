"""Generate competitor gap brief: top-quartile sector peers vs prospect.

Selection logic:
  1. Load all Crunchbase ODM companies in the same sector (industry string match).
  2. Score each peer's AI maturity using the same 5-signal proxy as ai_maturity.py
     (keyword presence in builtwith_tech + about + full_description).
  3. Rank by AI score descending; take the top-25% cohort (min 5 peers, max 10).
  4. If fewer than 5 peers exist in the sector, annotate the brief with low_peer_count=True
     and use all available peers rather than a quartile cut.
  5. Compute the prospect's percentile position within the full sector distribution.
  6. Extract up to 3 named technology gaps: practices the top-quartile uses that the
     prospect likely doesn't (inferred from score difference), with named public evidence
     (company name + technology keyword found in their ODM record).
"""

from __future__ import annotations
import json
from functools import lru_cache
import pandas as pd
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

_CSV_PATH = os.getenv("CRUNCHBASE_CSV_PATH", "Crunchbase-dataset-samples/crunchbase-companies-information.csv")

# Minimum peers required for a statistically meaningful quartile cut.
# Below this threshold we use all available peers and flag low_peer_count.
_MIN_PEERS_FOR_QUARTILE = 5


@lru_cache(maxsize=1)
def _load_df() -> pd.DataFrame:
    root = Path(__file__).parents[2]
    path = root / _CSV_PATH
    df = pd.read_csv(path, low_memory=False)
    df.columns = [c.strip() for c in df.columns]
    return df


def _extract_industry_label(industries_raw) -> str:
    if not industries_raw or (isinstance(industries_raw, float)):
        return ""
    try:
        items = json.loads(str(industries_raw))
        if isinstance(items, list) and items:
            return str(items[0].get("value", ""))
    except Exception:
        pass
    return str(industries_raw)[:40]


def _employee_band(num_emp) -> str:
    if not num_emp or (isinstance(num_emp, float)):
        return "unknown"
    s = str(num_emp)
    if any(x in s for x in ["1-10", "11-50"]):
        return "small"
    if any(x in s for x in ["51-200", "201-500"]):
        return "mid"
    return "large"


def _extract_tech_names(builtwith_raw) -> str:
    """Parse builtwith_tech JSON array → space-joined technology name string."""
    if not builtwith_raw or (isinstance(builtwith_raw, float)):
        return ""
    try:
        items = json.loads(str(builtwith_raw))
        if isinstance(items, list):
            return " ".join(str(item.get("name", "")) for item in items if isinstance(item, dict)).lower()
    except Exception:
        pass
    return str(builtwith_raw).lower()


def _peer_ai_score(row) -> int:
    """Score a peer's AI maturity 0–3 using the same proxy signals as ai_maturity.py."""
    tech_text = _extract_tech_names(row.get("builtwith_tech", ""))
    prose_text = " ".join([
        str(row.get("about", "")),
        str(row.get("full_description", "")),
    ]).lower()
    text = tech_text + " " + prose_text
    hits = sum(1 for kw in ["pytorch", "tensorflow", "llm", "ai", "machine learning",
                             "openai", "databricks", "sagemaker", "hugging face", "langchain",
                             "tensorflow", "scikit", "keras", "spark", "hadoop"]
               if kw in text)
    if hits >= 4:
        return 3
    if hits >= 2:
        return 2
    if hits >= 1:
        return 1
    return 0


# Named evidence: each practice maps to (display_name, evidence_keywords).
# Keywords are searched in parsed tech names + about text of each peer.
# Ordered from most specific (best signal) to most general (fallback signal).
_PRACTICE_MAP = [
    ("LLM / AI product integration",   ["openai", "anthropic", "llm", "langchain", "hugging face", "gpt", "claude", "gemini"]),
    ("Machine learning platform",       ["mlflow", "kubeflow", "sagemaker", "databricks", "machine learning", "ml platform"]),
    ("Real-time / streaming data",      ["kafka", "flink", "spark", "streaming", "real-time data", "real time"]),
    ("Data analytics & BI stack",       ["tableau", "looker", "power bi", "dbt", "snowflake", "bigquery", "data warehouse"]),
    ("AI-adjacent engineering roles",   ["data scientist", "ml engineer", "ai engineer", "nlp", "computer vision"]),
]


def _find_named_evidence(top_peers: pd.DataFrame, practice_name: str, keywords: list[str]) -> list[str]:
    """Return up to 2 named companies from top_peers that show evidence of this practice."""
    evidence_companies = []
    for _, row in top_peers.iterrows():
        tech_text = _extract_tech_names(row.get("builtwith_tech", ""))
        prose_text = str(row.get("about", "")).lower()
        text = tech_text + " " + prose_text
        if any(kw in text for kw in keywords):
            company_name = str(row.get("name", "")).strip()
            if company_name and company_name not in evidence_companies:
                evidence_companies.append(company_name)
        if len(evidence_companies) >= 2:
            break
    return evidence_companies


def generate(
    prospect_name: str,
    sector: str,
    size_band: str,
    prospect_ai_score: int,
) -> dict:
    """Return competitor_gap_brief.json structure."""
    df = _load_df()

    # Step 1: Find sector peers
    _empty = {
        "prospect": prospect_name, "sector": sector or "unknown",
        "size_band": size_band, "prospect_ai_score": prospect_ai_score,
        "peers_evaluated": 0, "top_quartile_count": 0, "low_peer_count": True,
        "prospect_percentile": 50, "sector_median_ai_score": 0.0,
        "top_quartile_median_ai_score": 0.0, "top_quartile": [],
        "gaps": [], "gap_confidence": "none",
    }

    if not sector:
        return {**_empty, "note": "No sector provided — cannot compute competitor gap"}

    mask = df["industries"].fillna("").str.contains(sector, case=False, na=False)
    peers = df[mask].copy()
    peers = peers[peers["name"].fillna("").str.lower() != prospect_name.lower()]

    if peers.empty:
        return {**_empty, "sector": sector, "note": "No sector peers found in ODM sample"}

    # Step 2: Score each peer using shared AI maturity proxy
    peers = peers.copy()
    peers["_ai_score"] = peers.apply(_peer_ai_score, axis=1)

    # Step 3: Select top-quartile cohort
    low_peer_count = len(peers) < _MIN_PEERS_FOR_QUARTILE
    if low_peer_count:
        # Too few peers for a meaningful quartile — use all of them
        top_peers = peers.copy()
        selection_note = f"Only {len(peers)} sector peers in ODM sample — using all (< {_MIN_PEERS_FOR_QUARTILE} threshold for quartile cut)"
    else:
        top_n = max(_MIN_PEERS_FOR_QUARTILE, len(peers) // 4)
        top_n = min(top_n, 10)  # cap at 10 for readability
        top_peers = peers.nlargest(top_n, "_ai_score")
        selection_note = f"Top {len(top_peers)} of {len(peers)} sector peers by AI score (top-25% cohort, capped at 10)"

    # Step 4: Compute prospect's percentile position in the full sector distribution
    prospect_percentile = int(100 * (peers["_ai_score"] <= prospect_ai_score).mean())
    sector_median = float(peers["_ai_score"].median())
    top_quartile_median = float(top_peers["_ai_score"].median())

    # Step 5: Extract named gaps with public evidence
    # Build a combined text from all top-quartile peers (parsed tech names + about text)
    top_combined_text = " ".join(
        _extract_tech_names(r.get("builtwith_tech", "")) + " " + str(r.get("about", "")).lower()
        for _, r in top_peers.iterrows()
    )
    gaps = []
    for practice_name, keywords in _PRACTICE_MAP:
        # Only report as a gap if top-quartile uses it and prospect score < 3
        if any(kw in top_combined_text for kw in keywords) and prospect_ai_score < 3:
            named_examples = _find_named_evidence(top_peers, practice_name, keywords)
            gaps.append({
                "practice": practice_name,
                "evidence_keywords": [kw for kw in keywords if kw in top_tech],
                "named_peers": named_examples,
                "framing": (
                    f"{len(named_examples)} sector peer(s) ({', '.join(named_examples) if named_examples else 'unnamed'}) "
                    f"show evidence of {practice_name}."
                ),
            })
        if len(gaps) >= 3:
            break

    # Step 6: Assemble top-quartile list
    top_list = []
    for _, row in top_peers.head(10).iterrows():
        top_list.append({
            "name": row.get("name"),
            "ai_score": int(row["_ai_score"]),
            "region": row.get("region"),
            "num_employees": row.get("num_employees"),
        })

    # Fallback: if no specific tech gaps detected, derive distribution-based gaps
    if not gaps and prospect_ai_score < top_quartile_median:
        score_delta = round(top_quartile_median - prospect_ai_score, 1)
        gaps.append({
            "practice": "AI/data maturity gap (score-based)",
            "evidence_keywords": [],
            "named_peers": [str(r.get("name", "")) for _, r in top_peers.head(2).iterrows() if r.get("name")],
            "framing": (
                f"Prospect AI score ({prospect_ai_score}) is {score_delta} points below the "
                f"top-quartile median ({top_quartile_median}) for {sector}. "
                f"Named top-quartile peers: {', '.join([str(r.get('name','')) for _, r in top_peers.head(2).iterrows()])}. "
                f"Specific technology evidence limited by ODM sample size ({len(peers)} peers)."
            ),
            "confidence": "low" if low_peer_count else "medium",
        })

    return {
        "prospect": prospect_name,
        "sector": sector,
        "size_band": size_band,
        "prospect_ai_score": prospect_ai_score,
        "prospect_percentile": prospect_percentile,
        "sector_median_ai_score": sector_median,
        "top_quartile_median_ai_score": top_quartile_median,
        "peers_evaluated": len(peers),
        "top_quartile_count": len(top_peers),
        "low_peer_count": low_peer_count,
        "selection_note": selection_note,
        "top_quartile": top_list,
        "gaps": gaps,
        "gap_confidence": "high" if len([g for g in gaps if g.get("evidence_keywords")]) > 0 else "low",
    }
