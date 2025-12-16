from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pmcc.domain.models import Project, Tool


class ProjectNotFoundError(FileNotFoundError):
    pass


class StorageFormatError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class CreateToolRequest:
    template_id: str
    name_override: str | None = None


class ProjectRepo(Protocol):
    def create_project(self, project_dir: Path, name: str) -> Project: ...

    def load_project(self, project_dir: Path) -> Project: ...

    def save_project(self, project_dir: Path, project: Project) -> None: ...

    def create_tool(self, project_dir: Path, project: Project, request: CreateToolRequest) -> Tool: ...

    def save_tool(self, project_dir: Path, tool: Tool) -> None: ...

    def delete_tool(self, project_dir: Path, project: Project, tool_id: str) -> None: ...

