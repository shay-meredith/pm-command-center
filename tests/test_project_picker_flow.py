from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from pmcc.app import PMCCApp
from pmcc.domain.templates import TemplateRegistry
from pmcc.storage.json_store import JsonProjectRepo
from pmcc.util.time import FixedClock
from textual.widgets import Static
from textual.widgets import Input


def _templates_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "templates"


@pytest.mark.asyncio
async def test_create_project_from_ui(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    templates = TemplateRegistry.load_from_dir(_templates_dir())
    repo = JsonProjectRepo(templates=templates, clock=clock)

    project_dir = tmp_path / "proj"
    app = PMCCApp(templates_dir=_templates_dir(), repo=repo, clock=clock)
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(0.1)
        app.screen.query_one("#path", Input).value = str(project_dir)
        app.screen.query_one("#name", Input).value = "My Project"
        await pilot.click("#create")
        await pilot.pause(0.1)
        assert project_dir.joinpath("pmcc.json").exists()
        assert app.screen.__class__.__name__ == "HubScreen"
        assert "My Project" in str(app.screen.query_one("#project_name", Static).content)


@pytest.mark.asyncio
async def test_open_project_from_ui(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc))
    templates = TemplateRegistry.load_from_dir(_templates_dir())
    repo = JsonProjectRepo(templates=templates, clock=clock)
    project_dir = tmp_path / "proj"
    repo.create_project(project_dir, "My Project")

    app = PMCCApp(templates_dir=_templates_dir(), repo=repo, clock=clock)
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause(0.1)
        app.screen.query_one("#path", Input).value = str(project_dir)
        await pilot.click("#open")
        await pilot.pause(0.1)
        assert app.screen.__class__.__name__ == "HubScreen"
