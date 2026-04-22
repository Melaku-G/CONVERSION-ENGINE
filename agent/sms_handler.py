"""Africa's Talking SMS integration — used only for warm leads scheduling."""

from __future__ import annotations
import os
import json
from datetime import datetime, timezone
from pathlib import Path

import africastalking
from dotenv import load_dotenv

load_dotenv()

_USERNAME = os.getenv("AT_USERNAME", "sandbox")
_API_KEY = os.getenv("AT_API_KEY", "")
_SENDER = os.getenv("AT_SENDER_ID", "TENACIOUS")
_OUTBOUND_ENABLED = os.getenv("OUTBOUND_ENABLED", "false").lower() == "true"
_SINK = Path(__file__).parents[1] / "data" / "sink.jsonl"

# Initialize SDK
africastalking.initialize(_USERNAME, _API_KEY)
_sms = africastalking.SMS


def send(to: str, message: str, prospect_id: str = "") -> dict:
    """Send SMS to a warm lead or route to sink."""
    if not _OUTBOUND_ENABLED:
        return _write_sink("sms_outbound", {"to": to, "message": message, "prospect_id": prospect_id})

    try:
        resp = _sms.send(message, [to], sender_id=_SENDER)
        recipients = resp.get("SMSMessageData", {}).get("Recipients", [])
        status = recipients[0].get("status") if recipients else "unknown"
        return {"status": status, "to": to, "response": resp}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def parse_inbound(payload: dict) -> dict:
    """Parse Africa's Talking inbound SMS webhook."""
    return {
        "from_number": payload.get("from"),
        "to_number": payload.get("to"),
        "text": payload.get("text", ""),
        "received_at": datetime.now(timezone.utc).isoformat(),
        "link_id": payload.get("linkId"),
    }


def _write_sink(event_type: str, payload: dict) -> dict:
    _SINK.parent.mkdir(exist_ok=True)
    line = json.dumps({"event": event_type, "ts": datetime.now(timezone.utc).isoformat(), **payload})
    with open(_SINK, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return {"status": "sink", "event": event_type}
