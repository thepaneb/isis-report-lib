#!/usr/bin/env python3
"""Render WeasyPrint and Chromium PDFs to page images and compare them visually.

Usage::

    python scripts/compare_pdf_visuals.py
    python scripts/compare_pdf_visuals.py --out .jev/weasyprint-visuals

Requires PyMuPDF, Pillow and an importable WeasyPrint (GTK/Pango). The committed
Chromium gallery is the reference, so no browser is needed. Images and the
Markdown report default to `.jev/weasyprint-visuals/` (gitignored).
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
    module = runpy.run_path(str(ROOT / "examples" / "board_pack.py"), run_name="visual_parity")
    return {"board-pack": module["BOARD_PACK"], "statement": module["STATEMENT"]}


def _pages(pdf: bytes, zoom: float) -> list[Any]:
    import pymupdf as fitz
    from PIL import Image

    document = fitz.open(stream=pdf, filetype="pdf")
    images = []
    for index in range(document.page_count):
        page = document.load_page(index)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        images.append(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))
    return images


def _similarity(reference: Any, candidate: Any) -> float:
    from PIL import ImageChops, ImageStat

    if candidate.size != reference.size:
        candidate = candidate.resize(reference.size)
    diff = ImageChops.difference(reference, candidate)
    return 1 - (sum(ImageStat.Stat(diff).mean) / 3) / 255


def _save_pair(name: str, page: int, reference: Any, candidate: Any, out: Path) -> None:
    from PIL import Image, ImageChops, ImageDraw, ImageOps

    if candidate.size != reference.size:
        candidate = candidate.resize(reference.size)
    side = Image.new("RGB", (reference.width * 2 + 20, reference.height + 30), "white")
    side.paste(reference, (0, 30))
    side.paste(candidate, (reference.width + 20, 30))
    draw = ImageDraw.Draw(side)
    draw.text((8, 8), "Chromium", fill="black")
    draw.text((reference.width + 28, 8), "WeasyPrint", fill="black")
    side.save(out / f"{name}-page-{page}-side-by-side.png")
    diff = ImageChops.difference(reference, candidate)
    ImageOps.autocontrast(ImageOps.grayscale(diff)).save(out / f"{name}-page-{page}-diff.png")


def _markdown(rows: list[dict[str, Any]]) -> str:
    lines = [
        "| Payload | Page | Visual similarity | Pages (Weasy/Chromium) |",
        "| --- | ---: | ---: | --- |",
    ]
    for row in rows:
        lines.append(f"| {row['payload']} | {row['page']} | {row['similarity']:.4f} | {row['weasy_pages']}/{row['chromium_pages']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    from isis_report_lib import generate_pdf

    parser = argparse.ArgumentParser(description="Compare WeasyPrint and Chromium PDFs visually")
    parser.add_argument("--out", type=Path, default=ROOT / ".jev" / "weasyprint-visuals")
    parser.add_argument("--reference-dir", type=Path, default=GALLERY)
    parser.add_argument("--zoom", type=float, default=1.5)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    rows = []
    for name, payload in _payloads().items():
        reference_pdf = (args.reference_dir / f"{name}.pdf").read_bytes()
        weasy_pdf = generate_pdf(payload, {"backend": "weasyprint", "format": "A4"})
        reference_pages = _pages(reference_pdf, args.zoom)
        weasy_pages = _pages(weasy_pdf, args.zoom)
        for index, reference in enumerate(reference_pages, start=1):
            if index <= len(weasy_pages):
                candidate = weasy_pages[index - 1]
                similarity = _similarity(reference, candidate)
                _save_pair(name, index, reference, candidate, args.out)
                rows.append(
                    {
                        "payload": name,
                        "page": index,
                        "similarity": similarity,
                        "weasy_pages": len(weasy_pages),
                        "chromium_pages": len(reference_pages),
                    }
                )
    table = _markdown(rows)
    (args.out / "parity.md").write_text(table, encoding="utf-8", newline="\n")
    print(table, end="")
    print(f"images and report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
