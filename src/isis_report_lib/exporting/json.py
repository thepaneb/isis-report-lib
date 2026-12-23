"""JSON dataset writer (tables, summary and selected metadata)."""

from __future__ import annotations

import io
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


def write_jsonl(
    tables: list[Table],
    summaries: list[tuple[str, Any, str]],
    meta: dict[str, Any] | None = None,
    stream: Any = None,
) -> None:
    """Write tables + summary as JSON Lines to ``stream`` (one object per line)."""
    if stream is None:
        raise ValueError("write_jsonl requires a text stream")
    meta = meta or {}
    header = {key: meta[key] for key in _META_KEYS if meta.get(key) is not None}
    if header:
        stream.write(json.dumps({"meta": header}, ensure_ascii=False, default=str) + "\n")
    for table in tables:
        for row in table.rows:
            stream.write(json.dumps({"table": table.key, "row": row}, ensure_ascii=False, default=str) + "\n")
    for label, value, mask in summaries:
        summary = {"label": label, "value": value, "mask": mask}
        stream.write(json.dumps({"summary": summary}, ensure_ascii=False, default=str) + "\n")


def render_jsonl(tables: list[Table], summaries: list[tuple[str, Any, str]], meta: dict[str, Any] | None = None) -> str:
    """Render tables + summary as JSON Lines (one object per line, for streaming)."""
    out = io.StringIO()
    write_jsonl(tables, summaries, meta, out)
    return out.getvalue()
