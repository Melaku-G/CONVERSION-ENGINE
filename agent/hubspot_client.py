"""HubSpot integration: create/update contacts and log conversation activities."""

from __future__ import annotations
import os
from datetime import datetime, timezone

from hubspot import HubSpot
from hubspot.crm.contacts import SimplePublicObjectInputForCreate, ApiException
from dotenv import load_dotenv

load_dotenv()

_TOKEN = os.getenv("HUBSPOT_ACCESS_TOKEN", "")

_client = HubSpot(access_token=_TOKEN) if _TOKEN else None

_STANDARD_PROPS = {"email", "firstname", "lastname", "company", "website"}

_CUSTOM_PROPS = [
    {"name": "ai_maturity_score",     "label": "AI Maturity Score",      "type": "number",   "fieldType": "number"},
    {"name": "icp_segment",           "label": "ICP Segment",             "type": "string",   "fieldType": "text"},
    {"name": "icp_label",             "label": "ICP Label",               "type": "string",   "fieldType": "text"},
    {"name": "enrichment_timestamp",  "label": "Enrichment Timestamp",    "type": "string",   "fieldType": "text"},
    {"name": "signal_brief_url",      "label": "Signal Brief URL",        "type": "string",   "fieldType": "text"},
    {"name": "engineering_velocity",  "label": "Engineering Velocity",    "type": "string",   "fieldType": "text"},
]


def provision_custom_properties() -> dict:
    """Create missing custom contact properties in HubSpot.

    Safe to run repeatedly — skips properties that already exist.
    Run once during setup or deployment before the first prospect is processed.
    """
    hs = _get_client()
    results = {"created": [], "already_exist": [], "errors": []}
    for prop in _CUSTOM_PROPS:
        try:
            hs.crm.properties.core_api.create(
                object_type="contacts",
                property_create={
                    "name": prop["name"],
                    "label": prop["label"],
                    "type": prop["type"],
                    "fieldType": prop["fieldType"],
                    "groupName": "contactinformation",
                },
            )
            results["created"].append(prop["name"])
        except Exception as exc:
            msg = str(exc)
            if "already exists" in msg.lower() or "409" in msg or "PROPERTY_ALREADY_EXISTS" in msg:
                results["already_exist"].append(prop["name"])
            else:
                results["errors"].append({"property": prop["name"], "error": msg})
    return results


def _get_client() -> HubSpot:
    if not _client:
        raise RuntimeError("HUBSPOT_ACCESS_TOKEN not set")
    return _client


def _upsert(hs: HubSpot, email: str, hs_props: dict) -> dict:
    search_resp = hs.crm.contacts.search_api.do_search({
        "filterGroups": [{"filters": [{"propertyName": "email", "operator": "EQ", "value": email}]}],
        "limit": 1,
    })
    if search_resp.results:
        contact_id = search_resp.results[0].id
        hs.crm.contacts.basic_api.update(contact_id, {"properties": hs_props})
        return {"status": "updated", "id": contact_id}
    else:
        obj = SimplePublicObjectInputForCreate(properties=hs_props)
        new_contact = hs.crm.contacts.basic_api.create(obj)
        return {"status": "created", "id": new_contact.id}


def create_or_update_contact(email: str, props: dict) -> dict:
    """Upsert a HubSpot contact with enrichment properties."""
    hs = _get_client()

    full_props = {
        "email": email,
        "firstname": props.get("first_name", ""),
        "lastname": props.get("last_name", ""),
        "company": props.get("company", ""),
        "website": props.get("domain", ""),
        "ai_maturity_score": str(props.get("ai_maturity_score", "")),
        "icp_segment": str(props.get("icp_segment", "")),
        "icp_label": props.get("icp_label", ""),
        "enrichment_timestamp": props.get("enrichment_timestamp",
                                          datetime.now(timezone.utc).isoformat()),
        "signal_brief_url": props.get("signal_brief_url", ""),
        "engineering_velocity": props.get("engineering_velocity", ""),
    }
    full_props = {k: v for k, v in full_props.items() if v}

    try:
        return _upsert(hs, email, full_props)
    except ApiException as exc:
        body = str(exc)
        # Retry with standard-only props if custom properties aren't provisioned
        if "400" in body and ("PROPERTY_DOESNT_EXIST" in body or "unknown" in body.lower()):
            std_props = {k: v for k, v in full_props.items() if k in _STANDARD_PROPS}
            try:
                result = _upsert(hs, email, std_props)
                result["warning"] = "custom_props_skipped"
                return result
            except ApiException as exc2:
                return {"status": "error", "error": str(exc2)}
        return {"status": "error", "error": body}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def log_activity(contact_id: str, activity_type: str, body: str) -> dict:
    """Log a conversation event (email sent, SMS sent, etc.) to HubSpot."""
    hs = _get_client()
    try:
        note = hs.crm.objects.notes.basic_api.create({
            "properties": {
                "hs_note_body": f"[{activity_type}] {body}",
                "hs_timestamp": str(int(datetime.now(timezone.utc).timestamp() * 1000)),
            }
        })
        hs.crm.objects.notes.associations_api.create(
            note_id=note.id,
            to_object_type="contacts",
            to_object_id=contact_id,
            association_type="note_to_contact",
        )
        return {"status": "logged", "note_id": note.id}
    except Exception as exc:
        return {"status": "error", "error": str(exc)}
