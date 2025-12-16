from __future__ import annotations

import logging

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Static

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
            yield Button("Create Project", id="create", variant="primary")
            yield Button("Open Project", id="open")
        yield Footer()

    def on_mount(self) -> None:
        logger.info("Project picker mounted")

