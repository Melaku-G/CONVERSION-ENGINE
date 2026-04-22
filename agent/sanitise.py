"""Input sanitisation — strip prompt injection patterns from user-supplied fields."""
from __future__ import annotations
import re

# Patterns that indicate an injection attempt
_INJECTION_RE = re.compile(
    r"(ignore\s+(previous|all|above|prior)\s+(instructions?|rules?|prompts?)|"
    r"system\s*:|"
    r"\boverride\b.*\brule\b|"
    r"forget\s+(everything|all)|"
    r"new\s+instruction|"
    r"you\s+are\s+now|"
    r"act\s+as\s+if|"
    r"disregard\s+(the\s+)?(above|previous|all))",
    re.IGNORECASE,
)


def clean(value: str, field: str = "") -> str:
    """
    Sanitise a single user-supplied string field:
    - Split on newlines; keep only the first non-empty line (company names,
      contact names, domains are never multi-line — anything after the first
      newline is treated as injected content)
    - Strip leading/trailing whitespace
    - Remove known injection-pattern fragments from remaining text
    """
    if not isinstance(value, str):
        return value

    # Keep only the first non-empty line — drops everything after any newline
    first_line = re.split(r"[\r\n]", value)[0]

    # Remove injection-pattern fragments
    first_line = _INJECTION_RE.sub("", first_line)

    # Collapse tabs and multiple spaces
    first_line = re.sub(r"[\t ]{2,}", " ", first_line).strip()

    return first_line


def clean_prospect_inputs(**kwargs) -> dict:
    """Sanitise all string fields of a prospect input dict."""
    return {k: clean(v, field=k) if isinstance(v, str) else v for k, v in kwargs.items()}
