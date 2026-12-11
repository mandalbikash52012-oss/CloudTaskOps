"""Unit tests for the validation layer."""

from __future__ import annotations

import pytest

from app.errors import ValidationError
from app.services.validation import validate_filters, validate_task_payload


def test_valid_full_payload_is_cleaned():
    result = validate_task_payload(
        {
            "title": "  Trimmed title  ",
            "description": "  Details  ",
            "priority": "HIGH",
            "completed": "yes",
            "due_date": "2026-12-20",
        }
    )
    assert result == {
        "title": "Trimmed title",
        "description": "Details",
        "priority": "high",
        "completed": True,
        "due_date": "2026-12-20",
    }


def test_partial_payload_may_be_empty():
    assert validate_task_payload({}, partial=True) == {}


def test_partial_payload_updates_one_field():
    assert validate_task_payload({"priority": "low"}, partial=True) == {"priority": "low"}


def test_non_mapping_payload_is_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_task_payload("just a string")
    assert "JSON object" in exc.value.message


def test_missing_and_blank_title_are_rejected():
    for payload in ({}, {"title": "   "}, {"title": None}):
        with pytest.raises(ValidationError) as exc:
            validate_task_payload(payload)
        assert "title" in exc.value.details


def test_long_title_is_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_task_payload({"title": "x" * 121})
    assert "title" in exc.value.details


def test_long_description_is_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_task_payload({"title": "OK", "description": "x" * 1001})
    assert "description" in exc.value.details


def test_invalid_priority_is_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_task_payload({"title": "OK", "priority": "critical"})
    assert "priority" in exc.value.details


@pytest.mark.parametrize("bad_date", ["20-12-2026", "2026/12/20", "2026-13-01", "2026-02-30"])
def test_invalid_due_dates_are_rejected(bad_date):
    with pytest.raises(ValidationError) as exc:
        validate_task_payload({"title": "OK", "due_date": bad_date})
    assert "due_date" in exc.value.details


@pytest.mark.parametrize(
    ("value", "expected"),
    [("on", True), ("0", False), (1, True), (0, False), ("false", False), ("YES", True)],
)
def test_boolean_values_are_normalised(value, expected):
    assert validate_task_payload({"title": "OK", "completed": value})["completed"] is expected


def test_invalid_boolean_is_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_task_payload({"title": "OK", "completed": "perhaps"})
    assert "completed" in exc.value.details


def test_empty_due_date_becomes_none():
    assert validate_task_payload({"title": "OK", "due_date": ""})["due_date"] is None


def test_validate_filters_defaults():
    assert validate_filters({}) == {
        "q": "",
        "status": "all",
        "priority": "all",
        "sort": "newest",
    }


def test_validate_filters_normalises_values():
    result = validate_filters(
        {
            "q": "  deploy ",
            "status": "PENDING",
            "priority": "High",
            "sort": "title",
        }
    )
    assert result == {
        "q": "deploy",
        "status": "pending",
        "priority": "high",
        "sort": "title",
    }


def test_invalid_filters_are_rejected():
    with pytest.raises(ValidationError) as exc:
        validate_filters({"status": "bad", "sort": "random"})
    assert "status" in exc.value.details
    assert "sort" in exc.value.details
