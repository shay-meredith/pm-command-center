from __future__ import annotations

import logging
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Static

logger = logging.getLogger(__name__)


class ProjectPickerScreen(Screen[None]):
    BINDINGS = [
        ("ctrl+q", "app.quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="picker"):
            yield Static("PM Command Center", id="title")
            yield Static("Create or open a project.", id="subtitle")
            yield Input(placeholder="Project folder path", id="path")
            yield Input(placeholder="Project name (for create)", id="name")
            yield Static("", id="error")
            yield Button("Create Project", id="create", variant="primary")
            yield Button("Open Project", id="open")
        yield Footer()

    def on_mount(self) -> None:
        logger.info("Project picker mounted")

    def _project_dir(self) -> str:
        return self.query_one("#path", Input).value.strip()

    def _project_name(self) -> str:
        return self.query_one("#name", Input).value.strip()

    def _set_error(self, message: str) -> None:
        self.query_one("#error", Static).update(message)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button_id = event.button.id
        if not button_id:
            return
        project_dir = self._project_dir()
        if not project_dir:
            self._set_error("Project folder path is required.")
            return

        app = self.app  # type: ignore[assignment]
        repo = getattr(app, "repo", None)
        if repo is None:
            self._set_error("Repo not initialized.")
            return

        try:
            if button_id == "create":
                name = self._project_name()
                if not name:
                    self._set_error("Project name is required to create a project.")
                    return
                project = repo.create_project(Path(project_dir), name)
                app.open_project(Path(project_dir), project)
            elif button_id == "open":
                project = repo.load_project(Path(project_dir))
                app.open_project(Path(project_dir), project)
        except Exception as exc:  # noqa: BLE001 - shown to user
            logger.exception("Project picker operation failed")
            self._set_error(str(exc))
