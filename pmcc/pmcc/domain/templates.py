from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from pmcc.domain.models import SchemaField
from pmcc.domain.query import SortSpec


class TemplateValidationError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Template:
    template_id: str
    name: str
    fields: tuple[SchemaField, ...]
    hub_columns: tuple[str, ...]
    detail_columns: tuple[str, ...]
    default_sort: SortSpec | None = None


def default_templates_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "templates"


def _require_str(obj: dict[str, Any], key: str) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TemplateValidationError(f"Template key '{key}' must be a non-empty string")
    return value


def _require_list(obj: dict[str, Any], key: str) -> list[Any]:
    value = obj.get(key)
    if not isinstance(value, list) or not value:
        raise TemplateValidationError(f"Template key '{key}' must be a non-empty list")
    return value


def validate_template(data: dict[str, Any]) -> Template:
    template_id = _require_str(data, "template_id")
    name = _require_str(data, "name")

    schema = data.get("schema")
    if not isinstance(schema, dict):
        raise TemplateValidationError("Template key 'schema' must be an object")

    raw_fields = _require_list(schema, "fields")
    fields: list[SchemaField] = []
    seen_ids: set[str] = set()
    for idx, raw_field in enumerate(raw_fields):
        if not isinstance(raw_field, dict):
            raise TemplateValidationError(f"schema.fields[{idx}] must be an object")
        field_id = _require_str(raw_field, "field_id")
        if field_id in seen_ids:
            raise TemplateValidationError(f"Duplicate field_id: {field_id}")
        seen_ids.add(field_id)
        field_type = _require_str(raw_field, "type")
        label = _require_str(raw_field, "label")
        required = bool(raw_field.get("required", False))
        choices = raw_field.get("choices")
        if field_type == "choice":
            if not isinstance(choices, list) or not all(isinstance(c, str) and c for c in choices):
                raise TemplateValidationError(f"Field '{field_id}' type choice requires non-empty choices")
            choices_tuple: tuple[str, ...] | None = tuple(choices)
        else:
            if choices is not None:
                raise TemplateValidationError(f"Field '{field_id}' may not set choices unless type is choice")
            choices_tuple = None
        fields.append(
            SchemaField(
                field_id=field_id,
                type=field_type,
                label=label,
                required=required,
                choices=choices_tuple,
            )
        )

    hub_columns = tuple(data.get("hub_columns") or [fields[0].field_id])
    detail_columns = tuple(data.get("detail_columns") or [f.field_id for f in fields[: min(len(fields), 4)]])

    for col in list(hub_columns) + list(detail_columns):
        if col not in seen_ids:
            raise TemplateValidationError(f"Unknown column field_id '{col}' in hub/detail columns")

    default_sort = data.get("default_sort")
    sort_spec: SortSpec | None = None
    if default_sort is not None:
        if not isinstance(default_sort, dict):
            raise TemplateValidationError("default_sort must be an object")
        sort_field_id = _require_str(default_sort, "field_id")
        direction = str(default_sort.get("direction", "asc")).lower()
        if direction not in {"asc", "desc"}:
            raise TemplateValidationError("default_sort.direction must be 'asc' or 'desc'")
        if sort_field_id not in seen_ids:
            raise TemplateValidationError(f"default_sort.field_id '{sort_field_id}' is not a schema field")
        sort_spec = SortSpec(field_id=sort_field_id, direction=direction)

    return Template(
        template_id=template_id,
        name=name,
        fields=tuple(fields),
        hub_columns=hub_columns,
        detail_columns=detail_columns,
        default_sort=sort_spec,
    )


@dataclass(slots=True)
class TemplateRegistry:
    templates: dict[str, Template]

    @classmethod
    def load_from_dir(cls, templates_dir: Path) -> "TemplateRegistry":
        templates: dict[str, Template] = {}
        for path in sorted(templates_dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise TemplateValidationError(f"Template file {path} must contain an object")
            template = validate_template(data)
            if template.template_id in templates:
                raise TemplateValidationError(f"Duplicate template_id: {template.template_id}")
            templates[template.template_id] = template
        if not templates:
            raise TemplateValidationError(f"No templates found in {templates_dir}")
        return cls(templates=templates)

    def list_templates(self) -> Iterable[Template]:
        return self.templates.values()

    def get(self, template_id: str) -> Template:
        return self.templates[template_id]
