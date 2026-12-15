"""JSON dataset writer (tables, summary and selected metadata)."""

from __future__ import annotations

import json
from typing import Any

from isis_report_lib.models import Table

_META_KEYS = ("title", "sub_title", "locale", "currency", "direction")


def render_json(tables: list[Table], summaries: list[tuple[str, Any, str]], meta: dict[str, Any] | None = None) -> str:
    """Render tables + summary as a JSON document (raw values, masks included)."""
    meta = meta or {}
    document = {
        "meta": {key: meta[key] for key in _META_KEYS if meta.get(key) is not None},
        "tables": [
            {
                "key": table.key,
                "columns": [{"key": column.key, "label": column.label, "mask": column.mask} for column in table.columns],
                "rows": table.rows,
                "totals": sorted(table.total_rows),
            }
            for table in tables
        ],
        "summary": [{"label": label, "value": value, "mask": mask} for label, value, mask in summaries],
    }
    return json.dumps(document, ensure_ascii=False, default=str, indent=2) + "\n"
