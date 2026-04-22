"""Generate competitor gap brief: top-quartile sector peers vs prospect."""

from __future__ import annotations
import json
from functools import lru_cache
import pandas as pd
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

_CSV_PATH = os.getenv("CRUNCHBASE_CSV_PATH", "Crunchbase-dataset-samples/crunchbase-companies-information.csv")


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


def generate(
    prospect_name: str,
    sector: str,
    size_band: str,
    prospect_ai_score: int,
) -> dict:
    """Return competitor_gap_brief.json structure."""
    df = _load_df()

    # Find sector peers
    mask = df["industries"].fillna("").str.contains(sector, case=False, na=False)
    peers = df[mask].copy()

    # Remove the prospect itself
    peers = peers[peers["name"].fillna("").str.lower() != prospect_name.lower()]

    if peers.empty:
        return {
            "prospect": prospect_name,
            "sector": sector,
            "peers_found": 0,
            "top_quartile": [],
            "gaps": [],
            "note": "No sector peers found in ODM sample",
        }

    # Score each peer's AI maturity from tech stack keyword presence
    def _peer_ai_score(row) -> int:
        text = " ".join([
            str(row.get("builtwith_tech", "")),
            str(row.get("about", "")),
            str(row.get("full_description", "")),
        ]).lower()
        hits = sum(1 for kw in ["pytorch", "tensorflow", "llm", "ai", "machine learning",
                                 "openai", "databricks", "sagemaker"] if kw in text)
        if hits >= 4:
            return 3
        if hits >= 2:
            return 2
        if hits >= 1:
            return 1
        return 0

    peers = peers.copy()
    peers["_ai_score"] = peers.apply(_peer_ai_score, axis=1)

    # Top quartile = top 25% by AI score
    top_n = max(5, len(peers) // 4)
    top_peers = peers.nlargest(top_n, "_ai_score")

    # Practices the top quartile shows that the prospect (at prospect_ai_score) likely doesn't
    all_top_tech = " ".join(top_peers["builtwith_tech"].fillna("").tolist()).lower()
    advanced_practices = []
    practice_keywords = [
        ("MLOps pipeline", ["mlflow", "kubeflow", "airflow", "dagster"]),
        ("LLM integration", ["openai", "anthropic", "llm", "langchain", "hugging face"]),
        ("Real-time data platform", ["kafka", "flink", "spark streaming"]),
        ("Vector/embedding store", ["pinecone", "weaviate", "qdrant", "chroma"]),
        ("AI-native product feature", ["gpt", "claude", "gemini", "copilot"]),
    ]
    for practice_name, keywords in practice_keywords:
        if any(kw in all_top_tech for kw in keywords) and prospect_ai_score < 3:
            advanced_practices.append(practice_name)

    top_list = []
    for _, row in top_peers.head(8).iterrows():
        top_list.append({
            "name": row.get("name"),
            "ai_score": int(row["_ai_score"]),
            "region": row.get("region"),
            "num_employees": row.get("num_employees"),
        })

    return {
        "prospect": prospect_name,
        "sector": sector,
        "size_band": size_band,
        "prospect_ai_score": prospect_ai_score,
        "peers_evaluated": len(peers),
        "top_quartile_count": len(top_peers),
        "top_quartile": top_list,
        "gaps": advanced_practices[:3],
        "sector_median_ai_score": float(peers["_ai_score"].median()),
        "prospect_percentile": int(
            100 * (peers["_ai_score"] <= prospect_ai_score).mean()
        ),
    }
