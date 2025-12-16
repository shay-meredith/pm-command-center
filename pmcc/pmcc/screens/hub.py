from __future__ import annotations

import logging
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Footer, Header, Label, ListItem, ListView, Static, TabPane, TabbedContent

from pmcc.domain.templates import Template
from pmcc.storage.repo import CreateToolRequest
from pmcc.screens.tool_detail import ToolDetailScreen

from pmcc.domain.models import Project

logger = logging.getLogger(__name__)


class AddToolModal(ModalScreen[str | None]):
    BINDINGS = [
        ("escape", "dismiss_none", "Cancel"),
        ("enter", "confirm", "Add"),
    ]

    def __init__(self, templates: list[Template]) -> None:
        super().__init__()
        self.templates = templates

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Vertical(id="add_tool_modal"):
            yield Static("Add Tool", id="add_tool_title")
            items = [
                ListItem(Label(f"{t.name} ({t.template_id})"), id=f"tpl_{t.template_id}") for t in self.templates
            ]
            yield ListView(*items, id="template_list")
            with Horizontal():
                yield Button("Add", id="confirm", variant="primary")
                yield Button("Cancel", id="cancel")
        yield Footer()

    def action_dismiss_none(self) -> None:
        self.dismiss(None)

    def action_confirm(self) -> None:
        selected = self.query_one("#template_list", ListView).highlighted_child
        if not selected or not selected.id:
            self.dismiss(None)
            return
        template_id = selected.id.removeprefix("tpl_")
        self.dismiss(template_id)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel":
            self.dismiss(None)
        elif event.button.id == "confirm":
            self.action_confirm()


class HubScreen(Screen[None]):
    BINDINGS = [
        ("a", "add_tool", "Add Tool"),
        ("enter", "open_tool", "Open Tool"),
        ("o", "open_tool", "Open Tool"),
    ]

    def __init__(self, *, project_dir: Path, project: Project) -> None:
        super().__init__()
        self.project_dir = project_dir
        self.project = project

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="hub"):
            yield Static(f"Project: {self.project.name}", id="project_name")
            with Horizontal(id="hub_actions"):
                yield Button("Add Tool", id="add_tool", variant="primary")
                yield Static("", id="status")
            yield Static(f"Tools: {len(self.project.tools)}", id="tool_count")
            tabs = TabbedContent(id="tool_tabs")
            for tool in self.project.tools:
                tabs.add_pane(self._tool_pane(tool.tool_id, tool.name))
            yield tabs
        yield Footer()

    def on_mount(self) -> None:
        logger.info("Hub mounted for %s", self.project_dir)

    def _tool_pane(self, tool_id: str, tool_name: str) -> TabPane:
        return TabPane(tool_name, Static(f"{tool_name} ({tool_id})", id=f"tool_label_{tool_id}"), id=f"tool_{tool_id}")

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def action_add_tool(self) -> None:
        app = self.app  # type: ignore[assignment]
        templates = getattr(app, "templates", None)
        if templates is None:
            self._set_status("Templates not loaded.")
            return
        modal = AddToolModal(list(templates.list_templates()))

        def _on_dismiss(template_id: str | None) -> None:
            if not template_id:
                return
            repo = getattr(app, "repo", None)
            if repo is None:
                self._set_status("Repo not initialized.")
                return
            tool = repo.create_tool(self.project_dir, self.project, request=CreateToolRequest(template_id=template_id))
            tabs = self.query_one("#tool_tabs", TabbedContent)
            tabs.add_pane(self._tool_pane(tool.tool_id, tool.name))
            self.query_one("#tool_count", Static).update(f"Tools: {len(self.project.tools)}")
            self._set_status(f"Added {tool.name}")

        self.app.push_screen(modal, _on_dismiss)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "add_tool":
            self.action_add_tool()

    def action_open_tool(self) -> None:
        if not self.project.tools:
            self._set_status("No tools to open.")
            return
        tabs = self.query_one("#tool_tabs", TabbedContent)
        active_pane = tabs.active_pane
        if not active_pane or not active_pane.id:
            self._set_status("Select a tool tab.")
            return
        if not active_pane.id.startswith("tool_"):
            self._set_status("Select a tool tab.")
            return
        tool_id = active_pane.id.removeprefix("tool_")
        tool = next((t for t in self.project.tools if t.tool_id == tool_id), None)
        if tool is None:
            self._set_status("Tool not found.")
            return
        self.app.push_screen(ToolDetailScreen(project_dir=self.project_dir, tool=tool))
