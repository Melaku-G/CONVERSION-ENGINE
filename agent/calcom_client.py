"""Cal.com REST API integration: fetch slots and create discovery call bookings."""

from __future__ import annotations
import os
import httpx
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv

load_dotenv()

_API_KEY = os.getenv("CALCOM_API_KEY", "")
_BASE_URL = os.getenv("CALCOM_BASE_URL", "https://api.cal.com").rstrip("/")
_EVENT_TYPE_ID = os.getenv("CALCOM_EVENT_TYPE_ID", "")


def _headers(version: str = "2024-09-04") -> dict:
    return {
        "Authorization": f"Bearer {_API_KEY}",
        "Content-Type": "application/json",
        "cal-api-version": version,
    }


def get_slots(days_ahead: int = 7) -> list[dict]:
    """Return available booking slots for the configured event type."""
    if not _API_KEY or not _EVENT_TYPE_ID:
        return _mock_slots()

    start = datetime.now(timezone.utc)
    end = start + timedelta(days=days_ahead)

    try:
        resp = httpx.get(
            f"{_BASE_URL}/v2/slots",
            params={
                "eventTypeId": _EVENT_TYPE_ID,
                "start": start.strftime("%Y-%m-%d"),
                "end": end.strftime("%Y-%m-%d"),
            },
            headers=_headers(),
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        slots_raw = data.get("data", {})
        # Flatten: {date: [{time, ...}, ...]} → [{slot_id, start, ...}]
        slots = []
        for date, day_slots in slots_raw.items():
            for slot in day_slots:
                slots.append({"start": slot.get("start"), "date": date})
        return slots[:10]  # top 10
    except Exception as exc:
        return [{"error": str(exc)}]


def create_booking(
    slot_start: str,
    attendee_name: str,
    attendee_email: str,
    notes: str = "",
) -> dict:
    """Book a discovery call slot."""
    if not _API_KEY or not _EVENT_TYPE_ID:
        return _mock_booking(slot_start, attendee_name, attendee_email)

    payload = {
        "eventTypeId": int(_EVENT_TYPE_ID),
        "start": slot_start,
        "attendee": {
            "name": attendee_name,
            "email": attendee_email,
            "timeZone": "UTC",
        },
        "metadata": {"notes": notes, "source": "conversion-engine"},
    }

    try:
        resp = httpx.post(
            f"{_BASE_URL}/v2/bookings",
            json=payload,
            headers=_headers(version="2024-08-13"),
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json().get("data", {})
        return {
            "status": "booked",
            "booking_id": data.get("id") or data.get("uid"),
            "start": slot_start,
            "attendee": attendee_email,
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def _mock_slots() -> list[dict]:
    """Return fake slots when Cal.com is not configured."""
    base = datetime.now(timezone.utc).replace(hour=10, minute=0, second=0, microsecond=0)
    return [
        {"start": (base + timedelta(days=i)).isoformat(), "date": str((base + timedelta(days=i)).date())}
        for i in range(1, 6)
    ]


def _mock_booking(start: str, name: str, email: str) -> dict:
    return {
        "status": "mock_booked",
        "booking_id": "mock-001",
        "start": start,
        "attendee": email,
        "note": "Cal.com not configured — CALCOM_API_KEY and CALCOM_EVENT_TYPE_ID required",
    }
