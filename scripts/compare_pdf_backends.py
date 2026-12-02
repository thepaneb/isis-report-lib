#!/usr/bin/env python3
"""Compare the experimental WeasyPrint backend with the committed Chromium gallery.

Usage::

    python scripts/compare_pdf_backends.py
    python scripts/compare_pdf_backends.py --out .jev/weasyprint-parity.md

WeasyPrint and PyPDF are tooling dependencies; the command is not part of CI.
The committed gallery PDFs are the Chromium reference, so this does not need a
browser. On Windows, install the GTK/Pango runtime and point fontconfig at the
system fonts first.
"""

from __future__ import annotations

import argparse
import io
import runpy
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
GALLERY = ROOT / "docs" / "assets" / "gallery"


def _payloads() -> dict[str, dict[str, Any]]:
    module = runpy.run_path(str(ROOT / "examples" / "board_pack.py"), run_name="parity_example")
    return {"board-pack": module["BOARD_PACK"], "statement": module["STATEMENT"]}


def _text(pdf: bytes) -> tuple[int | None, str]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return None, ""
    reader = PdfReader(io.BytesIO(pdf))
    return len(reader.pages), " ".join(" ".join(page.extract_text() or "" for page in reader.pages).split())


def _row(name: str, weasy: bytes, chromium: bytes) -> dict[str, Any]:
    from difflib import SequenceMatcher

    weasy_pages, weasy_text = _text(weasy)
    chromium_pages, chromium_text = _text(chromium)
    ratio = SequenceMatcher(None, weasy_text, chromium_text, autojunk=False).ratio() if weasy_text and chromium_text else None
    return {
        "payload": name,
        "weasy_pages": weasy_pages,
        "chromium_pages": chromium_pages,
        "text_similarity": ratio,
        "weasy_bytes": len(weasy),
        "chromium_bytes": len(chromium),
    }


def _markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Payload | Pages (Weasy/Chromium) | Text similarity | WeasyPrint | Chromium |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for row in rows:
        pages = f"{row['weasy_pages']}/{row['chromium_pages']}" if row["weasy_pages"] is not None else "n/a"
        ratio = f"{row['text_similarity']:.3f}" if row["text_similarity"] is not None else "n/a"
        lines.append(f"| {row['payload']} | {pages} | {ratio} | {row['weasy_bytes']:,} B | {row['chromium_bytes']:,} B |")
    return "\n".join(lines) + "\n"


def main() -> int:
    from isis_report_lib import render_html
    from isis_report_lib.pdf_backends import render_weasyprint

    parser = argparse.ArgumentParser(description="Compare WeasyPrint with the Chromium gallery")
    parser.add_argument("--out", type=Path, default=None, help="write the Markdown table to this file")
    parser.add_argument("--save-dir", type=Path, default=None, help="optionally save the WeasyPrint PDFs")
    args = parser.parse_args()

    rows = []
    for name, payload in _payloads().items():
        reference = GALLERY / f"{name}.pdf"
        if not reference.exists():
            parser.error(f"committed Chromium reference not found: {reference}")
        weasy = render_weasyprint(render_html(payload), {"format": "A4"})
        if args.save_dir:
            args.save_dir.mkdir(parents=True, exist_ok=True)
            (args.save_dir / f"{name}-weasyprint.pdf").write_bytes(weasy)
        rows.append(_row(name, weasy, reference.read_bytes()))

    table = _markdown(rows)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(table, encoding="utf-8", newline="\n")
        print(f"wrote {args.out}")
    else:
        print(table, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
