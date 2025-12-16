from __future__ import annotations

import logging
import os
from pathlib import Path

from textual.app import App

from pmcc.domain.models import Project
from pmcc.domain.templates import TemplateRegistry, default_templates_dir
from pmcc.screens.hub import HubScreen
from pmcc.screens.project_picker import ProjectPickerScreen
from pmcc.storage.json_store import JsonProjectRepo
from pmcc.storage.repo import ProjectRepo
from pmcc.util.logging_config import configure_logging
from pmcc.util.time import Clock, SystemClock

logger = logging.getLogger(__name__)


class PMCCApp(App[None]):
    CSS = """
    #picker {
        width: 60%;
        height: auto;
        margin: 2 4;
    }
    #title {
        content-align: center middle;
        text-style: bold;
    }
    #subtitle {
        content-align: center middle;
        color: $text-muted;
        margin-bottom: 1;
    }
    """

    BINDINGS = [
        ("ctrl+p", "project_picker", "Projects"),
    ]

    def __init__(
        self,
        templates_dir: Path | None = None,
        *,
        repo: ProjectRepo | None = None,
        clock: Clock | None = None,
    ) -> None:
        super().__init__()
        self.templates_dir = templates_dir or default_templates_dir()
        self.templates: TemplateRegistry | None = None
        self.repo: ProjectRepo | None = repo
        self.clock = clock or SystemClock()
        self.project_dir: Path | None = None
        self.project: Project | None = None

    def on_mount(self) -> None:
        logger.info("App mount: loading templates from %s", self.templates_dir)
        self.templates = TemplateRegistry.load_from_dir(self.templates_dir)
        if self.repo is None:
            self.repo = JsonProjectRepo(templates=self.templates, clock=self.clock)
        self.push_screen(ProjectPickerScreen())

    def action_project_picker(self) -> None:
        self.push_screen(ProjectPickerScreen())

    def open_project(self, project_dir: Path, project: Project) -> None:
        self.project_dir = project_dir
        self.project = project
        logger.info("Open project %s at %s", project.name, project_dir)
        self.push_screen(HubScreen(project_dir=project_dir, project=project))


def main() -> int:
    configure_logging()
    templates_dir_env = os.environ.get("PMCC_TEMPLATES_DIR")
    templates_dir = Path(templates_dir_env).expanduser().resolve() if templates_dir_env else None
    PMCCApp(templates_dir=templates_dir).run()
    return 0
