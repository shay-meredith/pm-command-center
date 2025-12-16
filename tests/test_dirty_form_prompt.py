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
async def test_entry_editor_prompts_on_discard(tmp_path: Path) -> None:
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
        assert app.screen.__class__.__name__ == "EntryEditorModal"

        app.screen.query_one("#field_title", Input).value = "Unsaved"
        await pilot.press("escape")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "ConfirmModal"

        await pilot.click("#no")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "EntryEditorModal"

        await pilot.press("escape")
        await pilot.pause(0.1)
        await pilot.click("#yes")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "ToolDetailScreen"
        assert app.screen.query_one("#entries_table", DataTable).row_count == 0

