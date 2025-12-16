from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from pmcc.domain.models import Entry


@dataclass(frozen=True, slots=True)
class SortSpec:
    field_id: str
    direction: str = "asc"  # "asc" or "desc"


def sort_entries(entries: list[Entry], sort: SortSpec | None) -> list[Entry]:
    if sort is None:
        return list(entries)

    reverse = sort.direction.lower() == "desc"

    def key(entry: Entry) -> tuple[int, Any]:
        value = entry.fields.get(sort.field_id)
        if value is None:
            return (1, "")
        if isinstance(value, str):
            # Date / datetime strings sort by parsed value when possible.
            try:
                if len(value) == 10 and value[4] == "-" and value[7] == "-":
                    return (0, date.fromisoformat(value))
                return (0, datetime.fromisoformat(value))
            except ValueError:
                return (0, value.lower())
        if isinstance(value, (int, float, bool)):
            return (0, value)
        if isinstance(value, list):
            return (0, ",".join(str(v) for v in value).lower())
        return (0, str(value).lower())

    return sorted(entries, key=key, reverse=reverse)

