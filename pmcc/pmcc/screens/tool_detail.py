from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, DataTable, Footer, Header, Input, Static

from pmcc.domain.models import Entry, EntryValidationError, SchemaField, Tool, validate_entry_fields
from pmcc.domain.query import sort_entries
from pmcc.util.ids import new_uuid

logger = logging.getLogger(__name__)


class ConfirmModal(ModalScreen[bool]):
    def __init__(self, prompt: str) -> None:
        super().__init__()
        self.prompt = prompt

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Vertical(id="confirm_modal"):
            yield Static(self.prompt, id="confirm_prompt")
            with Horizontal():
                yield Button("Yes", id="yes", variant="error")
                yield Button("No", id="no", variant="primary")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "yes":
            self.dismiss(True)
        else:
            self.dismiss(False)


@dataclass(frozen=True, slots=True)
class FieldWidgetSpec:
    field: SchemaField
    widget_id: str


class EntryEditorModal(ModalScreen[dict[str, Any] | None]):
    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        ("ctrl+s", "save", "Save"),
    ]

    def __init__(self, *, schema_fields: tuple[SchemaField, ...], initial: dict[str, Any] | None = None) -> None:
        super().__init__()
        self.schema_fields = schema_fields
        self.initial = initial or {}
        self._field_specs: list[FieldWidgetSpec] = []

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Vertical(id="entry_editor"):
            yield Static("Entry Editor", id="entry_editor_title")
            for field in self.schema_fields:
                widget_id = f"field_{field.field_id}"
                self._field_specs.append(FieldWidgetSpec(field=field, widget_id=widget_id))
                label = field.label + (" *" if field.required else "")
                hint = ""
                if field.type == "choice" and field.choices:
                    hint = f" (choices: {', '.join(field.choices)})"
                yield Static(label + hint, id=f"label_{field.field_id}")
                value = self._format_initial(field, self.initial.get(field.field_id))
                yield Input(value=value, id=widget_id)
                yield Static("", id=f"error_{field.field_id}", classes="field_error")
            with Horizontal():
                yield Button("Save", id="save", variant="primary")
                yield Button("Cancel", id="cancel")
        yield Footer()

    def _format_initial(self, field: SchemaField, value: Any) -> str:
        if value is None:
            return ""
        if field.type == "tags" and isinstance(value, list):
            return ", ".join(str(v) for v in value)
        return str(value)

    def action_cancel(self) -> None:
        if self._is_dirty():
            self._confirm_discard()
            return
        self.dismiss(None)

    def action_save(self) -> None:
        raw_fields: dict[str, Any] = {}
        for spec in self._field_specs:
            value = self.query_one(f"#{spec.widget_id}", Input).value.strip()
            if value == "":
                continue
            if spec.field.type == "int":
                try:
                    raw_fields[spec.field.field_id] = int(value)
                except ValueError:
                    raw_fields[spec.field.field_id] = value
            elif spec.field.type == "float":
                try:
                    raw_fields[spec.field.field_id] = float(value)
                except ValueError:
                    raw_fields[spec.field.field_id] = value
            elif spec.field.type == "bool":
                raw_fields[spec.field.field_id] = value.lower() in {"1", "true", "yes", "y", "on"}
            else:
                raw_fields[spec.field.field_id] = value

        for spec in self._field_specs:
            self.query_one(f"#error_{spec.field.field_id}", Static).update("")

        try:
            cleaned = validate_entry_fields(self.schema_fields, raw_fields)
        except EntryValidationError as exc:
            for field_id, msg in exc.errors.items():
                try:
                    self.query_one(f"#error_{field_id}", Static).update(msg)
                except Exception:  # noqa: BLE001
                    pass
            return

        self.dismiss(cleaned)

    def _is_dirty(self) -> bool:
        for spec in self._field_specs:
            current = self.query_one(f"#{spec.widget_id}", Input).value.strip()
            initial = self._format_initial(spec.field, self.initial.get(spec.field.field_id))
            if current != initial:
                return True
        return False

    def _confirm_discard(self) -> None:
        def _on_confirm(confirmed: bool) -> None:
            if confirmed:
                self.dismiss(None)

        self.app.push_screen(ConfirmModal("Discard unsaved changes?"), _on_confirm)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save":
            self.action_save()
        elif event.button.id == "cancel":
            self.action_cancel()


class ToolDetailScreen(Screen[None]):
    BINDINGS = [
        ("escape", "back", "Back"),
        ("n", "new_entry", "New"),
        ("e", "edit_entry", "Edit"),
        ("d", "delete_entry", "Delete"),
    ]

    def __init__(self, *, project_dir: Path, tool: Tool, selected_entry_id: str | None = None) -> None:
        super().__init__()
        self.project_dir = project_dir
        self.tool = tool
        self.selected_entry_id = selected_entry_id

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(id="tool_detail"):
            yield Static(f"Tool: {self.tool.name}", id="tool_name")
            yield Static("", id="status")
            yield DataTable(id="entries_table")
        yield Footer()

    def on_mount(self) -> None:
        logger.info("Tool detail mounted for %s", self.tool.tool_id)
        table = self.query_one("#entries_table", DataTable)
        table.cursor_type = "row"
        self._refresh_table()
        if self.selected_entry_id:
            try:
                row_index = table.get_row_index(self.selected_entry_id)
            except Exception:  # noqa: BLE001
                row_index = None
            if row_index is not None:
                table.move_cursor(row=row_index, column=0)

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def _refresh_table(self) -> None:
        table = self.query_one("#entries_table", DataTable)
        table.clear(columns=True)
        columns = [f.field_id for f in self.tool.schema_fields[: min(4, len(self.tool.schema_fields))]]
        for col in columns:
            table.add_column(col)
        app = self.app  # type: ignore[assignment]
        templates = getattr(app, "templates", None)
        template = templates.get(self.tool.template_id) if templates else None
        for entry in sort_entries(self.tool.entries, template.default_sort if template else None):
            row = [self._cell(entry.fields.get(col)) for col in columns]
            table.add_row(*row, key=entry.entry_id)

    def _cell(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, list):
            return ", ".join(str(v) for v in value)
        return str(value)

    def action_back(self) -> None:
        self.app.pop_screen()

    def _selected_entry(self) -> Entry | None:
        table = self.query_one("#entries_table", DataTable)
        if table.row_count == 0:
            return None
        cell_key = table.coordinate_to_cell_key(table.cursor_coordinate)
        entry_id = cell_key.row_key.value
        if not entry_id:
            return None
        return next((e for e in self.tool.entries if e.entry_id == entry_id), None)

    def action_new_entry(self) -> None:
        def _on_dismiss(fields: dict[str, Any] | None) -> None:
            if fields is None:
                return
            app = self.app  # type: ignore[assignment]
            now = getattr(app, "clock").now()
            entry = Entry(entry_id=new_uuid(), created_at=now, updated_at=now, fields=fields)
            self.tool.entries.append(entry)
            getattr(app, "repo").save_tool(self.project_dir, self.tool)
            self._refresh_table()
            self._set_status("Entry saved.")

        self.app.push_screen(EntryEditorModal(schema_fields=self.tool.schema_fields), _on_dismiss)

    def action_edit_entry(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self._set_status("Select an entry to edit.")
            return

        def _on_dismiss(fields: dict[str, Any] | None) -> None:
            if fields is None:
                return
            app = self.app  # type: ignore[assignment]
            entry.fields = fields
            entry.updated_at = getattr(app, "clock").now()
            getattr(app, "repo").save_tool(self.project_dir, self.tool)
            self._refresh_table()
            self._set_status("Entry updated.")

        self.app.push_screen(EntryEditorModal(schema_fields=self.tool.schema_fields, initial=entry.fields), _on_dismiss)

    def action_delete_entry(self) -> None:
        entry = self._selected_entry()
        if entry is None:
            self._set_status("Select an entry to delete.")
            return

        def _on_confirm(confirmed: bool) -> None:
            if not confirmed:
                return
            app = self.app  # type: ignore[assignment]
            self.tool.entries = [e for e in self.tool.entries if e.entry_id != entry.entry_id]
            getattr(app, "repo").save_tool(self.project_dir, self.tool)
            self._refresh_table()
            self._set_status("Entry deleted.")

        self.app.push_screen(ConfirmModal("Delete selected entry?"), _on_confirm)
