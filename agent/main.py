"""
FastAPI application — email webhook, SMS webhook, and /prospect/run endpoint.
Kill-switch: OUTBOUND_ENABLED=false routes all outbound to data/sink.jsonl.
"""

from __future__ import annotations
import os
import math
import json
import asyncio
from concurrent.futures import ThreadPoolExecutor
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from .orchestrator import run_prospect, handle_email_reply
from .sms_handler import parse_inbound as parse_sms
from .hubspot_client import provision_custom_properties

app = FastAPI(title="Tenacious Conversion Engine", version="1.0.0")
_executor = ThreadPoolExecutor(max_workers=4)


def _safe_json(obj):
    """Recursively replace NaN/Inf floats with None for valid JSON serialization."""
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, dict):
        return {k: _safe_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_safe_json(i) for i in obj]
    return obj


# ── Request models ────────────────────────────────────────────────────────────

class ProspectRequest(BaseModel):
    company: str
    contact_email: str
    contact_name: str = "there"
    phone: str = ""
    domain: str = ""
    warm: bool = False


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "name": "Tenacious Conversion Engine",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "endpoints": ["/prospect/run", "/setup/hubspot", "/webhooks/email/reply", "/webhooks/sms/receive"],
    }


@app.get("/health")
def health():
    return {
        "status": "ok",
        "outbound_enabled": os.getenv("OUTBOUND_ENABLED", "false"),
    }


@app.post("/prospect/run")
async def prospect_run(req: ProspectRequest):
    """Kick off the full pipeline for a synthetic prospect."""
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        _executor,
        lambda: run_prospect(
            company_name=req.company,
            contact_email=req.contact_email,
            contact_name=req.contact_name,
            phone=req.phone,
            domain=req.domain,
            warm=req.warm,
        )
    )
    return JSONResponse(content=_safe_json(result))


@app.post("/webhooks/email/reply")
async def email_reply_webhook(request: Request):
    """Resend inbound email webhook."""
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if not payload.get("from") and not payload.get("from_email"):
        return JSONResponse(content={"status": "ignored", "reason": "empty payload"})
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(_executor, lambda: handle_email_reply(payload))
    return JSONResponse(content=_safe_json(result))


@app.post("/webhooks/sms/receive")
async def sms_receive_webhook(request: Request):
    """Africa's Talking inbound SMS webhook."""
    try:
        form = await request.form()
        payload = dict(form)
    except Exception:
        payload = {}
    parsed = parse_sms(payload)
    print(f"[SMS INBOUND] from={parsed.get('from_number')} text={parsed.get('text')}")
    return {"status": "received"}


@app.post("/setup/hubspot")
async def setup_hubspot():
    """Provision HubSpot custom contact properties (safe to run repeatedly)."""
    result = provision_custom_properties()
    return JSONResponse(content=result)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("agent.main:app", host="0.0.0.0", port=8000, reload=True)
