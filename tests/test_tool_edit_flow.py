from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest
from textual.widgets import DataTable, Input, TabbedContent

from pmcc.app import PMCCApp
from pmcc.domain.templates import TemplateRegistry
from pmcc.storage.json_store import JsonProjectRepo
from pmcc.util.time import FixedClock


def _templates_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates"


@pytest.mark.asyncio
async def test_add_edit_delete_entry_persists(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    templates = TemplateRegistry.load_from_dir(_templates_dir())
    repo = JsonProjectRepo(templates=templates, clock=clock)

    project_dir = tmp_path / "proj"
    app = PMCCApp(templates_dir=_templates_dir(), repo=repo, clock=clock)
    async with app.run_test(size=(140, 45)) as pilot:
        await pilot.pause(0.1)
        app.screen.query_one("#path", Input).value = str(project_dir)
        app.screen.query_one("#name", Input).value = "My Project"
        await pilot.click("#create")
        await pilot.pause(0.1)

        await pilot.click("#add_tool")
        await pilot.pause(0.1)
        await pilot.click("#tpl_raid_log")
        await pilot.click("#confirm")
        await pilot.pause(0.2)
        assert app.screen.__class__.__name__ == "HubScreen"

        tool = app.project.tools[0]  # type: ignore[union-attr]
        app.screen.query_one("#tool_tabs", TabbedContent).active = f"tool_{tool.tool_id}"
        await pilot.press("o")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "ToolDetailScreen"

        await pilot.press("n")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "EntryEditorModal"

        app.screen.query_one("#field_type", Input).value = "Risk"
        app.screen.query_one("#field_title", Input).value = "Vendor delay"
        app.screen.query_one("#field_status", Input).value = "Open"
        await pilot.click("#save")
        await pilot.pause(0.1)

        table = app.screen.query_one("#entries_table", DataTable)  # type: ignore[assignment]
        assert table.row_count == 1

        loaded = repo.load_project(project_dir)
        loaded_tool = next(t for t in loaded.tools if t.tool_id == tool.tool_id)
        assert loaded_tool.entries[0].fields["title"] == "Vendor delay"

        await pilot.press("e")
        await pilot.pause(0.1)
        app.screen.query_one("#field_status", Input).value = "Closed"
        await pilot.click("#save")
        await pilot.pause(0.1)

        loaded2 = repo.load_project(project_dir)
        loaded_tool2 = next(t for t in loaded2.tools if t.tool_id == tool.tool_id)
        assert loaded_tool2.entries[0].fields["status"] == "Closed"

        await pilot.press("d")
        await pilot.pause(0.1)
        await pilot.click("#yes")
        await pilot.pause(0.1)

        table2 = app.screen.query_one("#entries_table", DataTable)  # type: ignore[assignment]
        assert table2.row_count == 0
