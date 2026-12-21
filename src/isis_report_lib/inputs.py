"""Payload builders from external data sources (pandas, Polars, Arrow, DuckDB, CSV, JSON).

These helpers convert foreign shapes into the library's payload dicts, ready
for ``generate_pdf`` / ``generate_xlsx`` / ``generate_csv``::

    from isis_report_lib.inputs import from_dataframe
    generate_pdf(from_dataframe(df, meta={"title": "Sales"}))
"""

import copy
import csv as csv_module
import json
import math
import re
import zipfile
from importlib import import_module
from pathlib import Path
from typing import Any, TextIO, TypedDict

from isis_report_lib.errors import InputError


def _require_pandas():
    """Import pandas lazily so it stays an optional dependency."""
    try:
        import pandas

        return pandas
    except ImportError as e:
        raise ImportError("DataFrame input requires the 'pandas' extra: pip install isis-report-lib[pandas]") from e


def _clean_value(value: Any, pd: Any) -> Any:
    """Normalize one cell: NaN/NaT/None -> None, pandas Timestamp -> datetime."""
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    timestamp_type = getattr(pd, "Timestamp", None)
    if timestamp_type is not None and isinstance(value, timestamp_type):
        return value.to_pydatetime()
    return value


def _require_polars():
    """Import polars lazily so it stays an optional dependency."""
    try:
        return import_module("polars")
    except ImportError as e:
        raise ImportError("Polars DataFrame input requires the 'polars' extra: pip install isis-report-lib[polars]") from e


def _clean_polars_value(value: Any) -> Any:
    """Normalize one Polars cell: NaN/NaT/None -> None; date/datetime/time pass through."""
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _require_arrow():
    """Import pyarrow lazily so it stays an optional dependency."""
    try:
        return import_module("pyarrow")
    except ImportError as e:
        raise ImportError("Arrow input requires the 'arrow' extra: pip install isis-report-lib[arrow]") from e


def _clean_arrow_value(value: Any) -> Any:
    """Normalize one Arrow cell: NaN/None -> None; dates/datetimes pass through."""
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _require_duckdb():
    """Import duckdb lazily so it stays an optional dependency."""
    try:
        return import_module("duckdb")
    except ImportError as e:
        raise ImportError("DuckDB input requires the 'duckdb' extra: pip install isis-report-lib[duckdb]") from e


def _clean_duckdb_value(value: Any) -> Any:
    """Normalize one DuckDB cell: NaN/None -> None; dates/decimals pass through."""
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _clean_dbapi_value(value: Any) -> Any:
    """Normalize one DB-API cell: NaN/None -> None; dates/decimals pass through."""
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def _dbapi_cursor(source: Any) -> tuple[Any, bool]:
    """Return ``(cursor, owned)``; a connection owns a fresh cursor, a cursor is used as-is."""
    if hasattr(source, "cursor") and not hasattr(source, "fetchall"):
        return source.cursor(), True
    return source, False


def from_dataframe(df: Any, meta: dict[str, Any] | None = None, layout: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a payload from a ``pandas.DataFrame`` (columns become fields)."""
    pd = _require_pandas()
    records = [{str(key): _clean_value(value, pd) for key, value in row.items()} for row in df.to_dict("records")]
    return _with_meta_layout({"data": records}, meta, layout)


def from_polars(df: Any, meta: dict[str, Any] | None = None, layout: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a payload from a ``polars.DataFrame`` (columns become fields)."""
    _require_polars()
    records = [{str(key): _clean_polars_value(value) for key, value in row.items()} for row in df.to_dicts()]
    return _with_meta_layout({"data": records}, meta, layout)


def from_arrow(table: Any, meta: dict[str, Any] | None = None, layout: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build a payload from a PyArrow ``Table`` or ``RecordBatch``.

    Columns become fields; nulls and ``NaN`` become ``None``. Dates, datetimes
    and decimals pass through unchanged. Requires the optional ``[arrow]``
    extra (``pyarrow``). Input builders are synchronous by design.
    """
    _require_arrow()
    try:
        records = table.to_pylist()
    except AttributeError as e:
        raise InputError("Arrow input must be a pyarrow Table or RecordBatch", field="table") from e
    rows = [{str(key): _clean_arrow_value(value) for key, value in row.items()} for row in records]
    return _with_meta_layout({"data": rows}, meta, layout)


def from_duckdb(
    source: Any,
    query: str | None = None,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a payload from a DuckDB connection + SQL query, or a relation.

    Pass a connection and a query (``from_duckdb(conn, "SELECT ...")``) or an
    already-built relation (``from_duckdb(conn.table("sales"))``). Columns come
    from the result metadata; nulls and ``NaN`` become ``None``. Requires the
    optional ``[duckdb]`` extra. Input builders are synchronous by design.
    """
    _require_duckdb()
    if query is not None:
        if not isinstance(query, str) or not query.strip():
            raise InputError("Invalid DuckDB query (expected a non-empty SQL string)", field="query")
        execute = getattr(source, "execute", None)
        if execute is None:
            raise InputError("from_duckdb query requires a DuckDB connection with execute()", field="source")
        result = execute(query)
    else:
        result = source
    description = getattr(result, "description", None)
    if description:
        columns = [str(column[0]) for column in description]
    else:
        columns = [str(column) for column in (getattr(result, "columns", None) or [])]
    if not columns:
        raise InputError("DuckDB result has no column metadata", field="duckdb")
    rows = []
    for row in result.fetchall():
        if len(row) != len(columns):
            raise InputError("DuckDB row width does not match the result columns", field="rows")
        rows.append({column: _clean_duckdb_value(value) for column, value in zip(columns, row, strict=True)})
    return _with_meta_layout({"data": rows}, meta, layout)


def from_dbapi(
    source: Any,
    query: str | None = None,
    parameters: Any = None,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a payload from a DB-API connection or cursor.

    Pass a connection plus SQL (``from_dbapi(conn, "SELECT ...", (value,))``),
    or a cursor that was already executed (``from_dbapi(cursor)``). Columns come
    from ``cursor.description``; nulls and ``NaN`` become ``None``. A cursor
    created from a connection is closed; a caller-owned cursor is left open.
    Input builders are synchronous by design.
    """
    cursor, owned = _dbapi_cursor(source)
    try:
        if not hasattr(cursor, "execute") or not hasattr(cursor, "fetchall"):
            raise InputError("DB-API input must be a connection or cursor", field="source")
        if query is not None:
            if not isinstance(query, str) or not query.strip():
                raise InputError("Invalid DB-API query (expected a non-empty SQL string)", field="query")
            if parameters is not None and not isinstance(parameters, (tuple, list, dict)):
                raise InputError("DB-API parameters must be a sequence or mapping", field="parameters")
            if parameters is None:
                cursor.execute(query)
            else:
                cursor.execute(query, parameters)
        description = getattr(cursor, "description", None)
        if not description:
            raise InputError("DB-API cursor has no result; pass a query or execute the cursor first", field="query")
        columns = [str(column[0]) for column in description]
        rows = []
        for row in cursor.fetchall():
            if len(row) != len(columns):
                raise InputError("DB-API row width does not match the result columns", field="rows")
            rows.append({column: _clean_dbapi_value(value) for column, value in zip(columns, row, strict=True)})
        return _with_meta_layout({"data": rows}, meta, layout)
    finally:
        if owned:
            cursor.close()


def from_csv(
    source: str | Path | Any,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    delimiter: str = ",",
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Build a payload from a CSV file (path or file object) with light type coercion."""
    from isis_report_lib.toon import ToonParser

    if not isinstance(delimiter, str) or len(delimiter) != 1:
        raise InputError(f"Invalid CSV delimiter (must be a single character): {delimiter!r}", field="delimiter")
    coerce = ToonParser._convert_value
    close = False
    if isinstance(source, (str, Path)):
        handle = open(source, encoding=encoding, newline="")
        close = True
    else:
        handle = source
    try:
        records = [
            {k: coerce(v) if isinstance(v, str) else v for k, v in row.items()}
            for row in csv_module.DictReader(handle, delimiter=delimiter)
        ]
    finally:
        if close:
            handle.close()
    return _with_meta_layout({"data": records}, meta, layout)


def from_excel(
    source: str | Path | Any,
    sheet: str | int | None = None,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    header_row: int = 1,
    limit: int | None = None,
) -> dict[str, Any]:
    """Build a payload from an Excel workbook (path or binary file object).

    ``sheet`` selects a sheet by name or index (default: the active sheet),
    ``header_row`` is the 1-based row with the column names and ``limit`` caps
    the data rows read (an early quota for large sheets). Empty rows are
    skipped, duplicate column names are suffixed and values keep their Excel
    types (numbers, dates, booleans, strings). Requires the optional ``[xlsx]``
    extra (openpyxl).
    """

    try:
        import openpyxl
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError as e:
        raise ImportError("Excel input requires the 'xlsx' extra: pip install isis-report-lib[xlsx]") from e

    if isinstance(header_row, bool) or not isinstance(header_row, int) or header_row < 1:
        raise InputError(f"Invalid header_row (must be a positive integer): {header_row!r}", field="header_row")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise InputError(f"Invalid limit (must be a positive integer): {limit!r}", field="limit")
    if sheet is not None and not isinstance(sheet, (str, int)):
        raise InputError(f"Invalid sheet (must be a name or index): {sheet!r}", field="sheet")

    close = False
    if isinstance(source, (str, Path)):
        handle = open(source, "rb")
        close = True
    else:
        handle = source
    try:
        try:
            workbook = openpyxl.load_workbook(handle, read_only=True, data_only=True)
        except (InvalidFileException, zipfile.BadZipFile, OSError, KeyError) as e:
            raise InputError(f"Cannot read the Excel workbook: {e}", field="workbook") from e
        try:
            worksheet: Any
            if sheet is None:
                worksheet = workbook.active
            elif isinstance(sheet, int):
                try:
                    worksheet = workbook.worksheets[sheet]
                except IndexError:
                    raise InputError(f"Sheet index out of range: {sheet!r}", field="sheet") from None
            else:
                try:
                    worksheet = workbook[sheet]
                except KeyError:
                    raise InputError(f"Sheet not found: {sheet!r}", field="sheet") from None
            if worksheet is None:
                raise InputError("The Excel workbook has no sheets", field="workbook")
            header: list[str] | None = None
            seen: dict[str, int] = {}
            records: list[dict[str, Any]] = []
            for index, row in enumerate(worksheet.iter_rows(values_only=True), start=1):
                if index < header_row:
                    continue
                if index == header_row:
                    header = []
                    for position, value in enumerate(row):
                        name = str(value) if value is not None and str(value).strip() else f"column_{position + 1}"
                        count = seen.get(name, 0) + 1
                        seen[name] = count
                        header.append(name if count == 1 else f"{name} ({count})")
                    continue
                if header is None or all(value is None for value in row):
                    continue
                if limit is not None and len(records) >= limit:
                    break
                record: dict[str, Any] = {}
                for position, name in enumerate(header):
                    value = row[position] if position < len(row) else None
                    record[name] = None if isinstance(value, float) and math.isnan(value) else value
                records.append(record)
        finally:
            workbook.close()
    finally:
        if close:
            handle.close()
    return _with_meta_layout({"data": records}, meta, layout)


def from_parquet(
    source: Any,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a payload from a Parquet file (path or binary file object).

    Columns become fields; nulls and ``NaN`` become ``None`` and dates,
    datetimes and decimals pass through. Requires the optional ``[arrow]``
    extra (pyarrow). Input builders are synchronous by design.
    """
    try:
        import pyarrow.parquet as parquet
    except ImportError as e:
        raise ImportError("Parquet input requires the 'arrow' extra: pip install isis-report-lib[arrow]") from e
    table = parquet.read_table(source)
    records = [{str(key): _clean_arrow_value(value) for key, value in row.items()} for row in table.to_pylist()]
    return _with_meta_layout({"data": records}, meta, layout)


def _markdown_cells(line: str) -> list[str]:
    """Split one Markdown table row on unescaped pipes."""
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]
    cells: list[str] = []
    current: list[str] = []
    escaped = False
    for char in text:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    cells.append("".join(current).strip())
    return cells


def _is_markdown_delimiter(line: str) -> bool:
    cells = _markdown_cells(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def _markdown_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    """(header, rows) for every GitHub-flavored table in the document."""
    lines = text.splitlines()
    tables: list[tuple[list[str], list[list[str]]]] = []
    index = 0
    while index < len(lines) - 1:
        if "|" in lines[index] and "|" in lines[index + 1] and _is_markdown_delimiter(lines[index + 1]):
            header = _markdown_cells(lines[index])
            rows: list[list[str]] = []
            index += 2
            while index < len(lines) and lines[index].strip() and "|" in lines[index]:
                rows.append(_markdown_cells(lines[index]))
                index += 1
            tables.append((header, rows))
        else:
            index += 1
    return tables


def from_markdown(
    source: str | Path | Any,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    table: int = 0,
    encoding: str = "utf-8",
    coerce: bool = True,
) -> dict[str, Any]:
    """Build a payload from the nth Markdown table of a document.

    ``source`` is a path or an opened text file object. The ``table`` index
    selects among several tables (default: the first). Cells are trimmed and,
    with ``coerce=True``, lightly converted to int/float/bool like
    :func:`from_csv`; duplicate column names are suffixed. Input builders are
    synchronous by design.
    """
    from isis_report_lib.toon import ToonParser

    if isinstance(table, bool) or not isinstance(table, int) or table < 0:
        raise InputError(f"Invalid table index (must be a non-negative integer): {table!r}", field="table")
    if isinstance(source, (str, Path)):
        text = Path(source).read_text(encoding=encoding)
    elif hasattr(source, "read"):
        text = source.read()
    else:
        raise InputError(f"Invalid Markdown source (expected a path or text file object): {type(source).__name__}", field="source")
    tables = _markdown_tables(text)
    if not tables:
        raise InputError("No Markdown table found", field="markdown")
    if table >= len(tables):
        raise InputError(f"Markdown table index out of range: {table} (found {len(tables)})", field="table")
    header, rows = tables[table]
    convert = ToonParser._convert_value if coerce else (lambda value: value)
    seen: dict[str, int] = {}
    names: list[str] = []
    for position, name in enumerate(header):
        base = name or f"column_{position + 1}"
        count = seen.get(base, 0) + 1
        seen[base] = count
        names.append(base if count == 1 else f"{base} ({count})")
    records = []
    for row in rows:
        record = {}
        for position, name in enumerate(names):
            value = row[position] if position < len(row) else None
            record[name] = convert(value) if value is not None and value != "" else None
        records.append(record)
    return _with_meta_layout({"data": records}, meta, layout)


def from_rows(
    rows: Any,
    columns: list[str] | None = None,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a payload from rows: sequences (with ``columns``) or dicts.

    ``columns`` names the fields; it is required for sequence rows, and for
    dict rows it selects and orders the keys. Short rows are filled with
    ``None``; a row with more values than columns raises. ``NaN`` becomes
    ``None``. Input builders are synchronous by design.
    """
    if isinstance(rows, (str, bytes)) or not hasattr(rows, "__iter__"):
        raise InputError(f"Invalid rows (expected an iterable of rows): {type(rows).__name__}", field="rows")
    if columns is not None:
        if not isinstance(columns, (list, tuple)) or not columns:
            raise InputError("Invalid columns (must be a non-empty list of names)", field="columns")
        if any(not isinstance(name, str) or not name.strip() for name in columns) or len(set(columns)) != len(columns):
            raise InputError(f"Invalid columns (names must be unique non-empty strings): {columns!r}", field="columns")
        columns = [name.strip() for name in columns]
    records: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        if isinstance(row, dict):
            if columns is not None:
                record = {name: row.get(name) for name in columns}
            else:
                record = {str(key): value for key, value in row.items()}
        elif isinstance(row, (list, tuple)):
            if columns is None:
                raise InputError(f"Row {index} is a sequence; pass columns=[...]", field=f"rows.{index}")
            if len(row) > len(columns):
                raise InputError(f"Row {index} has {len(row)} values for {len(columns)} columns", field=f"rows.{index}")
            record = {name: (row[position] if position < len(row) else None) for position, name in enumerate(columns)}
        else:
            raise InputError(f"Invalid row {index} (expected a sequence or object): {type(row).__name__}", field=f"rows.{index}")
        records.append({key: None if isinstance(value, float) and math.isnan(value) else value for key, value in record.items()})
    return _with_meta_layout({"data": records}, meta, layout)


def from_xml(
    source: str | Path | Any,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    record_tag: str | None = None,
    encoding: str = "utf-8",
    coerce: bool = True,
) -> dict[str, Any]:
    """Build a payload from an XML document (path or text file object).

    Each direct child of the root element becomes a record (or only the ones
    named ``record_tag``): child elements become fields (their full text) and
    attributes become ``@name`` fields. Documents with a DOCTYPE or entity
    declarations are rejected, so no entity expansion can happen, and the input
    is capped at the default max payload size. Values are lightly coerced like
    :func:`from_csv` unless ``coerce=False``.
    """
    import xml.etree.ElementTree as element_tree

    from isis_report_lib.service import DEFAULT_LIMITS
    from isis_report_lib.toon import ToonParser

    if isinstance(source, (str, Path)):
        data = Path(source).read_bytes()
    elif hasattr(source, "read"):
        data = source.read()
    else:
        raise InputError(f"Invalid XML source (expected a path or text file object): {type(source).__name__}", field="source")
    if isinstance(data, str):
        data = data.encode(encoding)
    if not isinstance(data, (bytes, bytearray)):
        raise InputError(f"Invalid XML source (expected text, got {type(data).__name__})", field="source")
    raw = bytes(data)
    if len(raw) > DEFAULT_LIMITS["max_bytes"]:
        raise InputError(f"XML input is {len(raw)} bytes, exceeding the {DEFAULT_LIMITS['max_bytes']} byte limit", field="xml")
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise InputError("XML input with a DOCTYPE or entity declarations is not accepted", field="xml")
    try:
        root = element_tree.fromstring(raw)  # noqa: S314 - DOCTYPE/entity declarations are rejected above
    except element_tree.ParseError as error:
        raise InputError(f"Invalid XML: {error}", field="xml") from error
    convert = ToonParser._convert_value if coerce else (lambda value: value)
    records = []
    for element in root:
        if not isinstance(element.tag, str) or (record_tag is not None and element.tag != record_tag):
            continue
        record: dict[str, Any] = {f"@{name}": convert(value) for name, value in element.attrib.items()}
        for child in element:
            if not isinstance(child.tag, str):
                continue
            text = "".join(child.itertext()).strip()
            record[child.tag] = convert(text) if text else None
        records.append(record)
    return _with_meta_layout({"data": records}, meta, layout)


def from_json(
    source: str | Path | Any,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Build a payload from JSON: a list becomes ``data``; a full payload dict passes through."""
    if isinstance(source, (str, Path)):
        with open(source, encoding=encoding) as handle:
            try:
                loaded = json.load(handle)
            except RecursionError as e:
                raise InputError("JSON input is nested too deeply to parse", field="json") from e
    elif hasattr(source, "read"):
        try:
            loaded = json.load(source)
        except RecursionError as e:
            raise InputError("JSON input is nested too deeply to parse", field="json") from e
    else:
        loaded = source
    if isinstance(loaded, dict):
        payload = dict(loaded)
        if meta:
            payload["meta"] = {**(payload.get("meta") or {}), **meta}
        if layout is not None:
            payload["layout"] = layout
        return payload
    if isinstance(loaded, list):
        return _with_meta_layout({"data": loaded}, meta, layout)
    raise InputError(f"JSON input must be a list or a payload object, got {type(loaded).__name__}", field="json")


_SCHEMA_META_EXAMPLE: dict[str, Any] = {
    "title": "Sales Order",
    "sub_title": "2024",
    "company": "ACME",
    "locale": "en-US",
    "page": {"size": "A4", "orientation": "portrait", "margins": {"top": "15mm", "bottom": "15mm"}},
    "accent_color": "#0A2F46",
    "theme": "forest",
}

_SCHEMA_LAYOUT_EXAMPLE: dict[str, Any] = {
    "product": {"label": "Product", "format_mask": "str", "alignment": "left"},
    "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
    "when": {"label": "When", "format_mask": "datetime", "timezone": "UTC", "alignment": "left"},
    "orders": {
        "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
        "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
    },
}

_SCHEMA_DATA_EXAMPLE: list[dict[str, Any]] = [
    {"product": "Pen", "total": 5.5, "when": "2024-12-01T15:04:05", "orders": [{"order": 1, "total": 5.5}]},
    {"product": "Ink", "total": 12.0, "when": "2024-12-02T09:30:00", "orders": []},
]

_SCHEMA_SECTION_EXAMPLES: list[dict[str, Any]] = [
    {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."]},
    {
        "type": "table",
        "title": "Sales",
        "layout": {"product": {"label": "Product", "format_mask": "str"}},
        "data": [{"product": "Pen"}],
    },
    {"type": "kpi", "title": "Totals", "items": [{"label": "Orders", "value": 42, "format_mask": "int"}]},
    {
        "type": "chart",
        "title": "Trend",
        "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]},
    },
]

_SCHEMA_META_FIELD_EXAMPLES: dict[str, Any] = {
    "title": ["Sales Order"],
    "sub_title": ["2024"],
    "company": ["ACME"],
    "mode": ["exact"],
    "page": [{"size": "A4", "orientation": "portrait", "margins": {"top": "15mm", "bottom": "15mm"}}],
    "locale": ["en-US", "pt-BR"],
    "currency": ["USD", "BRL"],
    "accent_color": ["#0A2F46"],
    "logo": ["data:image/png;base64,..."],
    "watermark": [{"text": "DRAFT", "opacity": 0.08}],
    "printed_at": ["2026-12-20 10:30:00"],
    "summary_side": ["bottom", "top"],
    "source_note": ["Source: ERP export"],
    "empty_text": ["No records."],
    "limits": [{"max_rows": 1000, "max_bytes": 1048576}],
    "style": [{"header": {"background": "#0A2F46", "color": "#ffffff"}}],
    "theme": ["forest", "ocean", {"brand_color": "#0A2F46", "font": "Georgia, serif"}],
    "footer": [
        {"text": "Delivery date: {value}\nSignature: ____________________", "field": "delivery_date"},
        "Confidential\nInternal use only",
    ],
}


def _with_schema_examples(schema: dict[str, Any]) -> dict[str, Any]:
    """Attach editor-friendly examples to a generated ReportPayload schema."""
    meta = copy.deepcopy(_SCHEMA_META_EXAMPLE)
    layout = copy.deepcopy(_SCHEMA_LAYOUT_EXAMPLE)
    data = copy.deepcopy(_SCHEMA_DATA_EXAMPLE)
    sections = copy.deepcopy(_SCHEMA_SECTION_EXAMPLES)
    tabular = {"meta": copy.deepcopy(meta), "layout": copy.deepcopy(layout), "data": copy.deepcopy(data)}
    composed: dict[str, Any] = {
        "meta": {**copy.deepcopy(meta), "title": "Board Pack"},
        "sections": copy.deepcopy(sections),
    }
    schema["examples"] = [tabular, composed]

    props = schema.setdefault("properties", {})
    props["meta"]["examples"] = [copy.deepcopy(meta)]
    props["layout"]["examples"] = [copy.deepcopy(layout)]
    props["data"]["examples"] = [copy.deepcopy(data)]
    props["sections"]["examples"] = [copy.deepcopy(sections)]
    layout_object = props["layout"].get("anyOf", [{}])[0]
    layout_object["examples"] = [copy.deepcopy(layout)]
    sections_object = props["sections"].get("anyOf", [{}])[0]
    sections_object["examples"] = [copy.deepcopy(sections)]
    items = sections_object.get("items")
    if isinstance(items, dict):
        items["examples"] = copy.deepcopy(sections)

    meta_props = schema.get("$defs", {}).get("MetaInfo", {}).get("properties", {})
    for name, examples in _SCHEMA_META_FIELD_EXAMPLES.items():
        if name in meta_props:
            meta_props[name]["examples"] = copy.deepcopy(examples)
    return schema


def payload_schema() -> dict[str, Any]:
    """Return the JSON Schema of the report payload (with examples for editors and validation)."""
    from isis_report_lib.models import ReportPayload

    return _with_schema_examples(ReportPayload.model_json_schema())


def _with_meta_layout(payload: dict[str, Any], meta: dict[str, Any] | None, layout: dict[str, Any] | None) -> dict[str, Any]:
    if meta is not None:
        payload["meta"] = meta
    if layout is not None:
        payload["layout"] = layout
    return payload


def _read_jsonl(handle: TextIO) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for idx, raw in enumerate(handle, start=1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"Malformed JSON on line {idx}: {e.msg}", field="jsonl") from e
        except RecursionError as e:
            raise InputError(f"JSON on line {idx} is nested too deeply to parse", field="jsonl") from e
        if not isinstance(obj, dict):
            raise InputError(f"JSON value on line {idx} is not an object", field="jsonl")
        records.append(obj)
    return records


def from_jsonl(
    source: str | Path | TextIO,
    meta: dict[str, Any] | None = None,
    layout: dict[str, Any] | None = None,
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Build a payload from JSON Lines: each line must be a JSON object.

    - ``source`` can be a path, :class:`pathlib.Path`, or an opened file-like object.
    - Blank or whitespace-only lines are ignored.
    - If a line cannot be parsed as JSON, or does not contain a JSON object, a
      :class:`ValueError` is raised with the offending line number (1-based).
    - ``meta`` and ``layout`` are merged into the resulting payload the same way
      :func:`from_json` does.

    Input builders are synchronous by design (like :func:`from_csv` and
    :func:`from_json`): they parse local data and do not use the event loop or
    the browser.
    """
    if isinstance(source, (str, Path)):
        with open(source, encoding=encoding) as handle:
            records = _read_jsonl(handle)
    else:
        records = _read_jsonl(source)
    return _with_meta_layout({"data": records}, meta, layout)


class ReadOptions(TypedDict, total=False):
    """Shared options of the reader-based input builders.

    Each builder uses the ones it supports: ``from_csv`` (delimiter,
    encoding), ``from_json``/``from_jsonl`` (encoding), ``from_excel`` (sheet,
    header_row, limit), ``from_markdown`` (table, coerce, encoding) and
    ``from_parquet`` (none).
    """

    delimiter: str
    encoding: str
    table: int
    header_row: int
    limit: int
    coerce: bool
    sheet: str | int
