from __future__ import annotations

import pytest

from pmcc.domain.models import EntryValidationError, SchemaField, validate_entry_fields


def test_validate_entry_fields_required_and_choice() -> None:
    schema = (
        SchemaField(field_id="title", type="text", label="Title", required=True),
        SchemaField(field_id="status", type="choice", label="Status", required=True, choices=("Open", "Closed")),
    )

    with pytest.raises(EntryValidationError) as exc:
        validate_entry_fields(schema, {"title": "", "status": "Nope"})

    assert exc.value.errors["title"] == "Required"
    assert exc.value.errors["status"] == "Invalid choice"


def test_validate_entry_fields_date_and_tags() -> None:
    schema = (
        SchemaField(field_id="due_date", type="date", label="Due Date"),
        SchemaField(field_id="tags", type="tags", label="Tags"),
    )
    cleaned = validate_entry_fields(schema, {"due_date": "2025-12-16", "tags": "a, b"})
    assert cleaned["due_date"] == "2025-12-16"
    assert cleaned["tags"] == ["a", "b"]

