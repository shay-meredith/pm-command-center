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
async def test_global_search_returns_expected_result_and_opens_entry(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    templates = TemplateRegistry.load_from_dir(_templates_dir())
    repo = JsonProjectRepo(templates=templates, clock=clock)

    project_dir = tmp_path / "proj"
    app = PMCCApp(templates_dir=_templates_dir(), repo=repo, clock=clock)
    async with app.run_test(size=(160, 50)) as pilot:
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

        tool = app.project.tools[0]  # type: ignore[union-attr]
        app.screen.query_one("#tool_tabs", TabbedContent).active = f"tool_{tool.tool_id}"
        await pilot.press("o")
        await pilot.pause(0.1)

        await pilot.press("n")
        await pilot.pause(0.1)
        app.screen.query_one("#field_type", Input).value = "Risk"
        app.screen.query_one("#field_title", Input).value = "Vendor delay"
        app.screen.query_one("#field_status", Input).value = "Open"
        await pilot.click("#save")
        await pilot.pause(0.1)

        entry_id = tool.entries[0].entry_id
        await pilot.press("escape")
        await pilot.pause(0.2)
        assert app.screen.__class__.__name__ == "HubScreen"

        tabs = app.screen.query_one("#tool_tabs", TabbedContent)
        tabs.active = "search"
        await pilot.pause(0.1)
        app.screen.query_one("#global_search", Input).value = "vendor"
        await pilot.pause(0.2)

        results = app.screen.query_one("#search_results", DataTable)
        assert results.row_count == 1

        await pilot.press("o")
        await pilot.pause(0.1)
        table = app.screen.query_one("#entries_table", DataTable)
        selected = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        assert selected == entry_id

