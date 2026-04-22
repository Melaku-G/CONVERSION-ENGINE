"""Lookup company firmographics from the Crunchbase ODM sample CSV."""

import os
import json
import pandas as pd
from functools import lru_cache
from pathlib import Path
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


def lookup(company_name: str = "", domain: str = "") -> dict:
    """Return firmographic fields for the best-matching company."""
    df = _load_df()

    row = None
    if domain:
        mask = df["website"].fillna("").str.contains(domain.lower(), case=False, na=False)
        matches = df[mask]
        if not matches.empty:
            row = matches.iloc[0]

    if row is None and company_name:
        mask = df["name"].fillna("").str.lower() == company_name.lower()
        matches = df[mask]
        if matches.empty:
            mask = df["name"].fillna("").str.contains(company_name, case=False, na=False)
            matches = df[mask]
        if not matches.empty:
            row = matches.iloc[0]

    if row is None:
        return {}

    def _parse_json_field(val):
        if not val or (isinstance(val, float)):
            return []
        try:
            return json.loads(str(val))
        except Exception:
            return str(val)

    funding_rounds = _parse_json_field(row.get("funding_rounds_list", ""))
    layoff_events = _parse_json_field(row.get("layoff", ""))

    return {
        "name": row.get("name"),
        "domain": row.get("website"),
        "region": row.get("region"),
        "country": row.get("country_code"),
        "industries": _parse_json_field(row.get("industries", "")),
        "num_employees": row.get("num_employees"),
        "operating_status": row.get("operating_status"),
        "founded_date": row.get("founded_date"),
        "about": str(row.get("about", ""))[:300],
        "funding_rounds": funding_rounds,
        "num_investors": row.get("num_investors"),
        "leadership_hire": _parse_json_field(row.get("leadership_hire", "")),
        "layoff_events": layoff_events,
        "num_news": row.get("num_news"),
        "contact_email": row.get("contact_email"),
        "builtwith_tech": str(row.get("builtwith_tech", ""))[:500],
    }
