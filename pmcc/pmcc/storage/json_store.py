from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from pmcc.domain.models import Entry, Project, SchemaField, Tool
from pmcc.domain.templates import TemplateRegistry
from pmcc.storage.repo import CreateToolRequest, ProjectNotFoundError, StorageFormatError
from pmcc.util.ids import new_uuid
from pmcc.util.time import Clock, SystemClock

logger = logging.getLogger(__name__)


def _parse_datetime(value: Any, key: str) -> datetime:
    if not isinstance(value, str) or not value:
        raise StorageFormatError(f"'{key}' must be an ISO datetime string")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise StorageFormatError(f"Invalid datetime for '{key}': {value}") from exc


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp-{os.getpid()}-{new_uuid()}")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp_path.replace(path)


class JsonProjectRepo:
    def __init__(self, templates: TemplateRegistry, clock: Clock | None = None) -> None:
        self.templates = templates
        self.clock = clock or SystemClock()

    def create_project(self, project_dir: Path, name: str) -> Project:
        project_dir = project_dir.expanduser().resolve()
        logger.info("Create project %s at %s", name, project_dir)
        tools_dir = project_dir / "tools"
        tools_dir.mkdir(parents=True, exist_ok=True)

        meta_path = project_dir / "pmcc.json"
        if meta_path.exists():
            raise FileExistsError(f"Project already exists at {project_dir}")

        now = self.clock.now()
        project = Project(
            project_id=new_uuid(),
            name=name,
            created_at=now,
            updated_at=now,
            tools=[],
        )
        self.save_project(project_dir, project)
        return project

    def load_project(self, project_dir: Path) -> Project:
        project_dir = project_dir.expanduser().resolve()
        meta_path = project_dir / "pmcc.json"
        if not meta_path.exists():
            raise ProjectNotFoundError(f"No pmcc.json at {project_dir}")

        logger.info("Load project from %s", project_dir)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if not isinstance(meta, dict):
            raise StorageFormatError("pmcc.json must be an object")

        project_id = meta.get("project_id")
        name = meta.get("name")
        created_at = _parse_datetime(meta.get("created_at"), "created_at")
        updated_at = _parse_datetime(meta.get("updated_at"), "updated_at")
        tool_ids = meta.get("tool_ids", [])
        if not isinstance(project_id, str) or not project_id:
            raise StorageFormatError("'project_id' must be a non-empty string")
        if not isinstance(name, str) or not name:
            raise StorageFormatError("'name' must be a non-empty string")
        if not isinstance(tool_ids, list) or not all(isinstance(t, str) and t for t in tool_ids):
            raise StorageFormatError("'tool_ids' must be a list of strings")

        extra = {k: v for k, v in meta.items() if k not in {"project_id", "name", "created_at", "updated_at", "tool_ids"}}
        tools: list[Tool] = [self._load_tool(project_dir, tool_id) for tool_id in tool_ids]
        return Project(
            project_id=project_id,
            name=name,
            created_at=created_at,
            updated_at=updated_at,
            tools=tools,
            extra=extra,
        )

    def save_project(self, project_dir: Path, project: Project) -> None:
        project_dir = project_dir.expanduser().resolve()
        project.updated_at = self.clock.now()
        payload: dict[str, Any] = {
            "project_id": project.project_id,
            "name": project.name,
            "created_at": project.created_at.isoformat(),
            "updated_at": project.updated_at.isoformat(),
            "tool_ids": project.tool_ids(),
        }
        payload.update(project.extra)
        _atomic_write_json(project_dir / "pmcc.json", payload)
        logger.debug("Saved project metadata to %s", project_dir / "pmcc.json")

    def create_tool(self, project_dir: Path, project: Project, request: CreateToolRequest) -> Tool:
        template = self.templates.get(request.template_id)
        tool = Tool(
            tool_id=new_uuid(),
            template_id=template.template_id,
            name=request.name_override or template.name,
            schema_fields=template.fields,
            entries=[],
        )
        project.tools.append(tool)
        self.save_tool(project_dir, tool)
        self.save_project(project_dir, project)
        logger.info("Created tool %s (%s)", tool.name, tool.tool_id)
        return tool

    def save_tool(self, project_dir: Path, tool: Tool) -> None:
        project_dir = project_dir.expanduser().resolve()
        tool_path = project_dir / "tools" / f"{tool.tool_id}.json"
        payload: dict[str, Any] = {
            "tool_id": tool.tool_id,
            "template_id": tool.template_id,
            "name": tool.name,
            "schema": {"fields": [asdict(f) for f in tool.schema_fields]},
            "entries": [self._entry_to_dict(e) for e in tool.entries],
        }
        payload.update(tool.extra)
        _atomic_write_json(tool_path, payload)
        logger.debug("Saved tool to %s", tool_path)

    def delete_tool(self, project_dir: Path, project: Project, tool_id: str) -> None:
        project_dir = project_dir.expanduser().resolve()
        tool_path = project_dir / "tools" / f"{tool_id}.json"
        if tool_path.exists():
            tool_path.unlink()
        project.tools = [t for t in project.tools if t.tool_id != tool_id]
        self.save_project(project_dir, project)
        logger.info("Deleted tool %s", tool_id)

    def _load_tool(self, project_dir: Path, tool_id: str) -> Tool:
        tool_path = project_dir / "tools" / f"{tool_id}.json"
        if not tool_path.exists():
            raise ProjectNotFoundError(f"Missing tool file: {tool_path}")
        raw = json.loads(tool_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise StorageFormatError(f"Tool file {tool_path} must be an object")
        template_id = raw.get("template_id")
        name = raw.get("name")
        if not isinstance(template_id, str) or not template_id:
            raise StorageFormatError("'template_id' must be a non-empty string")
        if not isinstance(name, str) or not name:
            raise StorageFormatError("'name' must be a non-empty string")

        schema = raw.get("schema")
        if not isinstance(schema, dict) or "fields" not in schema:
            raise StorageFormatError("Tool 'schema.fields' is required")
        raw_fields = schema.get("fields")
        if not isinstance(raw_fields, list) or not raw_fields:
            raise StorageFormatError("Tool 'schema.fields' must be a non-empty list")
        schema_fields: list[SchemaField] = []
        for idx, f in enumerate(raw_fields):
            if not isinstance(f, dict):
                raise StorageFormatError(f"schema.fields[{idx}] must be an object")
            field_id = f.get("field_id")
            field_type = f.get("type")
            label = f.get("label")
            required = bool(f.get("required", False))
            choices = f.get("choices")
            if not isinstance(field_id, str) or not field_id:
                raise StorageFormatError("schema field_id must be a non-empty string")
            if not isinstance(field_type, str) or not field_type:
                raise StorageFormatError("schema type must be a non-empty string")
            if not isinstance(label, str) or not label:
                raise StorageFormatError("schema label must be a non-empty string")
            if choices is not None:
                if not isinstance(choices, list) or not all(isinstance(c, str) and c for c in choices):
                    raise StorageFormatError("schema choices must be a list of strings")
                choices_tuple: tuple[str, ...] | None = tuple(choices)
            else:
                choices_tuple = None
            schema_fields.append(
                SchemaField(
                    field_id=field_id,
                    type=field_type,
                    label=label,
                    required=required,
                    choices=choices_tuple,
                )
            )

        entries_raw = raw.get("entries", [])
        if not isinstance(entries_raw, list):
            raise StorageFormatError("'entries' must be a list")
        entries: list[Entry] = [self._load_entry(e, idx) for idx, e in enumerate(entries_raw)]

        extra = {
            k: v
            for k, v in raw.items()
            if k not in {"tool_id", "template_id", "name", "schema", "entries"}
        }
        return Tool(
            tool_id=tool_id,
            template_id=template_id,
            name=name,
            schema_fields=tuple(schema_fields),
            entries=entries,
            extra=extra,
        )

    def _load_entry(self, raw: Any, idx: int) -> Entry:
        if not isinstance(raw, dict):
            raise StorageFormatError(f"entries[{idx}] must be an object")
        entry_id = raw.get("entry_id")
        if not isinstance(entry_id, str) or not entry_id:
            raise StorageFormatError("entry_id must be a non-empty string")
        created_at = _parse_datetime(raw.get("created_at"), "created_at")
        updated_at = _parse_datetime(raw.get("updated_at"), "updated_at")
        fields = raw.get("fields", {})
        if not isinstance(fields, dict):
            raise StorageFormatError("fields must be an object")
        extra = {k: v for k, v in raw.items() if k not in {"entry_id", "created_at", "updated_at", "fields"}}
        return Entry(entry_id=entry_id, created_at=created_at, updated_at=updated_at, fields=fields, extra=extra)

    def _entry_to_dict(self, entry: Entry) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "entry_id": entry.entry_id,
            "created_at": entry.created_at.isoformat(),
            "updated_at": entry.updated_at.isoformat(),
            "fields": entry.fields,
        }
        payload.update(entry.extra)
        return payload

