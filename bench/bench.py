"""Benchmarks: shaping, rendering and export phase timings for growing datasets.

Usage:

- ``python bench/bench.py --rows 100000 --orders 10 --no-pdf`` prints a compact
  median/min/max table for shaping, HTML rendering and CSV/XLSX export.
- ``python bench/bench.py --check`` runs the fixed ``bench_budgets.json``
  workload and fails when a median exceeds its smoke-level budget (CI perf gate).

The phase table is diagnostic only; ``--check`` budgets are unchanged.
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from isis_report_lib import (  # noqa: E402
    generate_csv,
    generate_pdf,
    generate_xlsx,
    render_html,
)
from isis_report_lib.export import build_workbook, collect_tables, render_csv  # noqa: E402
from isis_report_lib.rendering import render_report_html  # noqa: E402
from isis_report_lib.service import prepare_report  # noqa: E402


def make_payload(n_orders: int, items_per_order: int) -> dict:
    orders = []
    for o in range(n_orders):
        orders.append(
            {
                "order": o,
                "total": o * 100.0,
                "items": [{"qty": i, "unit_price": 10.0 * i, "line_total": 10.0 * i} for i in range(items_per_order)],
            }
        )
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
        "data": [{"company": "ACME", "orders": orders}],
    }


def samples(fn, *args, repeats: int = 3) -> list[float]:
    """Run ``fn`` ``repeats`` times and return each wall-clock sample."""
    values = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn(*args)
        values.append(time.perf_counter() - start)
    return values


def timed(fn, *args, repeats: int = 3):
    return statistics.median(samples(fn, *args, repeats=repeats))


def phase_samples(payload: dict, repeats: int) -> dict[str, list[float]]:
    """Measure shaping, HTML rendering and CSV/XLSX export on the same payload."""
    shaping: list[float] = []
    html: list[float] = []
    csv: list[float] = []
    xlsx: list[float] = []
    for _ in range(repeats):
        start = time.perf_counter()
        dataset, layout, meta = prepare_report(payload)
        shaping.append(time.perf_counter() - start)

        start = time.perf_counter()
        render_report_html(dataset, layout, meta)
        html.append(time.perf_counter() - start)

        start = time.perf_counter()
        tables, summaries = collect_tables(dataset, layout, meta)
        render_csv(tables, summaries, meta)
        csv.append(time.perf_counter() - start)

        start = time.perf_counter()
        tables, summaries = collect_tables(dataset, layout, meta)
        build_workbook(tables, summaries, meta)
        xlsx.append(time.perf_counter() - start)
    return {"shaping": shaping, "html render": html, "csv export": csv, "xlsx export": xlsx}


def print_phase_row(name: str, values: list[float]) -> None:
    print(f"{name:<12} {statistics.median(values):8.3f}s {min(values):8.3f}s {max(values):8.3f}s")


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark report generation.")
    parser.add_argument("--rows", type=int, default=1000, help="detail rows per order group")
    parser.add_argument("--orders", type=int, default=10, help="number of orders")
    parser.add_argument("--no-pdf", action="store_true", help="skip PDF (needs Chromium)")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--check", action="store_true", help="fail when a median exceeds bench_budgets.json")
    args = parser.parse_args()

    if args.check:
        return check_budgets()

    payload = make_payload(args.orders, args.rows // max(args.orders, 1))
    detail_rows = sum(len(o["items"]) for o in payload["data"][0]["orders"])
    print(f"detail rows: {detail_rows}")
    print(f"{'phase':<12} {'median':>9} {'min':>8} {'max':>8}")
    for name, values in phase_samples(payload, args.repeats).items():
        print_phase_row(name, values)
    if not args.no_pdf:
        print_phase_row("pdf total", samples(generate_pdf, payload, repeats=args.repeats))
    return 0


def check_budgets() -> int:
    """Run the fixed budget workload; return 1 listing every overrun."""
    config = json.loads(Path(__file__).parent.joinpath("bench_budgets.json").read_text(encoding="utf-8"))
    cfg_args = config["args"]
    payload = make_payload(cfg_args["orders"], cfg_args["rows"] // max(cfg_args["orders"], 1))
    steps = [
        ("render_html", render_html),
        ("generate_csv", generate_csv),
        ("generate_xlsx", generate_xlsx),
        ("generate_pdf", generate_pdf),
    ]
    failures = []
    for name, fn in steps:
        elapsed = timed(fn, payload, repeats=cfg_args["repeats"])
        budget = config["budgets"][name]
        status = "OK " if elapsed <= budget else "OVER"
        print(f"{name:13} {elapsed:8.3f}s / budget {budget:6.1f}s  [{status}]")
        if elapsed > budget:
            failures.append(f"{name}: {elapsed:.3f}s > budget {budget:.1f}s")
    if failures:
        print("budget exceeded:\n- " + "\n- ".join(failures))
        return 1
    print("all perf budgets met")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
