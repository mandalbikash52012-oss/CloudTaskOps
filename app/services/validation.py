"""Input validation helpers.

Every value entering the system from an HTTP request is validated here before
it reaches the database layer. Validation failures raise ``ValidationError``
with a field-level ``details`` dictionary for structured API responses.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date
from typing import Any

from ..errors import ValidationError

PRIORITIES = {"low", "medium", "high"}
STATUSES = {"all", "pending", "completed"}
SORTS = {"newest", "oldest", "priority", "title", "due"}
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _clean_text(
    value: Any,
    field: str,
    errors: dict[str, str],
    *,
    max_len: int,
    required: bool = False,
    present: bool = True,
) -> str | None:
    """Trim and length-check a string field, recording any problem in ``errors``."""
    if not present:
        return None
    if value is None:
        if required:
            errors[field] = "This field is required."
        return None
    if not isinstance(value, str):
        errors[field] = "Must be a string."
        return None
    cleaned = value.strip()
    if required and not cleaned:
        errors[field] = "This field is required."
    elif len(cleaned) > max_len:
        errors[field] = f"Must be at most {max_len} characters."
    return cleaned


def _parse_bool(value: Any, field: str, errors: dict[str, str]) -> bool:
    """Accept booleans, 0/1 and common HTML form strings."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalised = value.strip().lower()
        if normalised in {"1", "true", "yes", "on"}:
            return True
        if normalised in {"0", "false", "no", "off", ""}:
            return False
    errors[field] = "Must be a boolean value."
    return False


def _clean_priority(value: Any, errors: dict[str, str]) -> str | None:
    if not isinstance(value, str):
        errors["priority"] = "Must be one of: low, medium, high."
        return None
    priority = value.strip().lower()
    if priority not in PRIORITIES:
        errors["priority"] = "Must be one of: low, medium, high."
        return None
    return priority


def _clean_due_date(value: Any, errors: dict[str, str]) -> str | None:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    if not isinstance(value, str) or not DATE_PATTERN.fullmatch(value.strip()):
        errors["due_date"] = "Must be a date in YYYY-MM-DD format."
        return None
    candidate = value.strip()
    try:
        date.fromisoformat(candidate)
    except ValueError:
        errors["due_date"] = "Must be a valid calendar date in YYYY-MM-DD format."
        return None
    return candidate


def validate_task_payload(payload: Any, *, partial: bool = False) -> dict[str, Any]:
    """Validate and clean a task payload.

    Args:
        payload: A mapping of incoming fields.
        partial: When True (update), missing fields are allowed.

    Raises:
        ValidationError: With per-field details when any value is invalid.
    """
    if not isinstance(payload, Mapping):
        raise ValidationError("Request body must be a JSON object or form mapping.")

    errors: dict[str, str] = {}
    cleaned: dict[str, Any] = {}

    title = _clean_text(
        payload.get("title"),
        "title",
        errors,
        max_len=120,
        required=not partial,
        present="title" in payload or not partial,
    )
    if title is not None:
        cleaned["title"] = title

    description = _clean_text(
        payload.get("description"),
        "description",
        errors,
        max_len=1000,
        present="description" in payload,
    )
    if description is not None:
        cleaned["description"] = description

    if "priority" in payload:
        priority = _clean_priority(payload["priority"], errors)
        if priority is not None:
            cleaned["priority"] = priority

    if "completed" in payload:
        cleaned["completed"] = _parse_bool(payload["completed"], "completed", errors)

    if "due_date" in payload:
        cleaned["due_date"] = _clean_due_date(payload["due_date"], errors)

    if errors:
        raise ValidationError("Please correct the highlighted fields.", details=errors)
    return cleaned


def validate_filters(params: Mapping[str, Any]) -> dict[str, str]:
    """Validate and normalise task list query parameters."""
    errors: dict[str, str] = {}
    search = params.get("q", "")
    if not isinstance(search, str) or len(search) > 120:
        errors["q"] = "Search text must be at most 120 characters."
        search = ""
    else:
        search = search.strip()

    status = str(params.get("status", "all")).strip().lower() or "all"
    if status not in STATUSES:
        errors["status"] = "Must be one of: all, pending, completed."
        status = "all"

    priority = str(params.get("priority", "all")).strip().lower() or "all"
    if priority not in PRIORITIES | {"all"}:
        errors["priority"] = "Must be one of: all, low, medium, high."
        priority = "all"

    sort = str(params.get("sort", "newest")).strip().lower() or "newest"
    if sort not in SORTS:
        errors["sort"] = "Unsupported sort option."
        sort = "newest"

    if errors:
        raise ValidationError("Invalid filter parameters.", details=errors)
    return {"q": search, "status": status, "priority": priority, "sort": sort}
