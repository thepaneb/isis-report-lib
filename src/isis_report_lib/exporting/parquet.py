"""Parquet writer for one collected table (needs the optional pyarrow)."""

from __future__ import annotations

from typing import Any

from isis_report_lib.models import Table


def write_parquet(tables: list[Table], stream: Any = None, table: str | None = None) -> None:
    """Write one collected table as Parquet to ``stream``.

    ``table`` selects the table by key (default: the first one). Requires the
    optional ``[arrow]`` extra (pyarrow).
    """
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as e:
        raise ImportError("Parquet export requires the 'arrow' extra: pip install isis-report-lib[arrow]") from e
    if stream is None:
        raise ValueError("write_parquet requires a binary stream")
    if not tables:
        raise ValueError("Parquet export needs at least one table")
    selected = tables[0]
    if table is not None:
        matches = [item for item in tables if item.key == table]
        if not matches:
            raise ValueError(f"Unknown table for Parquet export: {table!r}")
        selected = matches[0]
    arrow_table = pa.Table.from_pylist(selected.rows)
    pq.write_table(arrow_table, stream)
