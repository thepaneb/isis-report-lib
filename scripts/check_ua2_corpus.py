"""Validate PDF/UA-2 output against a corpus of complex documents.

Usage: ``python scripts/check_ua2_corpus.py``

Generates one PDF per corpus payload with ``pdf_ua2=True`` and runs veraPDF
(``ua2`` flavour) on each through the ``verapdf/cli`` Docker image or a local
``verapdf``. Fails when any document is not compliant, so structural repairs can
be hardened against real layouts (wide tables, nested groups, sections, RTL,
images, empty tables).
"""

import asyncio
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

PIXEL = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

ORDERS = [
    {
        "order": index,
        "total": index * 100.0,
        "items": [{"qty": item, "unit_price": 10.0 * item, "line_total": 10.0 * item} for item in range(1, 4)],
    }
    for index in range(1, 4)
]


def corpus(root: Path) -> dict[str, dict]:
    """Named payloads covering the tricky shapes."""
    payloads: dict[str, dict] = {}
    demo = root / "demo" / "payload.json"
    if demo.exists():
        payloads["demo"] = json.loads(demo.read_text(encoding="utf-8"))
    payloads["wide"] = {
        "meta": {"title": "Wide", "locale": "en-US"},
        "layout": {
            "company": {"label": "Company"},
            "orders": {
                "order": {"label": "Code", "format_mask": "int"},
                "total": {"label": "Total", "format_mask": "float", "aggregate": "sum"},
                "items": {
                    "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum", "spanner": "Amounts"},
                    "unit_price": {"label": "Unit", "format_mask": "currency", "spanner": "Amounts"},
                    "line_total": {"label": "Line", "format_mask": "float", "data_bar": True},
                },
            },
        },
        "data": [{"company": "ACME", "orders": ORDERS}],
    }
    payloads["nested"] = {
        "meta": {"title": "Nested", "locale": "pt-BR"},
        "layout": {
            "region": {"name": {"label": "Region"}},
            "stores": {"store": {"label": "Store"}, "sales": {"amount": {"label": "Amount", "aggregate": "sum"}}},
        },
        "data": [
            {
                "region": [{"name": "South"}],
                "stores": [
                    {"store": "A", "sales": [{"amount": 10.5}, {"amount": 20.0}]},
                    {"store": "B", "sales": [{"amount": 5.0}]},
                ],
            }
        ],
    }
    payloads["sections"] = {
        "meta": {"title": "Sections", "locale": "en-US", "logo": PIXEL, "watermark": "DRAFT"},
        "sections": [
            {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."]},
            {"type": "html", "title": "Notice", "html": "<p>Sanitized <b>HTML</b>.</p>"},
            {
                "type": "kpi",
                "title": "KPI",
                "items": [{"label": "Orders", "value": 42}, {"label": "Total", "value": 1234.5, "format_mask": "currency"}],
            },
            {"type": "chart", "title": "Bar", "chart": {"kind": "bar", "labels": ["A", "B"], "values": [3, 5]}},
            {"type": "chart", "title": "Heat", "chart": {"kind": "heatmap", "labels": ["x", "y"], "values": [[1, 2], [3, 4]]}},
            {"type": "image", "title": "Dot", "src": PIXEL, "alt": "A pixel", "caption": "Tiny"},
            {"type": "table", "title": "Flat", "layout": {"v": {"label": "V", "format_mask": "int"}}, "data": [{"v": 1}, {"v": 2}]},
            {"type": "toc"},
        ],
    }
    payloads["rtl"] = {
        "meta": {"title": "RTL", "locale": "ar-SA", "direction": "rtl"},
        "layout": {"name": {"label": "Name"}, "qty": {"label": "Qty", "format_mask": "int"}},
        "data": [{"name": "عنصر", "qty": 2}, {"name": "آخر", "qty": 5}],
    }
    payloads["empty"] = {
        "meta": {"title": "Empty", "empty_text": "Nothing here"},
        "layout": {"v": {"label": "V"}},
        "data": [],
    }
    return payloads


async def _generate(payloads: dict[str, dict], out: Path) -> list[str]:
    from isis_report_lib import agenerate_pdf
    from isis_report_lib.pdf import close_browser

    failures = []
    try:
        for name, payload in payloads.items():
            try:
                pdf = await agenerate_pdf(payload, pdf_options={"pdf_ua2": True})
            except Exception as error:  # noqa: BLE001 - report every corpus failure
                failures.append(f"{name}: generation failed: {error}")
                continue
            (out / f"{name}.pdf").write_bytes(pdf)
            print(f"generated {name}.pdf")
    finally:
        await close_browser()
    return failures


def main() -> int:
    root = Path(__file__).parent.parent
    payloads = corpus(root)
    use_docker = shutil.which("verapdf") is None
    if use_docker and shutil.which("docker") is None:
        print("skipped: veraPDF not found (install it or Docker)", file=sys.stderr)
        return 0
    out = root / "build" / "ua2-corpus"
    out.mkdir(parents=True, exist_ok=True)
    failures = asyncio.run(_generate(payloads, out))
    for name in payloads:
        path = out / f"{name}.pdf"
        if not path.exists():
            continue
        if use_docker:
            command = [
                "docker",
                "run",
                "--rm",
                "-v",
                f"{out}:/data",
                "verapdf/cli",
                "--format",
                "text",
                "-f",
                "ua2",
                f"/data/{name}.pdf",
            ]
        else:
            command = ["verapdf", "--format", "text", "-f", "ua2", str(path)]
        result = subprocess.run(command, capture_output=True, text=True)  # noqa: S603 - fixed argv
        status = "PASS" if result.returncode == 0 else "FAIL"
        print(f"[{status}] {name}")
        if result.returncode != 0:
            failures.append(name)
    if failures:
        print("PDF/UA-2 corpus failures: " + ", ".join(failures), file=sys.stderr)
        return 1
    print(f"all {len(payloads)} corpus documents are PDF/UA-2 compliant (outputs in {out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
