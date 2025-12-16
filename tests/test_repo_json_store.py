from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pmcc.domain.templates import TemplateRegistry
from pmcc.storage.json_store import JsonProjectRepo
from pmcc.storage.repo import CreateToolRequest
from pmcc.util.time import FixedClock


def _templates_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates"


def test_create_and_load_project_round_trip(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    repo = JsonProjectRepo(templates=TemplateRegistry.load_from_dir(_templates_dir()), clock=clock)

    project_dir = tmp_path / "p"
    created = repo.create_project(project_dir, "My Project")
    assert (project_dir / "pmcc.json").exists()
    assert (project_dir / "tools").exists()

    loaded = repo.load_project(project_dir)
    assert loaded.project_id == created.project_id
    assert loaded.name == "My Project"
    assert loaded.tool_ids() == []


def test_create_tool_persists_and_loads(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    repo = JsonProjectRepo(templates=TemplateRegistry.load_from_dir(_templates_dir()), clock=clock)
    project_dir = tmp_path / "p"
    project = repo.create_project(project_dir, "My Project")

    tool = repo.create_tool(project_dir, project, CreateToolRequest(template_id="raid_log"))
    assert (project_dir / "tools" / f"{tool.tool_id}.json").exists()

    loaded = repo.load_project(project_dir)
    assert len(loaded.tools) == 1
    assert loaded.tools[0].template_id == "raid_log"


def test_atomic_writes_leave_no_tmp_files(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    repo = JsonProjectRepo(templates=TemplateRegistry.load_from_dir(_templates_dir()), clock=clock)
    project_dir = tmp_path / "p"
    project = repo.create_project(project_dir, "My Project")
    repo.save_project(project_dir, project)
    assert not list(project_dir.glob(".*.tmp-*"))


def test_load_tolerates_unknown_fields(tmp_path: Path) -> None:
    project_dir = tmp_path / "p"
    (project_dir / "tools").mkdir(parents=True)
    (project_dir / "pmcc.json").write_text(
        json.dumps(
            {
                "project_id": "pid",
                "name": "N",
                "created_at": "2025-12-16T12:00:00+00:00",
                "updated_at": "2025-12-16T12:00:00+00:00",
                "tool_ids": ["tid"],
                "unknown_meta": 123,
            }
        ),
        encoding="utf-8",
    )
    (project_dir / "tools" / "tid.json").write_text(
        json.dumps(
            {
                "tool_id": "tid",
                "template_id": "raid_log",
                "name": "RAID",
                "schema": {"fields": [{"field_id": "title", "type": "text", "label": "Title"}]},
                "entries": [
                    {
                        "entry_id": "eid",
                        "created_at": "2025-12-16T12:00:00+00:00",
                        "updated_at": "2025-12-16T12:00:00+00:00",
                        "fields": {"title": "Hello"},
                        "unknown_entry": "x",
                    }
                ],
                "unknown_tool": True,
            }
        ),
        encoding="utf-8",
    )
    repo = JsonProjectRepo(templates=TemplateRegistry.load_from_dir(_templates_dir()))
    loaded = repo.load_project(project_dir)
    assert loaded.extra["unknown_meta"] == 123
    assert loaded.tools[0].extra["unknown_tool"] is True
    assert loaded.tools[0].entries[0].extra["unknown_entry"] == "x"
