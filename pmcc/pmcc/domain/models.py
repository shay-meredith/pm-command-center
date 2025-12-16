from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class SchemaField:
    field_id: str
    type: str
    label: str
    required: bool = False
    choices: tuple[str, ...] | None = None


@dataclass(slots=True)
class Entry:
    entry_id: str
    created_at: datetime
    updated_at: datetime
    fields: dict[str, Any]
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class Tool:
    tool_id: str
    template_id: str
    name: str
    schema_fields: tuple[SchemaField, ...]
    entries: list[Entry] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def field_ids(self) -> set[str]:
        return {f.field_id for f in self.schema_fields}


@dataclass(slots=True)
class Project:
    project_id: str
    name: str
    created_at: datetime
    updated_at: datetime
    tools: list[Tool] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def tool_ids(self) -> list[str]:
        return [t.tool_id for t in self.tools]


class EntryValidationError(ValueError):
    def __init__(self, errors: dict[str, str]) -> None:
        super().__init__("Entry validation failed")
        self.errors = errors


def validate_entry_fields(schema_fields: tuple[SchemaField, ...], fields: dict[str, Any]) -> dict[str, Any]:
    errors: dict[str, str] = {}
    cleaned: dict[str, Any] = {}
    schema_by_id = {f.field_id: f for f in schema_fields}

    for field_id, schema_field in schema_by_id.items():
        value = fields.get(field_id)
        if value is None or value == "":
            if schema_field.required:
                errors[field_id] = "Required"
            continue

        field_type = schema_field.type
        if field_type == "text":
            if not isinstance(value, str):
                errors[field_id] = "Must be a string"
            else:
                cleaned[field_id] = value
        elif field_type == "choice":
            if not isinstance(value, str):
                errors[field_id] = "Must be a string"
            elif schema_field.choices and value not in schema_field.choices:
                errors[field_id] = "Invalid choice"
            else:
                cleaned[field_id] = value
        elif field_type == "bool":
            if not isinstance(value, bool):
                errors[field_id] = "Must be true/false"
            else:
                cleaned[field_id] = value
        elif field_type == "date":
            if isinstance(value, date) and not isinstance(value, datetime):
                cleaned[field_id] = value.isoformat()
            elif isinstance(value, str):
                try:
                    date.fromisoformat(value)
                except ValueError:
                    errors[field_id] = "Must be YYYY-MM-DD"
                else:
                    cleaned[field_id] = value
            else:
                errors[field_id] = "Must be YYYY-MM-DD"
        elif field_type == "datetime":
            if isinstance(value, datetime):
                cleaned[field_id] = value.isoformat()
            elif isinstance(value, str):
                try:
                    datetime.fromisoformat(value)
                except ValueError:
                    errors[field_id] = "Must be ISO 8601 datetime"
                else:
                    cleaned[field_id] = value
            else:
                errors[field_id] = "Must be ISO 8601 datetime"
        elif field_type == "tags":
            if isinstance(value, str):
                tags = [t.strip() for t in value.split(",") if t.strip()]
                cleaned[field_id] = tags
            elif isinstance(value, list) and all(isinstance(t, str) and t.strip() for t in value):
                cleaned[field_id] = list(value)
            else:
                errors[field_id] = "Must be a list of strings"
        elif field_type == "int":
            if isinstance(value, bool) or not isinstance(value, int):
                errors[field_id] = "Must be an integer"
            else:
                cleaned[field_id] = value
        elif field_type == "float":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors[field_id] = "Must be a number"
            else:
                cleaned[field_id] = float(value)
        else:
            errors[field_id] = f"Unknown field type '{field_type}'"

    if errors:
        raise EntryValidationError(errors)
    return cleaned

