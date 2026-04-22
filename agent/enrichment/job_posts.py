"""Scrape open engineering role count and velocity from BuiltIn / Wellfound."""

import httpx
import re
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse


def _fetch(url: str) -> str | None:
    try:
        resp = httpx.get(
            url,
            timeout=12,
            follow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0 (research-bot; contact@tenacious.example)"},
        )
        if resp.status_code == 200:
            return resp.text
    except Exception:
        pass
    return None


def _count_engineering_roles(html: str) -> int:
    """Rough count of engineering / data / AI role postings from HTML."""
    keywords = [
        "engineer", "developer", "data scientist", "ml", "machine learning",
        "platform", "backend", "frontend", "devops", "sre", "ai", "python",
    ]
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True).lower()
    # Count distinct job-like blocks mentioning keywords
    count = sum(len(re.findall(rf"\b{kw}\b", text)) for kw in keywords[:4])
    return min(count, 200)  # cap


def scrape(domain: str, company_name: str = "") -> dict:
    """Return open role count and a rough engineering velocity estimate."""
    slug = (company_name or domain).lower().replace(" ", "-").replace(".", "-")
    sources = [
        f"https://builtin.com/company/{slug}/jobs",
        f"https://wellfound.com/company/{slug}/jobs",
        f"https://{domain}/careers" if domain else None,
        f"https://{domain}/jobs" if domain else None,
    ]

    total_roles = 0
    source_hit = None

    for url in sources:
        if not url:
            continue
        html = _fetch(url)
        if html:
            count = _count_engineering_roles(html)
            if count > total_roles:
                total_roles = count
                source_hit = url

    # Signals: <5 = quiet, 5-20 = moderate, >20 = active
    if total_roles >= 20:
        velocity = "high"
    elif total_roles >= 5:
        velocity = "moderate"
    else:
        velocity = "low"

    return {
        "open_roles_estimate": total_roles,
        "engineering_velocity": velocity,
        "source": source_hit,
        "confidence": "medium" if source_hit else "low",
    }
