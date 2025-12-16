from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from pmcc.domain.models import Entry, Project, SchemaField, Tool


@dataclass(frozen=True, slots=True)
class SortSpec:
    field_id: str
    direction: str = "asc"  # "asc" or "desc"


def sort_entries(entries: list[Entry], sort: SortSpec | None) -> list[Entry]:
    if sort is None:
        return list(entries)

    reverse = sort.direction.lower() == "desc"

    def key(entry: Entry) -> tuple[int, Any]:
        value = entry.fields.get(sort.field_id)
        if value is None:
            return (1, "")
        if isinstance(value, str):
            # Date / datetime strings sort by parsed value when possible.
            try:
                if len(value) == 10 and value[4] == "-" and value[7] == "-":
                    return (0, date.fromisoformat(value))
                return (0, datetime.fromisoformat(value))
            except ValueError:
                return (0, value.lower())
        if isinstance(value, (int, float, bool)):
            return (0, value)
        if isinstance(value, list):
            return (0, ",".join(str(v) for v in value).lower())
        return (0, str(value).lower())

    return sorted(entries, key=key, reverse=reverse)


@dataclass(frozen=True, slots=True)
class FilterSpec:
    field_id: str
    op: str
    value: str


@dataclass(frozen=True, slots=True)
class SearchResult:
    tool_id: str
    tool_name: str
    entry_id: str
    summary: str


def search_project(
    project: Project,
    query: str,
    *,
    scope_tool_id: str | None = None,
    filter_spec: FilterSpec | None = None,
    ignore_missing_filter_field: bool = False,
) -> list[SearchResult]:
    query = query.strip().lower()
    if not query and filter_spec is None:
        return []

    results: list[SearchResult] = []
    tools = [t for t in project.tools if scope_tool_id is None or t.tool_id == scope_tool_id]
    for tool in tools:
        schema_by_id = {f.field_id: f for f in tool.schema_fields}
        for entry in tool.entries:
            if filter_spec and not _entry_matches_filter(
                entry, schema_by_id, filter_spec, ignore_missing_filter_field=ignore_missing_filter_field
            ):
                continue
            if query and not _entry_matches_query(entry, query):
                continue
            results.append(
                SearchResult(
                    tool_id=tool.tool_id,
                    tool_name=tool.name,
                    entry_id=entry.entry_id,
                    summary=_entry_summary(entry, schema_by_id),
                )
            )
    return results


def filter_tool_entries(
    tool: Tool,
    filter_spec: FilterSpec | None,
    *,
    ignore_missing_filter_field: bool = False,
) -> list[Entry]:
    if filter_spec is None:
        return list(tool.entries)
    schema_by_id = {f.field_id: f for f in tool.schema_fields}
    return [
        entry
        for entry in tool.entries
        if _entry_matches_filter(
            entry, schema_by_id, filter_spec, ignore_missing_filter_field=ignore_missing_filter_field
        )
    ]


def _entry_matches_query(entry: Entry, query: str) -> bool:
    for value in entry.fields.values():
        if isinstance(value, str) and query in value.lower():
            return True
        if isinstance(value, list) and any(isinstance(v, str) and query in v.lower() for v in value):
            return True
        if isinstance(value, (int, float, bool)) and query in str(value).lower():
            return True
    return False


def _entry_summary(entry: Entry, schema_by_id: dict[str, SchemaField]) -> str:
    if "title" in entry.fields:
        return str(entry.fields.get("title", ""))
    for field in schema_by_id.values():
        if field.type == "text" and field.field_id in entry.fields:
            return str(entry.fields.get(field.field_id, ""))
    return str(entry.fields)


def _entry_matches_filter(
    entry: Entry,
    schema_by_id: dict[str, SchemaField],
    spec: FilterSpec,
    *,
    ignore_missing_filter_field: bool,
) -> bool:
    field = schema_by_id.get(spec.field_id)
    if field is None:
        return ignore_missing_filter_field

    raw_value = entry.fields.get(spec.field_id)
    op = spec.op.strip().lower()
    value = spec.value.strip()

    if raw_value is None:
        return False

    if field.type == "text":
        if not isinstance(raw_value, str):
            return False
        if op == "contains":
            return value.lower() in raw_value.lower()
        if op == "equals":
            return raw_value.lower() == value.lower()
        return False

    if field.type == "choice":
        if not isinstance(raw_value, str):
            return False
        if op == "equals":
            return raw_value.lower() == value.lower()
        return False

    if field.type == "bool":
        if not isinstance(raw_value, bool):
            return False
        if op in {"is", "equals"}:
            desired = value.lower() in {"1", "true", "yes", "y", "on"}
            return raw_value is desired
        return False

    if field.type in {"date", "datetime"}:
        if not isinstance(raw_value, str):
            return False
        try:
            raw_dt = datetime.fromisoformat(raw_value) if field.type == "datetime" else date.fromisoformat(raw_value)
            target_dt = datetime.fromisoformat(value) if field.type == "datetime" else date.fromisoformat(value)
        except ValueError:
            return False
        if op == "before":
            return raw_dt < target_dt
        if op == "after":
            return raw_dt > target_dt
        if op == "on":
            return raw_dt == target_dt
        return False

    if field.type == "tags":
        if not isinstance(raw_value, list) or not all(isinstance(t, str) for t in raw_value):
            return False
        if op == "contains":
            return value.lower() in {t.lower() for t in raw_value}
        return False

    if field.type in {"int", "float"}:
        if not isinstance(raw_value, (int, float)) or isinstance(raw_value, bool):
            return False
        try:
            target = float(value) if field.type == "float" else int(value)
        except ValueError:
            return False
        left = float(raw_value)
        right = float(target)
        if op == "<":
            return left < right
        if op == "<=":
            return left <= right
        if op in {"=", "==", "equals"}:
            return left == right
        if op == ">=":
            return left >= right
        if op == ">":
            return left > right
        return False

    return False
