from __future__ import annotations

from datetime import datetime, timezone

from pmcc.domain.models import Entry, Project, SchemaField, Tool
from pmcc.domain.query import FilterSpec, search_project


def _project() -> Project:
    base = datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc)
    tool = Tool(
        tool_id="t1",
        template_id="raid_log",
        name="RAID",
        schema_fields=(
            SchemaField(field_id="title", type="text", label="Title", required=True),
            SchemaField(field_id="status", type="choice", label="Status", required=True, choices=("Open", "Closed")),
            SchemaField(field_id="tags", type="tags", label="Tags"),
            SchemaField(field_id="due_date", type="date", label="Due Date"),
        ),
        entries=[
            Entry(entry_id="e1", created_at=base, updated_at=base, fields={"title": "Vendor delay", "status": "Open", "tags": ["alpha"], "due_date": "2025-12-20"}),
            Entry(entry_id="e2", created_at=base, updated_at=base, fields={"title": "All good", "status": "Closed", "tags": ["beta"], "due_date": "2025-12-10"}),
        ],
    )
    return Project(project_id="p", name="P", created_at=base, updated_at=base, tools=[tool])


def test_search_project_substring() -> None:
    results = search_project(_project(), "vendor")
    assert [r.entry_id for r in results] == ["e1"]


def test_filter_choice_equals() -> None:
    results = search_project(_project(), "", filter_spec=FilterSpec(field_id="status", op="equals", value="Open"))
    assert [r.entry_id for r in results] == ["e1"]


def test_filter_date_before() -> None:
    results = search_project(_project(), "", filter_spec=FilterSpec(field_id="due_date", op="before", value="2025-12-15"))
    assert [r.entry_id for r in results] == ["e2"]


def test_filter_tags_contains() -> None:
    results = search_project(_project(), "", filter_spec=FilterSpec(field_id="tags", op="contains", value="beta"))
    assert [r.entry_id for r in results] == ["e2"]

