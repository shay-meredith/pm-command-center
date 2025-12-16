from __future__ import annotations

import logging
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Footer, Header, Static

from pmcc.domain.models import Project

logger = logging.getLogger(__name__)


class HubScreen(Screen[None]):
    def __init__(self, *, project_dir: Path, project: Project) -> None:
        super().__init__()
        self.project_dir = project_dir
        self.project = project

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="hub"):
            yield Static(f"Project: {self.project.name}", id="project_name")
            yield Static(f"Tools: {len(self.project.tools)}", id="tool_count")
        yield Footer()

    def on_mount(self) -> None:
        logger.info("Hub mounted for %s", self.project_dir)

