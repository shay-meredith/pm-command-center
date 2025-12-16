from __future__ import annotations

from datetime import datetime, timezone

from pmcc.domain.models import Entry
from pmcc.domain.query import SortSpec, sort_entries


def test_sort_entries_by_date_asc() -> None:
    base = datetime(2025, 12, 16, 12, 0, tzinfo=timezone.utc)
    e1 = Entry(entry_id="1", created_at=base, updated_at=base, fields={"due_date": "2025-12-20"})
    e2 = Entry(entry_id="2", created_at=base, updated_at=base, fields={"due_date": "2025-12-18"})
    e3 = Entry(entry_id="3", created_at=base, updated_at=base, fields={})
    sorted_entries = sort_entries([e1, e2, e3], SortSpec(field_id="due_date", direction="asc"))
    assert [e.entry_id for e in sorted_entries] == ["2", "1", "3"]

