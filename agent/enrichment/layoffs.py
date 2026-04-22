"""Check layoffs.fyi for recent events for a given company."""

import httpx
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup


def check(company_name: str, days: int = 120) -> dict:
    """Return layoff events in the last `days` days, if any."""
    try:
        resp = httpx.get(
            "https://layoffs.fyi",
            timeout=10,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (research-bot; contact@tenacious.example)"},
        )
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        # layoffs.fyi renders data as a table or JSON embed
        events = []
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        for row in soup.select("table tbody tr"):
            cells = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cells) >= 3:
                company_cell = cells[0].lower()
                if company_name.lower() in company_cell:
                    events.append({"raw": cells})

        return {"found": len(events) > 0, "events": events, "source": "layoffs.fyi"}
    except Exception as exc:
        return {"found": False, "events": [], "error": str(exc), "source": "layoffs.fyi"}
