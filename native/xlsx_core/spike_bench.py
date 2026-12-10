"""Spike: openpyxl vs the PyO3/rust_xlsxwriter core on the 100k XLSX path.

Build the native wheel first::

    python -m maturin build --release
    python -m pip install target/wheels/xlsx_core-*.whl

Then run from the repository root::

    python native/xlsx_core/spike_bench.py --rows 100000 --orders 10
"""

from __future__ import annotations

import argparse
import io
import statistics
import time
from typing import Any

import _xlsx_core

from isis_report_lib.export import (
    _column_label,
    _currency_symbol,
    _guard_formula,
    _native_value,
    _number_format,
    _sheet_name,
    build_workbook,
    collect_tables,
)
from isis_report_lib.formatting import field_text
from isis_report_lib.service import prepare_report


def make_payload(orders: int, items_per_order: int) -> dict:
    rows = [
        {
            "order": order,
            "total": order * 100.0,
            "items": [{"qty": item, "unit_price": 10.0 * item, "line_total": 10.0 * item} for item in range(items_per_order)],
        }
        for order in range(orders)
    ]
    return {
        "meta": {"title": "Bench", "mode": "exact"},
        "layout": {
            "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
            "orders": {
                "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
                "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
                "items": {
                    "qty": {"label": "Qty", "format_mask": "int", "alignment": "right", "aggregate": "sum"},
                    "unit_price": {"label": "Unit", "format_mask": "float", "alignment": "right"},
                    "line_total": {"label": "Line", "format_mask": "float", "alignment": "right"},
                },
            },
        },
        "data": [{"company": "ACME", "orders": rows}],
    }


class Fallback(Exception):
    """The table uses a feature the native fast path does not cover."""


def _simple(table: Any) -> bool:
    if table.chart:
        return False
    for column in table.columns:
        field = column.field if isinstance(column.field, dict) else {}
        if column.rules or field.get("data_bar") or field.get("color_scale"):
            return False
    return True


def _cell(raw: Any, column: Any) -> Any:
    mapped = field_text(raw, column.field)
    value = mapped if mapped is not None else (None if raw is None else _native_value(raw, column.mask))
    value = _guard_formula(value, raw)
    if value is not None and not isinstance(value, (bool, int, float, str)):
        raise Fallback(type(value).__name__)
    return value


def native_specs(tables: list, summaries: list, meta: dict) -> list[dict]:
    currency = _currency_symbol(meta)
    used: set[str] = set()
    specs: list[dict] = []
    for table in tables:
        if not _simple(table):
            raise Fallback(table.key)
        rows = [[_cell(record.get(column.key), column) for column in table.columns] for record in table.rows]
        specs.append(
            {
                "name": _sheet_name(table.key, used),
                "title": meta.get("title"),
                "sub_title": meta.get("sub_title"),
                "header": [_column_label(column) for column in table.columns],
                "rows": rows,
                "total_rows": [index in table.total_rows for index in range(len(rows))],
                "number_formats": [
                    _number_format(column.mask, currency) if _number_format(column.mask, currency) else None
                    for column in table.columns
                ],
                "repeat_header": True,
                "freeze_header": True,
                "auto_filter": True,
                "width_min": 10,
                "width_max": 50,
            }
        )
    if summaries:
        rows = [[label, _native_value(value, mask)] for label, value, mask in summaries]
        specs.append(
            {
                "name": _sheet_name("Summary", used),
                "title": meta.get("title"),
                "header": ["Item", "Value"],
                "rows": rows,
                "width_min": 2,
                "width_max": 60,
            }
        )
    return specs


def samples(fn, repeats: int) -> list[float]:
    values = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        values.append(time.perf_counter() - start)
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--orders", type=int, default=10)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    payload = make_payload(args.orders, args.rows // max(args.orders, 1))
    dataset, layout, meta = prepare_report(payload)
    tables, summaries = collect_tables(dataset, layout, meta)
    detail = sum(len(table.rows) for table in tables)
    print(f"detail rows: {detail}; tables: {len(tables)}; summaries: {len(summaries)}")

    specs = native_specs(tables, summaries, meta)

    def openpyxl_path() -> bytes:
        return build_workbook(tables, summaries, meta)

    def prepare_path() -> list[dict]:
        return native_specs(tables, summaries, meta)

    prepared = prepare_path()

    def native_path() -> bytes:
        return _xlsx_core.write_workbook(prepared)

    openpyxl_samples = samples(openpyxl_path, args.repeats)
    prepare_samples = samples(prepare_path, args.repeats)
    native_samples = samples(native_path, args.repeats)
    openpyxl_median = statistics.median(openpyxl_samples)
    prepare_median = statistics.median(prepare_samples)
    native_median = statistics.median(native_samples)
    combined = prepare_median + native_median
    print(f"{'path':<10} {'median':>9} {'min':>8} {'max':>8}")
    print(f"{'openpyxl':<10} {openpyxl_median:8.3f}s {min(openpyxl_samples):7.3f}s {max(openpyxl_samples):7.3f}s")
    print(f"{'prepare':<10} {prepare_median:8.3f}s {min(prepare_samples):7.3f}s {max(prepare_samples):7.3f}s")
    print(f"{'native':<10} {native_median:8.3f}s {min(native_samples):7.3f}s {max(native_samples):7.3f}s")
    print(f"native total (prepare + write): {combined:.3f}s")
    print(f"speedup: {openpyxl_median / combined:.2f}x; saved: {openpyxl_median - combined:.3f}s")

    import openpyxl

    def cells(data: bytes) -> dict[str, list[list[Any]]]:
        workbook = openpyxl.load_workbook(io.BytesIO(data))
        return {sheet.title: [[cell.value for cell in row] for row in sheet.iter_rows()] for sheet in workbook.worksheets}

    expected = cells(openpyxl_path())
    actual = cells(native_path())
    if expected.keys() != actual.keys():
        print(f"VALIDATION: sheet mismatch {sorted(expected)} != {sorted(actual)}")
        return 1
    mismatches = 0
    for name in expected:
        left, right = expected[name], actual[name]
        if len(left) != len(right):
            print(f"VALIDATION: {name}: {len(left)} vs {len(right)} rows")
            mismatches += 1
            continue
        for row_index, (left_row, right_row) in enumerate(zip(left, right)):
            if left_row != right_row:
                mismatches += 1
                if mismatches <= 5:
                    for col, (a, b) in enumerate(zip(left_row, right_row)):
                        if a != b:
                            print(f"VALIDATION: {name}!{row_index + 1},{col + 1}: {a!r} != {b!r}")
                            break
    print(f"VALIDATION: {'OK' if not mismatches else f'{mismatches} mismatching rows'}")
    return 0 if not mismatches else 1


if __name__ == "__main__":
    raise SystemExit(main())
