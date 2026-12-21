"""Benchmark budget configuration stays in sync with the documented workloads."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bench_budget_keys_match_workloads():
    config = json.loads((ROOT / "bench" / "bench_budgets.json").read_text(encoding="utf-8"))
    budgets = config["budgets"]
    assert {
        "render_html",
        "generate_csv",
        "generate_markdown",
        "generate_json",
        "generate_jsonl",
        "generate_xlsx",
        "validate_payload",
        "qr_code",
        "generate_pdf",
        "large_generate_csv",
        "large_generate_markdown",
        "large_generate_json",
        "large_generate_jsonl",
        "large_generate_xlsx",
        "large_html",
        "large_text",
    } <= set(budgets)
    assert config["args"]["large_rows"] >= 100000
    assert {
        "shaping",
        "html render",
        "csv export",
        "markdown export",
        "json export",
        "jsonl export",
        "xlsx export",
    } <= set(config["memory"]["budgets"])
