"""Resend email integration: send outbound + parse inbound reply webhook."""

from __future__ import annotations
import os
import json
from datetime import datetime, timezone
from pathlib import Path

import resend
from dotenv import load_dotenv

load_dotenv()

resend.api_key = os.getenv("RESEND_API_KEY", "")
_FROM = os.getenv("RESEND_FROM_EMAIL", "onboarding@resend.dev")
_OUTBOUND_ENABLED = os.getenv("OUTBOUND_ENABLED", "false").lower() == "true"
_SINK = Path(__file__).parents[1] / "data" / "sink.jsonl"


def send(to: str, subject: str, body: str, prospect_id: str = "", metadata: dict | None = None) -> dict:
    """Send an email or route to sink if OUTBOUND_ENABLED=false."""
    payload = {
        "from": _FROM,
        "to": [to],
        "subject": subject,
        "text": body,
        "headers": {"X-Prospect-Id": prospect_id},
        "tags": [{"name": "draft", "value": "true"}],
    }

    if not _OUTBOUND_ENABLED:
        return _write_sink("email_outbound", {**payload, "prospect_id": prospect_id, "metadata": metadata or {}})

    try:
        resp = resend.Emails.send(payload)
        return {"status": "sent", "id": resp.get("id"), "to": to}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def parse_reply_webhook(payload: dict) -> dict:
    """Extract structured data from Resend inbound webhook payload."""
    data = payload.get("data", payload)
    return {
        "from_email": data.get("from") or data.get("sender"),
        "subject": data.get("subject", ""),
        "text": data.get("text", "") or data.get("plain_text", ""),
        "html": data.get("html", ""),
        "received_at": datetime.now(timezone.utc).isoformat(),
        "headers": data.get("headers", {}),
        "prospect_id": (data.get("headers", {}) or {}).get("X-Prospect-Id", ""),
    }


def _write_sink(event_type: str, payload: dict) -> dict:
    _SINK.parent.mkdir(exist_ok=True)
    line = json.dumps({"event": event_type, "ts": datetime.now(timezone.utc).isoformat(), **payload})
    with open(_SINK, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return {"status": "sink", "event": event_type}
