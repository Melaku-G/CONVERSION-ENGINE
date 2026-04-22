"""Score AI maturity (0–3) from public signals with per-signal confidence."""

from __future__ import annotations


_SIGNAL_WEIGHTS = {
    "ai_ml_open_roles": 2,       # open AI/ML/LLM job postings
    "ml_leadership_title": 2,    # Chief AI Officer, VP AI, Head of ML in leadership
    "github_ml_activity": 1,     # public ML repos / stars (inferred from tech stack)
    "exec_ai_commentary": 1,     # press mentions of AI strategy
    "data_ml_tech_stack": 1,     # ML/data tooling in builtwith (Spark, Ray, HF, etc.)
    "ai_product_launched": 2,    # publicly announced AI product/feature
}

_ML_ROLE_KEYWORDS = ["machine learning", "ml engineer", "ai engineer", "llm", "data scientist",
                     "nlp", "computer vision", "deep learning", "mlops"]
_ML_TECH_KEYWORDS = ["pytorch", "tensorflow", "hugging face", "ray", "spark", "airflow",
                     "databricks", "sagemaker", "vertex ai", "openai", "anthropic", "langchain"]
_AI_EXEC_KEYWORDS = ["chief ai", "vp ai", "head of ml", "director of ai", "head of data science"]
_AI_COMMENTARY_KEYWORDS = ["ai strategy", "machine learning", "generative ai", "llm", "artificial intelligence"]


def score(
    firmographics: dict,
    job_signals: dict,
    about_text: str = "",
    tech_stack: str = "",
    news_text: str = "",
) -> dict:
    """Return {score, confidence, per_signal} dict."""

    signals: dict[str, dict] = {}

    # 1. AI/ML open roles
    roles_est = job_signals.get("open_roles_estimate", 0)
    velocity = job_signals.get("engineering_velocity", "low")
    about_lower = (about_text or "").lower()
    ai_role_count = sum(1 for kw in _ML_ROLE_KEYWORDS if kw in about_lower)
    signals["ai_ml_open_roles"] = {
        "weight": _SIGNAL_WEIGHTS["ai_ml_open_roles"],
        "value": min(ai_role_count + (1 if velocity == "high" else 0), 2),
        "evidence": f"{ai_role_count} ML-related role keywords; velocity={velocity}",
        "confidence": job_signals.get("confidence", "low"),
    }

    # 2. ML leadership title
    leadership = firmographics.get("leadership_hire", [])
    leadership_text = str(leadership).lower()
    has_ml_exec = any(kw in leadership_text for kw in _AI_EXEC_KEYWORDS)
    signals["ml_leadership_title"] = {
        "weight": _SIGNAL_WEIGHTS["ml_leadership_title"],
        "value": 1 if has_ml_exec else 0,
        "evidence": "leadership_hire field from Crunchbase" if has_ml_exec else "no AI exec found",
        "confidence": "medium",
    }

    # 3. GitHub / tech stack
    tech_lower = (tech_stack or "").lower()
    ml_tech_hits = [kw for kw in _ML_TECH_KEYWORDS if kw in tech_lower]
    signals["data_ml_tech_stack"] = {
        "weight": _SIGNAL_WEIGHTS["data_ml_tech_stack"],
        "value": min(len(ml_tech_hits), 1),
        "evidence": f"Tech stack mentions: {ml_tech_hits[:3]}",
        "confidence": "medium" if ml_tech_hits else "low",
    }

    # 4. Exec AI commentary (news / about)
    all_text = (about_text + " " + news_text).lower()
    ai_commentary = any(kw in all_text for kw in _AI_COMMENTARY_KEYWORDS)
    signals["exec_ai_commentary"] = {
        "weight": _SIGNAL_WEIGHTS["exec_ai_commentary"],
        "value": 1 if ai_commentary else 0,
        "evidence": "AI keywords in about/news text",
        "confidence": "low",  # about text is often boilerplate
    }

    # Compute raw weighted score
    raw = sum(s["weight"] * s["value"] for s in signals.values())
    max_raw = sum(_SIGNAL_WEIGHTS[k] for k in ["ai_ml_open_roles", "ml_leadership_title",
                                                "data_ml_tech_stack", "exec_ai_commentary"])

    # Map to 0–3
    if raw == 0:
        final = 0
    elif raw <= max_raw * 0.25:
        final = 1
    elif raw <= max_raw * 0.60:
        final = 2
    else:
        final = 3

    # Confidence: how many signals have medium/high confidence
    high_conf = sum(1 for s in signals.values() if s["confidence"] in ("medium", "high"))
    if high_conf >= 3:
        confidence = "high"
    elif high_conf >= 1:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "score": final,
        "confidence": confidence,
        "raw_score": raw,
        "max_score": max_raw,
        "per_signal": signals,
    }
