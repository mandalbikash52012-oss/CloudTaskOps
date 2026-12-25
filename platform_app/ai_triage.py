"""Optional Gemini-powered incident triage with a deterministic offline fallback.

No external network call is made unless ``GEMINI_API_KEY`` is configured. The
fallback is intentionally deterministic so tests, offline development and the
public read-only demo always produce useful output with zero external calls.
"""

from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.request
from typing import Any

from flask import current_app, has_app_context

FALLBACK_LABEL = "Offline Demo Mode (no API key configured)"
VALID_SEVERITIES = ("low", "medium", "high", "critical")
GEMINI_TIMEOUT_SECONDS = 10
SEVERITY_MAP = {
    "sev1": "critical",
    "sev2": "high",
    "sev3": "medium",
    "sev4": "low",
    "critical": "critical",
    "high": "high",
    "medium": "medium",
    "low": "low",
}


def _normalise_severity(value: str | None) -> str | None:
    if not value:
        return None
    return SEVERITY_MAP.get(value.strip().lower())


def _heuristic_severity(title: str, description: str, severity: str | None) -> str:
    """Classify severity from explicit metadata or deterministic keywords."""
    explicit = _normalise_severity(severity)
    if explicit:
        return explicit
    text = f"{title} {description}".lower()
    if any(
        term in text
        for term in ("outage", "down", "data loss", "breach", "security incident", "critical")
    ):
        return "critical"
    if any(
        term in text
        for term in ("failed", "failure", "error", "500", "timeout", "unavailable", "latency")
    ):
        return "high"
    if any(term in text for term in ("slow", "degraded", "warning", "delay", "intermittent")):
        return "medium"
    return "low"


def _heuristic_steps(suggested_severity: str, text: str) -> list[str]:
    """Return three concise, generic SRE triage steps."""
    steps = [
        "Confirm affected service health with /health and recent check results.",
        "Review recent deployments, configuration changes and structured error logs.",
    ]
    if suggested_severity in {"critical", "high"}:
        steps.append(
            "Assign an owner, open an incident timeline and communicate impact to stakeholders."
        )
    else:
        steps.append(
            "Monitor the issue for recurrence and document findings in the incident notes."
        )
    if "security" in text or "breach" in text:
        steps[2] = "Escalate to the security owner and preserve logs before making further changes."
    return steps


def _fallback(
    title: str,
    description: str,
    severity: str | None = None,
    reason: str | None = None,
) -> dict[str, Any]:
    """Build the deterministic, clearly labelled offline triage summary."""
    suggested = _heuristic_severity(title, description, severity)
    steps = _heuristic_steps(suggested, f"{title} {description}".lower())
    # Collapse whitespace and drop periods so the summary is always 2 sentences.
    safe_title = " ".join((title[:120] or "Untitled incident").split()).replace(".", "")
    summary = (
        f"'{safe_title}' is assessed as {suggested} severity from the available incident details. "
        "Review the affected service, recent changes and the checklist below to confirm "
        "impact and restore normal operation."
    )
    result: dict[str, Any] = {
        "summary": summary,
        "suggested_severity": suggested,
        "troubleshooting_steps": steps,
        "source": "fallback",
        "label": FALLBACK_LABEL,
    }
    if reason:
        result["fallback_reason"] = reason
    return result


def _extract_gemini_json(payload: dict[str, Any]) -> dict[str, Any]:
    """Parse the JSON object from a Gemini generateContent response."""
    candidates = payload.get("candidates") or []
    if not candidates:
        raise ValueError("No Gemini candidates returned")
    parts = (candidates[0].get("content") or {}).get("parts") or []
    if not parts:
        raise ValueError("No Gemini content parts returned")
    text = str(parts[0].get("text") or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        text = "\n".join(line for line in lines[1:] if not line.startswith("```")).strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Gemini response was not a JSON object")

    summary = str(data.get("summary") or "").strip()
    severity = _normalise_severity(str(data.get("suggested_severity") or ""))
    raw_steps = data.get("troubleshooting_steps")
    steps = (
        [str(step).strip() for step in raw_steps if str(step).strip()][:3]
        if isinstance(raw_steps, list)
        else []
    )
    if not summary or severity not in VALID_SEVERITIES or len(steps) != 3:
        raise ValueError("Gemini response did not match the required triage schema")
    return {
        "summary": summary[:600],
        "suggested_severity": severity,
        "troubleshooting_steps": steps,
        "source": "gemini",
        "label": "Gemini AI (live analysis)",
    }


def _call_gemini(
    title: str,
    description: str,
    severity: str | None,
    api_key: str,
    model: str,
) -> dict[str, Any]:
    """Call the Gemini REST API using only the Python standard library."""
    prompt = (
        "You are a calm, precise SRE triage assistant. Return ONLY a JSON object with keys: "
        "summary (exactly two plain-English sentences), suggested_severity "
        "(one of low, medium, high, critical), and troubleshooting_steps "
        "(a list of exactly 3 concise, actionable steps). Do not invent metrics or outages.\n"
        f"Incident title: {title}\n"
        f"Incident description: {description or '(none)'}\n"
        f"Reported severity: {severity or '(not specified)'}"
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    # The API key is sent in a header, never in the URL or application logs.
    with urllib.request.urlopen(request, timeout=GEMINI_TIMEOUT_SECONDS) as response:
        payload = json.load(response)
    return _extract_gemini_json(payload)


def analyze_incident(title: str, description: str, severity: str | None = None) -> dict[str, Any]:
    """Analyse an incident and return a structured triage summary.

    Returns a deterministic offline-heuristic summary when ``GEMINI_API_KEY``
    is unset or when the Gemini call fails for any reason.
    """
    clean_title = (title or "").strip()[:200]
    clean_description = (description or "").strip()[:4000]
    clean_severity = _normalise_severity(severity)

    api_key = None
    model = "gemini-2.5-flash"
    if has_app_context():
        api_key = current_app.config.get("GEMINI_API_KEY")
        model = current_app.config.get("GEMINI_MODEL", model)
        # The public read-only demo must never spend API quota or call out.
        if current_app.config.get("PUBLIC_DEMO", False):
            api_key = None
    else:
        api_key = os.getenv("GEMINI_API_KEY") or None
        model = os.getenv("GEMINI_MODEL", model)

    if not api_key:
        return _fallback(clean_title, clean_description, clean_severity)

    try:
        return _call_gemini(clean_title, clean_description, clean_severity, api_key, model)
    except (
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
    ) as exc:
        # Log only the exception type; never the key, prompt or response body.
        if has_app_context():
            current_app.logger.warning(
                "ai_triage_fallback", extra={"error_type": type(exc).__name__}
            )
        return _fallback(clean_title, clean_description, clean_severity, type(exc).__name__)
