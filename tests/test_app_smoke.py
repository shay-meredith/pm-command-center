from __future__ import annotations

from pathlib import Path

import pytest

from pmcc.app import PMCCApp


@pytest.mark.asyncio
async def test_app_boots_into_project_picker() -> None:
    templates_dir = Path(__file__).resolve().parents[1] / "templates"
    app = PMCCApp(templates_dir=templates_dir)
    async with app.run_test(size=(100, 30)) as pilot:
        await pilot.pause()
        assert app.screen is not None
        assert app.screen.__class__.__name__ == "ProjectPickerScreen"
        assert app.templates is not None

