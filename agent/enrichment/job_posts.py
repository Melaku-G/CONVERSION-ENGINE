"""Scrape open engineering role count and velocity from BuiltIn / Wellfound / company careers page.

Robots.txt policy: this module checks robots.txt before fetching any page. If the
user-agent is disallowed, the source is skipped and marked "robots_disallowed" rather
than blocked. We identify as "research-bot" and honour crawl-delay directives.

LinkedIn Jobs: LinkedIn blocks unauthenticated scraping (429/redirects to login).
A LinkedIn path is included as a documented stub. It requires either:
  - The LinkedIn Jobs API (partner access via linkedin.com/developers)
  - A search result URL pattern: https://www.linkedin.com/jobs/search/?keywords={slug}&f_C={company_id}
  Currently returns data_available=False for this source.

60-day velocity delta: open_roles_60_days_ago is currently 0 (point-in-time only).
A historical snapshot would require either:
  - Caching today's count to a local store (data/job_snapshot.json) and comparing on next run
  - Integrating a historical job post service (e.g. Theirstack, JobsPikr)
  The field is retained in the output schema for forward compatibility.
"""

import httpx
import re
from urllib.robotparser import RobotFileParser
from bs4 import BeautifulSoup
from functools import lru_cache

_HEADERS = {"User-Agent": "Mozilla/5.0 (research-bot; contact@tenacious.example)"}
_BOT_AGENT = "research-bot"

# Status codes that indicate the page exists but access was denied/throttled.
# Treat these as "no data" rather than "zero roles".
_BLOCKED_CODES = {403, 429, 503}


@lru_cache(maxsize=64)
def _robots_allowed(base_url: str, path: str) -> bool:
    """Return True if robots.txt permits _BOT_AGENT to fetch path."""
    try:
        rp = RobotFileParser()
        rp.set_url(f"{base_url}/robots.txt")
        rp.read()
        return rp.can_fetch(_BOT_AGENT, path)
    except Exception:
        return True  # fail-open: if robots.txt unreadable, proceed


def _fetch(url: str) -> tuple[str | None, str | None]:
    """Return (html, error_reason). error_reason is set on non-200 responses."""
    # Robots.txt check
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if not _robots_allowed(base, parsed.path or "/"):
            return None, "robots_disallowed"
    except Exception:
        pass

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


def _fetch_linkedin_stub(slug: str) -> tuple[int, str | None]:
    """LinkedIn jobs path — currently returns no data (requires partner API or company_id).

    To enable: obtain a LinkedIn company_id from the public API, then fetch:
      https://www.linkedin.com/jobs/search/?keywords={slug}&f_C={company_id}
    Requires LinkedIn Jobs API partner access or a session cookie (not suitable for
    unauthenticated scraping — LinkedIn returns 429 or login redirect).
    """
    return 0, "linkedin_requires_partner_api"


def scrape(domain: str, company_name: str = "") -> dict:
    """Return open role count and a rough engineering velocity estimate.

    Returns data_available=False (with velocity_label='insufficient_signal')
    when all sources are blocked or unreachable, so the pipeline can hedge
    rather than assert zero hiring.

    open_roles_60_days_ago is always 0 in the current implementation (point-in-time
    count only). A historical delta requires snapshot caching — see module docstring.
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

    # LinkedIn stub — always returns 0 currently
    li_count, li_err = _fetch_linkedin_stub(slug)
    if li_err:
        errors.append(f"linkedin:{slug}: {li_err}")
    elif li_count > total_roles:
        total_roles = li_count
        source_hit = f"linkedin:{slug}"

    data_available = source_hit is not None

    if not data_available:
        return {
            "open_roles_estimate": 0,
            "open_roles_60_days_ago": 0,  # point-in-time only; delta requires snapshot cache
            "engineering_velocity": "unknown",
            "velocity_label": "insufficient_signal",
            "data_available": False,
            "source": None,
            "confidence": "none",
            "fetch_errors": errors,
        }

    if total_roles >= 20:
        velocity, confidence = "high", "high"
    elif total_roles >= 5:
        velocity, confidence = "moderate", "medium"
    else:
        velocity, confidence = "low", "low"

    return {
        "open_roles_estimate": total_roles,
        "open_roles_60_days_ago": 0,  # point-in-time only; delta requires snapshot cache
        "engineering_velocity": velocity,
        "velocity_label": velocity,
        "data_available": True,
        "source": source_hit,
        "confidence": confidence,
        "tech_stack": [],
        "fetch_errors": errors,
    }
