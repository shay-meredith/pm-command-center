from __future__ import annotations

from pathlib import Path

import pytest

from pmcc.domain.templates import TemplateRegistry, TemplateValidationError, validate_template


def test_validate_template_rejects_duplicate_field_ids() -> None:
    with pytest.raises(TemplateValidationError):
        validate_template(
            {
                "template_id": "t",
                "name": "T",
                "schema": {
                    "fields": [
                        {"field_id": "a", "label": "A", "type": "text"},
                        {"field_id": "a", "label": "A2", "type": "text"},
                    ]
                },
            }
        )


def test_registry_loads_repo_templates() -> None:
    templates_dir = Path(__file__).resolve().parents[1] / "templates"
    registry = TemplateRegistry.load_from_dir(templates_dir)
    assert {"raid_log", "comms_log", "decisions_log", "actions_log"} <= set(registry.templates)

