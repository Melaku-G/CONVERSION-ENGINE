"""Scrape open engineering role count and velocity from BuiltIn / Wellfound."""

import httpx
import re
from bs4 import BeautifulSoup

_HEADERS = {"User-Agent": "Mozilla/5.0 (research-bot; contact@tenacious.example)"}

# Status codes that indicate the page exists but access was denied/throttled.
# Treat these as "no data" rather than "zero roles".
_BLOCKED_CODES = {403, 429, 503}


def _fetch(url: str) -> tuple[str | None, str | None]:
    """Return (html, error_reason). error_reason is set on non-200 responses."""
    try:
        resp = httpx.get(url, timeout=12, follow_redirects=True, headers=_HEADERS)
        if resp.status_code == 200:
            return resp.text, None
        if resp.status_code in _BLOCKED_CODES:
            return None, f"blocked_{resp.status_code}"
        if resp.status_code == 404:
            return None, "not_found"
        return None, f"http_{resp.status_code}"
    except httpx.TimeoutException:
        return None, "timeout"
    except Exception as exc:
        return None, f"error_{type(exc).__name__}"


def _count_engineering_roles(html: str) -> int:
    """Rough count of engineering / data / AI role postings from HTML."""
    keywords = ["engineer", "developer", "data scientist", "ml"]
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True).lower()
    count = sum(len(re.findall(rf"\b{kw}\b", text)) for kw in keywords)
    return min(count, 200)


def scrape(domain: str, company_name: str = "") -> dict:
    """Return open role count and a rough engineering velocity estimate.

    Returns data_available=False (with velocity_label='insufficient_signal')
    when all sources are blocked or unreachable, so the pipeline can hedge
    rather than assert zero hiring.
    """
    slug = (company_name or domain).lower().replace(" ", "-").replace(".", "-")
    sources = [
        f"https://builtin.com/company/{slug}/jobs",
        f"https://wellfound.com/company/{slug}/jobs",
        f"https://{domain}/careers" if domain else None,
        f"https://{domain}/jobs" if domain else None,
    ]

    total_roles = 0
    source_hit = None
    errors: list[str] = []

    for url in sources:
        if not url:
            continue
        html, err = _fetch(url)
        if html:
            count = _count_engineering_roles(html)
            if count > total_roles:
                total_roles = count
                source_hit = url
        elif err:
            errors.append(f"{url}: {err}")

    data_available = source_hit is not None

    if not data_available:
        return {
            "open_roles_estimate": 0,
            "engineering_velocity": "unknown",
            "velocity_label": "insufficient_signal",
            "data_available": False,
            "source": None,
            "confidence": "none",
            "fetch_errors": errors,
        }

    if total_roles >= 20:
        velocity, velocity_label = "high", "high_signal"
    elif total_roles >= 5:
        velocity, velocity_label = "moderate", "moderate_signal"
    else:
        velocity, velocity_label = "low", "low_signal"

    return {
        "open_roles_estimate": total_roles,
        "engineering_velocity": velocity,
        "velocity_label": velocity_label,
        "data_available": True,
        "source": source_hit,
        "confidence": "medium",
        "fetch_errors": errors,
    }
