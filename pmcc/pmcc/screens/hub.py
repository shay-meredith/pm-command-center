from __future__ import annotations

import logging
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Label, ListItem, ListView, Static, TabPane, TabbedContent

from pmcc.domain.templates import Template
from pmcc.domain.models import Tool
from pmcc.domain.query import FilterSpec, filter_tool_entries, search_project, sort_entries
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
        ("ctrl+f", "focus_search", "Search"),
    ]

    def __init__(self, *, project_dir: Path, project: Project) -> None:
        super().__init__()
        self.project_dir = project_dir
        self.project = project
        self.search_query = ""
        self.filter_spec: FilterSpec | None = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="hub"):
            yield Static(f"Project: {self.project.name}", id="project_name")
            with Horizontal(id="hub_actions"):
                yield Button("Add Tool", id="add_tool", variant="primary")
                yield Static("", id="status")
            yield Static(f"Tools: {len(self.project.tools)}", id="tool_count")
            with TabbedContent(id="tool_tabs"):
                for tool in self.project.tools:
                    yield self._tool_pane(tool)
                yield self._search_pane()
        yield Footer()

    def on_mount(self) -> None:
        logger.info("Hub mounted for %s", self.project_dir)
        self._refresh_search_results()

    def _tool_pane(self, tool: Tool) -> TabPane:
        app = self.app  # type: ignore[assignment]
        templates = getattr(app, "templates", None)
        template = templates.get(tool.template_id) if templates else None
        columns = list(template.hub_columns) if template else [f.field_id for f in tool.schema_fields[:3]]

        table = DataTable(id=f"hub_table_{tool.tool_id}")
        table.cursor_type = "row"
        for col in columns:
            table.add_column(col)
        filtered = filter_tool_entries(tool, self.filter_spec)
        for entry in sort_entries(filtered, template.default_sort if template else None):
            row = [self._cell(entry.fields.get(col)) for col in columns]
            table.add_row(*row, key=entry.entry_id)

        return TabPane(
            tool.name,
            Static(f"{tool.name} ({tool.tool_id})", id=f"tool_label_{tool.tool_id}"),
            table,
            id=f"tool_{tool.tool_id}",
        )

    def _search_pane(self) -> TabPane:
        results = DataTable(id="search_results")
        results.cursor_type = "row"
        filter_bar = Horizontal(
            Input(placeholder="field (e.g. status)", id="filter_field"),
            Input(placeholder="op (e.g. equals, contains, before, >)", id="filter_op"),
            Input(placeholder="value", id="filter_value"),
            Button("Apply", id="apply_filter", variant="primary"),
            Button("Clear", id="clear_filter"),
            id="filter_bar",
        )
        return TabPane(
            "Search",
            Static("Global Search", id="search_title"),
            Input(placeholder="Search all tools...", id="global_search"),
            filter_bar,
            results,
            id="search",
        )

    def _cell(self, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, list):
            return ", ".join(str(v) for v in value)
        return str(value)

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def _refresh_tool_table(self, tool: Tool) -> None:
        table = self.query_one(f"#hub_table_{tool.tool_id}", DataTable)
        table.clear(columns=True)
        app = self.app  # type: ignore[assignment]
        templates = getattr(app, "templates", None)
        template = templates.get(tool.template_id) if templates else None
        columns = list(template.hub_columns) if template else [f.field_id for f in tool.schema_fields[:3]]
        for col in columns:
            table.add_column(col)
        filtered = filter_tool_entries(tool, self.filter_spec)
        for entry in sort_entries(filtered, template.default_sort if template else None):
            row = [self._cell(entry.fields.get(col)) for col in columns]
            table.add_row(*row, key=entry.entry_id)

    def _refresh_search_results(self) -> None:
        table = self.query_one("#search_results", DataTable)
        table.clear(columns=True)
        table.add_column("tool")
        table.add_column("summary")
        results = search_project(self.project, self.search_query, filter_spec=self.filter_spec)
        for result in results:
            row_key = f"{result.tool_id}|{result.entry_id}"
            table.add_row(result.tool_name, result.summary, key=row_key)

    def action_focus_search(self) -> None:
        tabs = self.query_one("#tool_tabs", TabbedContent)
        tabs.active = "search"
        self.query_one("#global_search", Input).focus()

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
            self._set_status(f"Added {tool.name}")
            tabs = self.query_one("#tool_tabs", TabbedContent)
            tabs.add_pane(self._tool_pane(tool))
            self.query_one("#tool_count", Static).update(f"Tools: {len(self.project.tools)}")

        self.app.push_screen(modal, _on_dismiss)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "add_tool":
            self.action_add_tool()
        elif event.button.id == "apply_filter":
            field_id = self.query_one("#filter_field", Input).value.strip()
            op = self.query_one("#filter_op", Input).value.strip()
            value = self.query_one("#filter_value", Input).value.strip()
            if field_id and op and value:
                self.filter_spec = FilterSpec(field_id=field_id, op=op, value=value)
                self._set_status(f"Filter: {field_id} {op} {value}")
            else:
                self.filter_spec = None
                self._set_status("Filter cleared.")
            self._refresh_search_results()
            for tool in self.project.tools:
                try:
                    self._refresh_tool_table(tool)
                except Exception:  # noqa: BLE001
                    logger.exception("Failed to refresh tool table after filter")
        elif event.button.id == "clear_filter":
            self.filter_spec = None
            self.query_one("#filter_field", Input).value = ""
            self.query_one("#filter_op", Input).value = ""
            self.query_one("#filter_value", Input).value = ""
            self._set_status("Filter cleared.")
            self._refresh_search_results()
            for tool in self.project.tools:
                try:
                    self._refresh_tool_table(tool)
                except Exception:  # noqa: BLE001
                    logger.exception("Failed to refresh tool table after filter clear")

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "global_search":
            self.search_query = event.value
            self._refresh_search_results()

    def action_open_tool(self) -> None:
        if not self.project.tools:
            self._set_status("No tools to open.")
            return
        tabs = self.query_one("#tool_tabs", TabbedContent)
        active_pane = tabs.active_pane
        if not active_pane or not active_pane.id:
            self._set_status("Select a tool tab.")
            return
        if active_pane.id == "search":
            table = active_pane.query_one("#search_results", DataTable)
            if table.row_count == 0:
                self._set_status("No search results.")
                return
            row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value or ""
            if "|" not in row_key:
                self._set_status("Select a result row.")
                return
            tool_id, entry_id = row_key.split("|", 1)
            tool = next((t for t in self.project.tools if t.tool_id == tool_id), None)
            if tool is None:
                self._set_status("Tool not found.")
                return
            self.app.push_screen(ToolDetailScreen(project_dir=self.project_dir, tool=tool, selected_entry_id=entry_id))
            return
        if not active_pane.id.startswith("tool_"):
            self._set_status("Select a tool tab.")
            return
        tool_id = active_pane.id.removeprefix("tool_")
        tool = next((t for t in self.project.tools if t.tool_id == tool_id), None)
        if tool is None:
            self._set_status("Tool not found.")
            return
        selected_entry_id: str | None = None
        try:
            table = active_pane.query_one(f"#hub_table_{tool_id}", DataTable)
            if table.row_count:
                selected_entry_id = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
        except Exception:  # noqa: BLE001
            selected_entry_id = None
        self.app.push_screen(ToolDetailScreen(project_dir=self.project_dir, tool=tool, selected_entry_id=selected_entry_id))

    def on_screen_resume(self) -> None:
        for tool in self.project.tools:
            try:
                self._refresh_tool_table(tool)
            except Exception:  # noqa: BLE001
                logger.exception("Failed to refresh hub table for tool %s", tool.tool_id)
        try:
            self._refresh_search_results()
        except Exception:  # noqa: BLE001
            logger.exception("Failed to refresh search results on resume")
