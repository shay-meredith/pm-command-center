# Project Management Command Center (Textual) — spec.md

## 1) Summary

Build a **local-first TUI “command center”** for project management using **Textual** (Python).  
Users can **create/open a project**, **add tools** (RAID log, Comms log, etc.) from **templates**, and then **add/edit entries** in those tools. A **Hub view** provides:

- Tabs to quickly browse each tool
- Global text search across tools
- Cross-tool filters on key fields
- A “deep dive” Tool view optimized for editing

Design priorities:

1. **Works first** (small, cohesive core)
2. **Testable** (unit + UI tests from day 1)
3. **Simple tech** (minimal dependencies, clear boundaries)
4. **Expandable** (templates + iterative scaffolding)

---

## 2) Goals

- Create or open a project stored locally on disk.
- In a project, create one or more **tools** from a list of **templates**.
- Add, edit, and delete entries within a tool.
- Provide a **Hub** experience that supports:
  - quick browsing via tabs
  - global search across tools and entries
  - filtering by key fields (status/owner/date/etc.)
- Provide a **Tool Detail** experience for focused editing.
- Thorough testing (data layer + domain logic + UI flows).

---

## 3) Non-goals (initially)

- Multi-user collaboration / networking
- Cloud sync
- Role-based access / auth
- Complex workflow automation or notifications
- Full-text search engines
- Plugin loading from arbitrary Python packages (keep templates data-only at first)

---

## 4) Users & Primary Flows

### 4.1 Personas
- **Project Owner / PM**: keeps RAID, decisions, comms, action items up to date.
- **Contributor**: updates assigned actions/risks/notes during meetings.

### 4.2 Core flows
1. **Create Project**
   - Pick folder / name
   - App initializes project structure
2. **Open Project**
   - Choose existing project folder
   - App loads tools and entries
3. **Add Tool from Template**
   - Select template (RAID, Comms, Decisions, Actions…)
   - Tool created with schema + default views
4. **Hub Browse**
   - Tab per tool (+ Search tab)
   - Quick filters and search
   - Jump into tool detail
5. **Tool Detail Edit**
   - Table list of entries
   - Create/edit form
   - Save to disk

---

## 5) Technical constraints & principles

- **Python 3.11+**
- **Textual** for UI
- Prefer **standard library** for everything else:
  - Storage: `json`, `pathlib`, `uuid`, `datetime`
  - Optional later: `sqlite3` (stdlib) if needed
- Avoid adding dependencies unless they provide clear leverage.
- Design for **deterministic tests**:
  - No hidden global state
  - Time/date injected or controlled

---

## 6) Project Structure (repo)

```
pmcc/
  pmcc/
    __init__.py
    app.py                 # Textual App and screen routing
    screens/
      hub.py               # Hub screen (tabs, global search/filter)
      tool_detail.py       # Tool detail screen (table + edit forms)
      project_picker.py    # Create/open project screen
    domain/
      models.py            # dataclasses for Project/Tool/Entry
      templates.py         # template registry + validation
      query.py             # search + filter logic
    storage/
      repo.py              # persistence interface + JSON implementation
      json_store.py        # filesystem store (project folder)
    ui/
      widgets.py           # reusable widgets (filter bar, entry form)
      formatters.py        # field formatting, status colors, etc.
    util/
      time.py              # clock abstraction
      ids.py               # uuid helpers
  templates/
    raid_log.json
    comms_log.json
    decisions_log.json
    actions_log.json
  tests/
    test_repo_json_store.py
    test_templates_validation.py
    test_query_search_filter.py
    test_app_smoke.py
    test_hub_navigation.py
    test_tool_edit_flow.py
  pyproject.toml
  README.md
  spec.md
```

---

## 7) Data model

### 7.1 High-level entities

- **Project**
  - `project_id` (uuid)
  - `name`
  - `created_at`
  - `updated_at`
  - `tools[]` (Tool definitions + entry lists)

- **Tool**
  - `tool_id` (uuid)
  - `template_id` (string)
  - `name` (string; default from template)
  - `schema` (fields + types)
  - `entries[]`

- **Entry**
  - `entry_id` (uuid)
  - `created_at`
  - `updated_at`
  - `fields` (dict[str, Any]) constrained by schema

### 7.2 Schema field types (v0)
Keep types minimal and predictable:

- `text` (string)
- `choice` (string; must be one of `choices`)
- `bool` (true/false)
- `date` (ISO `YYYY-MM-DD`)
- `datetime` (ISO 8601)
- `tags` (list[str])
- `int` (integer)
- `float` (float)

> Validation happens at domain layer before persistence.

---

## 8) On-disk storage format (simple, explicit)

Local project folder layout:

```
my_project/
  pmcc.json                # project metadata
  tools/
    <tool_id>.json         # tool definition + entries
```

### 8.1 `pmcc.json`
```json
{
  "project_id": "uuid",
  "name": "My Project",
  "created_at": "2025-12-15T21:00:00-05:00",
  "updated_at": "2025-12-15T21:00:00-05:00",
  "tool_ids": ["uuid", "uuid"]
}
```

### 8.2 `<tool_id>.json`
```json
{
  "tool_id": "uuid",
  "template_id": "raid_log",
  "name": "RAID Log",
  "schema": { "fields": [ ... ] },
  "entries": [
    {
      "entry_id": "uuid",
      "created_at": "2025-12-15T21:10:00-05:00",
      "updated_at": "2025-12-15T21:10:00-05:00",
      "fields": { "title": "Risk: vendor delay", "status": "Open", ... }
    }
  ]
}
```

### 8.3 Storage rules
- Writes are **atomic**: write to temp file then rename.
- On load, tolerate unknown fields (forward-compatible), but validate required fields.
- A `repo.py` interface isolates storage so we can switch to `sqlite3` later if needed.

---

## 9) Templates

Templates are **data-only JSON** shipped in `templates/`.  
A template defines:

- `template_id`
- human-friendly `name`
- `schema.fields[]`
- optional `default_filters` and `default_sort`
- `hub_columns` (fields to show in Hub tab preview)
- `detail_columns` (fields to show in tool table)
- `entry_form` layout hints (field grouping/order)

### 9.1 Example template fields (RAID)
- `type`: choice of `Risk`, `Assumption`, `Issue`, `Dependency`
- `title`: text
- `description`: text
- `status`: choice (`Open`, `Mitigating`, `Closed`)
- `owner`: text
- `impact`: choice (`Low`, `Medium`, `High`)
- `due_date`: date
- `tags`: tags

### 9.2 Template validation
On app start:
- Load all templates
- Validate required keys and field definitions
- Fail fast with a clear error if template files are invalid

---

## 10) UI/UX design (Textual)

### 10.1 Screens

1. **Project Picker Screen**
   - Create new project (folder path + name)
   - Open existing project (folder picker + validation)

2. **Hub Screen (default after open)**
   - Header: project name + status area
   - `TabbedContent`:
     - One tab per tool (e.g. RAID, Comms)
     - A **Search** tab (global)
   - Shared controls:
     - Search input (optional global)
     - Filter bar (field dropdown + operator + value)
     - Scope toggle: current tool vs all tools
   - Tool tab content:
     - Read-only-ish table preview (fast scan)
     - Enter opens Tool Detail on selected row
   - Search tab:
     - Results table (tool + entry summary)
     - Jump to tool/entry

3. **Tool Detail Screen**
   - Table view of entries with sortable columns
   - Commands:
     - `n` new entry
     - `e` edit selected
     - `d` delete selected (with confirm)
     - `/` focus search within tool
     - `esc` return to Hub
   - Entry editor:
     - Modal or side panel form driven by schema
     - Validation messages inline

### 10.2 Key bindings (initial)
- `ctrl+p`: project picker
- `tab` / `shift+tab`: switch focus
- `ctrl+f`: focus search
- `enter`: open selection (tool detail or edit)
- `n`: new entry
- `e`: edit
- `d`: delete
- `esc`: back/close modal

### 10.3 Accessibility & ergonomics
- Keyboard-first navigation
- No mandatory mouse interactions
- Clear status line for errors and save confirmations

---

## 11) Search & filtering

### 11.1 Search (v0)
- Simple case-insensitive substring search over:
  - all `text` fields
  - choice values
  - tags
- Results include:
  - tool name
  - entry title/summary
  - highlighted match (nice-to-have later)

### 11.2 Filtering (v0)
- Filter operators depend on field type:
  - `text`: contains, equals
  - `choice`: equals
  - `bool`: is true/false
  - `date/datetime`: before, after, on
  - `tags`: contains
  - numbers: <, <=, =, >=, >
- Cross-tool filtering uses only fields that exist in each tool;
  missing fields are treated as non-matching unless user selects “ignore missing”.

### 11.3 Implementation approach
- Load all tools/entries into memory for the current project.
- Apply search/filter functions in the domain layer (`domain/query.py`).
- Keep it simple; optimize later only if needed.

---

## 12) Architecture

### 12.1 Layers
- **UI (Textual)**: screens and widgets, no persistence logic.
- **Domain**: dataclasses, validation, template parsing, query/filter logic.
- **Storage**: repository interface and JSON file implementation.

### 12.2 Repository interface (example)
- `create_project(path, name) -> Project`
- `load_project(path) -> Project`
- `save_project(project) -> None`
- `create_tool(project, template_id, name_override=None) -> Tool`
- `save_tool(tool) -> None`
- `delete_tool(tool_id) -> None`

This separation enables:
- unit tests that run without Textual
- UI tests that use a fake/in-memory repo if desired

---

## 13) Error handling & resiliency

- On disk read errors:
  - show error banner and allow returning to Project Picker
- On validation errors in forms:
  - block save and display field-specific messages
- On template errors:
  - fail at startup with a clear message (templates are developer-owned in-repo)
- Backups (nice-to-have):
  - optional `.bak` file on each save (later milestone)

---

## 14) Testing strategy (thorough, simple)

### 14.1 Test pyramid
1. **Domain unit tests (fast)**
   - template parsing & validation
   - entry validation
   - search/filter logic
2. **Storage tests**
   - create/load/save round trips using temp dirs
   - atomic write behavior (best-effort)
3. **UI tests**
   - smoke test app boots with minimal project
   - navigate Hub -> Tool Detail -> add entry -> verify persisted

### 14.2 Frameworks
- Use **pytest** + **pytest-asyncio** (dev-only deps).
- Follow **Textual’s testing approach**:
  - Write UI tests as `async def` tests marked for asyncio (or configured via `asyncio_mode = auto`).
  - Drive the app with **Textual’s built-in test harness** (`App.run_test()` + Pilot).
  - Prefer assertions on widget state / DOM queries for behavior; optionally add snapshot tests later for layout regressions.
  - Use `run_test(size=(...))` to stabilize layout-dependent tests and `pilot.pause()` to allow async UI updates to settle.
- Use `tempfile.TemporaryDirectory()` (or `tmp_path`) for filesystem isolation.
- Provide a `Clock` abstraction so tests can control time.

**Dev-only dependencies**
- Add `pytest` and `pytest-asyncio` as development-only dependencies in `pyproject.toml` (e.g., an optional `dev` extra / dev dependency group).
- Configure pytest in `pyproject.toml` (`[tool.pytest.ini_options]`), including `testpaths = ["tests"]` and `asyncio_mode = "auto"` (pytest-asyncio).

### 14.3 Minimum required UI tests (v0)
- Open project -> Hub renders tool tabs
- Create tool from template -> appears as new tab
- Add entry -> entry appears in tool table and saved to disk
- Edit entry -> updates persist
- Global search -> returns expected results

---

## 15) Security & privacy

- All data is local files.
- No telemetry.
- No network calls.
- Project folder contains all data; user can back up or version control it.

---

## 16) Iterative delivery plan

### Milestone 0 — Repo skeleton + “Hello Textual” (same day)
- App boots into Project Picker screen.
- Templates load + validate on startup.
- Basic `pytest` scaffolding runs in CI/local.

**Exit criteria**
- `python -m pmcc` opens UI
- `pytest` passes

---

### Milestone 1 — Project create/open + JSON store (core foundation)
- Implement JSON store with atomic saves.
- Create project folder + `pmcc.json`.
- Open project + load metadata.

**Exit criteria**
- Storage round-trip tests pass
- App can create/open a project from UI

---

### Milestone 2 — Tool creation from template (minimum useful)
- Template registry lists available templates.
- “Add Tool” action in Hub:
  - choose template
  - create tool file
  - new tab appears

**Exit criteria**
- Tool appears on disk and in UI
- Tests cover template->tool instantiation

---

### Milestone 3 — Add/edit entries (minimum viable PM usefulness)
- Tool Detail screen with entry table.
- Entry editor modal panel:
  - generate form from schema
  - validate fields
  - save entry

**Exit criteria**
- Add/edit/delete entry works
- UI test covers add/edit flow end-to-end

---

### Milestone 4 — Hub tabs + fast browsing
- Hub tab per tool with table preview.
- Selecting entry opens Tool Detail at that entry.
- Quick sort by default template rules.

**Exit criteria**
- Smooth navigation Hub <-> Tool Detail
- Smoke tests cover navigation

---

### Milestone 5 — Global search + filters (command center feel)
- Global search across tools and entries.
- Filter bar supports basic operators and field types.
- Search results jump to tool/entry.

**Exit criteria**
- Unit tests for query logic
- UI test for global search

---

### Milestone 6 — Quality passes (still simple)
- Undo/confirm flows (delete confirm, dirty form prompt)
- Better error banners
- Optional: export/import CSV per tool (stdlib `csv`)

**Exit criteria**
- Stable UX, fewer sharp edges
- Good test coverage on edge cases

---

### Milestone 7+ — Extensions (only after core is solid)
- Per-tool custom views (kanban-ish list for actions)
- Saved filters / views per project
- Backup/restore
- Optional switch to `sqlite3` for scale (stdlib)

---

## 17) Initial tool templates (v0 set)

1. **RAID Log** (`raid_log`)
2. **Comms Log** (`comms_log`)
3. **Decisions Log** (`decisions_log`)
4. **Actions Log** (`actions_log`)

> Keep templates small, widely useful, and test them heavily.

---

## 18) Definition of Done (for each milestone)

- Feature works via keyboard in the UI.
- Domain + storage have unit tests.
- UI has at least one flow test for the milestone.
- No new dependency added without justification.
- Data is forward compatible (unknown keys tolerated).
- Clear errors surfaced to the user.

---

## 19) Open questions (decide early, keep defaults)

- Should a “Project” support multiple folders (attachments)? (Default: no; store paths later)
- Should tools support per-entry attachments/links? (Default: URLs only in v0)
- Do we need a “Field type: person/owner” beyond text? (Default: text)
- Should project allow renaming tools? (Default: yes, stored in tool file)
- How strict should schema validation be on load? (Default: warn + preserve unknown fields)

---
