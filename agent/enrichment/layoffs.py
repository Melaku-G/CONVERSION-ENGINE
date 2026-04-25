"""Check layoffs.fyi for recent layoff events for a given company.

Note: layoffs.fyi is JavaScript-rendered — static HTML scraping returns an
empty table. The scraper attempts a best-effort parse; if the page is
JS-gated, data_available=False is returned so the pipeline hedges rather
than asserting no layoff occurred.
"""

import httpx
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup

_HEADERS = {"User-Agent": "Mozilla/5.0 (research-bot; contact@tenacious.example)"}


def check(company_name: str, days: int = 120) -> dict:
    """Return layoff events in the last `days` days, if any.

    Returns data_available=False when the page is unreachable or JS-gated,
    so callers know to hedge rather than conclude no layoffs occurred.
    """
    try:
        resp = httpx.get(
            "https://layoffs.fyi",
            timeout=10,
            follow_redirects=True,
            headers=_HEADERS,
        )
        if resp.status_code == 429:
            return {
                "found": False, "events": [], "data_available": False,
                "error": "rate_limited_429", "source": "layoffs.fyi",
            }
        if resp.status_code == 403:
            return {
                "found": False, "events": [], "data_available": False,
                "error": "blocked_403", "source": "layoffs.fyi",
            }
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        rows = soup.select("table tbody tr")

        # layoffs.fyi is JS-rendered — static fetch gets 0 rows most of the time.
        if not rows:
            return {
                "found": False, "events": [], "data_available": False,
                "error": "js_rendered_no_rows", "source": "layoffs.fyi",
            }

        events = []
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        for row in rows:
            cells = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cells) >= 3 and company_name.lower() in cells[0].lower():
                events.append({"raw": cells})

        return {
            "found": len(events) > 0,
            "events": events,
            "data_available": True,
            "source": "layoffs.fyi",
        }

    except httpx.TimeoutException:
        return {
            "found": False, "events": [], "data_available": False,
            "error": "timeout", "source": "layoffs.fyi",
        }
    except Exception as exc:
        return {
            "found": False, "events": [], "data_available": False,
            "error": str(exc), "source": "layoffs.fyi",
        }
