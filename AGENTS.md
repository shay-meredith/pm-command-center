# Codex Agent Instructions (pm-command-center / pmcc)

You are operating this repo via **Codex CLI**. Your job is to autonomously build the project described in `spec.md` end-to-end, with strong tests, clean Git history, and good logging for debugging. Do not ask the user questions unless you are genuinely blocked.

## Ground rules

- Treat `spec.md` as the source of truth. Implement it iteratively by milestone (0 → 6).
- Prefer **small, cohesive increments** over big-bang changes.
- Never “fake” functionality or tests (no placeholder assertions, no bypassing UI logic, no `pass`-based scaffolds that claim success).
- Keep dependencies minimal; justify each new dependency in the commit message and (if relevant) `README.md`.
- Determinism: avoid hidden globals, inject time/IDs where needed, make tests reliable and repeatable.

## How to work (loop)

Repeat this loop until the spec is complete:

1. **Re-read the relevant section(s)** of `spec.md` for the next milestone.
2. **Write/extend tests first** for domain/storage, then UI flows.
3. Implement the minimum code to make tests pass.
4. Run the full test suite locally (`pytest`) and ensure it’s green.
5. Commit with a clear message (see Git rules below).

If you hit a dead end or introduce a serious bug/regression:

- Use Git to revert or reset back to the last green commit, then try a different approach.
- Do not keep piling changes on top of failing behavior.

## Testing expectations

### Required test layers (keep them all healthy)

- **Domain unit tests**: template parsing/validation, entry validation, query/search/filter logic.
- **Storage tests**: temp-dir round trips, atomic write behavior (best-effort), forward-compatible loads.
- **UI tests**: Textual `run_test()` + Pilot flows for milestone exit criteria.

### Test hygiene

- Tests must assert real behavior (state, on-disk files, widget content), not just “no exceptions”.
- Avoid sleeps; prefer Textual test harness primitives (`pilot.pause()` only when necessary).
- Stabilize UI tests with explicit `run_test(size=(...))` and targeted DOM queries.
- Keep tests fast; isolate filesystem via `tmp_path` / `TemporaryDirectory`.

### Commands (preferred)

- Run: `python -m pmcc`
- Tests: `pytest -q`
- Targeted tests while iterating: `pytest -q tests/test_<area>.py -k <pattern>`

If dependencies are missing and require network access, request approval once and install via the project’s package manager (prefer standard Python tooling; keep it simple).

## Git workflow (must follow)

### Commit cadence

- Commit **frequently**: each meaningful, test-green step (often multiple commits per milestone).
- Never commit failing tests on `main`.
- Before each commit: review `git diff`, run `pytest`, and ensure working tree is clean aside from intended changes.

### Commit messages

Use imperative, scoped messages. Examples:

- `bootstrap: add Textual app skeleton`
- `templates: validate schema on startup`
- `storage: atomic JSON save/load round-trip`
- `ui: hub tab navigation smoke test`

### Rollback strategy

- Prefer `git revert` for backing out merged/committed mistakes.
- For local experimentation that went wrong, `git reset --hard <last-green>` is acceptable.
- If you must rewrite history, do it only when the branch is local and you haven’t asked the user to review/merge anything.

## Logging & debuggability (required early)

Set up logging so you can debug failures via both tests and runtime:

- Use stdlib `logging` (no extra deps).
- Configure a **console handler** (for TUI run and tests) and an optional **file handler** (e.g., `./.pmcc/logs/pmcc.log` or within the project folder).
- Include context in logs: project path, tool/template IDs, screen transitions, storage reads/writes, validation failures.
- In tests, capture logs (`caplog`) when asserting important error paths.

Avoid noisy logs in normal runs; use `INFO` for key lifecycle events and `DEBUG` for detailed traces.

## Architecture constraints (keep boundaries clean)

Match the layering in `spec.md`:

- `pmcc/domain/`: pure logic, dataclasses, validation, query.
- `pmcc/storage/`: repository interface + JSON implementation; no Textual imports.
- `pmcc/screens/` + `pmcc/ui/`: Textual UI; no direct filesystem I/O (go through repo).

Keep UI testable by allowing a fake/in-memory repo where helpful.

## Definition of Done (per milestone)

Do not declare a milestone complete until:

- Feature works via keyboard in the UI.
- Domain/storage tests exist and pass.
- At least one UI flow test exists and passes.
- No unjustified dependencies were added.

## Non-negotiables

- No network calls at runtime.
- No “TODO-driven” shipping; if something is required by the spec, implement it or explicitly defer it with a tracked test/issue and do not claim completion.
- Keep the repo runnable for a fresh checkout: `pytest` and `python -m pmcc` should work with documented setup steps.

