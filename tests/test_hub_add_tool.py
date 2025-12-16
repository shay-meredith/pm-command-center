from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest
from textual.widgets import Input, Static

from pmcc.app import PMCCApp
from pmcc.domain.templates import TemplateRegistry
from pmcc.storage.json_store import JsonProjectRepo
from pmcc.util.time import FixedClock


def _templates_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates"


@pytest.mark.asyncio
async def test_add_tool_from_template_persists_and_renders(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    templates = TemplateRegistry.load_from_dir(_templates_dir())
    repo = JsonProjectRepo(templates=templates, clock=clock)

    project_dir = tmp_path / "proj"
    app = PMCCApp(templates_dir=_templates_dir(), repo=repo, clock=clock)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.pause(0.1)
        app.screen.query_one("#path", Input).value = str(project_dir)
        app.screen.query_one("#name", Input).value = "My Project"
        await pilot.click("#create")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "HubScreen"

        await pilot.click("#add_tool")
        await pilot.pause(0.1)
        await pilot.click("#tpl_raid_log")
        await pilot.click("#confirm")
        await pilot.pause(0.1)

        assert app.project is not None and len(app.project.tools) == 1
        tool = app.project.tools[0]
        assert project_dir.joinpath("tools", f"{tool.tool_id}.json").exists()
        assert app.screen.query_one(f"#tool_label_{tool.tool_id}", Static)

