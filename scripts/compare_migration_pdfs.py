#!/usr/bin/env python3
"""Compare a legacy PDF with a new isis-report-lib PDF for migration acceptance.

Usage::

    python scripts/compare_migration_pdfs.py old.pdf new.pdf
    python scripts/compare_migration_pdfs.py old.pdf new.pdf --out .jev/migration

Always reports page counts and text similarity (pypdf). When PyMuPDF and Pillow
are available it also reports per-page pixel similarity; with ``--out`` it saves
side-by-side/diff PNGs and ``migration-report.md``. This is a migration helper,
not a conformance gate and not part of CI.
"""

from __future__ import annotations

import argparse
import io
import sys
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any


def _pdf_info(pdf: bytes, path: Path) -> dict[str, Any]:
    """Extract page count, byte size and normalized per-page text with pypdf."""
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(pdf))
    page_text = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:  # noqa: BLE001 - a damaged page should not hide its page count
            text = ""
        page_text.append(" ".join(text.split()))
    return {
        "file": str(path),
        "bytes": len(pdf),
        "pages": len(reader.pages),
        "page_text": page_text,
        "text": " ".join(text for text in page_text if text),
    }


def _text_similarity(old: str, new: str) -> float:
    """Sequence similarity of two normalized texts (1.0 when both are empty)."""
    if not old and not new:
        return 1.0
    if not old or not new:
        return 0.0
    return SequenceMatcher(None, old, new, autojunk=False).ratio()


def _render_pages(pdf: bytes, zoom: float) -> list[Any] | None:
    """Rasterize pages with PyMuPDF + Pillow, or return ``None`` if unavailable."""
    try:
        import pymupdf as fitz
        from PIL import Image
    except ImportError:
        return None
    document = fitz.open(stream=pdf, filetype="pdf")
    images = []
    for index in range(document.page_count):
        page = document.load_page(index)
        pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        images.append(Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB"))
    return images


def _pixel_similarity(old_image: Any, new_image: Any) -> float:
    """Mean pixel similarity in ``0..1`` after resizing the candidate to the reference."""
    from PIL import ImageChops, ImageStat

    candidate = new_image.resize(old_image.size) if new_image.size != old_image.size else new_image
    diff = ImageChops.difference(old_image, candidate)
    return 1 - (sum(ImageStat.Stat(diff).mean) / 3) / 255


def _save_pair(page: int, old_image: Any, new_image: Any, out: Path) -> None:
    """Save a side-by-side image and an autocontrasted difference image for one page."""
    from PIL import Image, ImageChops, ImageDraw, ImageOps

    candidate = new_image.resize(old_image.size) if new_image.size != old_image.size else new_image
    side = Image.new("RGB", (old_image.width * 2 + 20, old_image.height + 30), "white")
    side.paste(old_image, (0, 30))
    side.paste(candidate, (old_image.width + 20, 30))
    draw = ImageDraw.Draw(side)
    draw.text((8, 8), "Old", fill="black")
    draw.text((old_image.width + 28, 8), "New", fill="black")
    side.save(out / f"page-{page}-side-by-side.png")
    diff = ImageChops.difference(old_image, candidate)
    ImageOps.autocontrast(ImageOps.grayscale(diff)).save(out / f"page-{page}-diff.png")


def _format_ratio(value: float | None) -> str:
    return f"{value:.3f}" if value is not None else "n/a"


def _build_report(
    old_info: dict[str, Any],
    new_info: dict[str, Any],
    page_rows: list[dict[str, Any]],
    *,
    visual_available: bool,
) -> str:
    """Render the Markdown migration comparison report."""
    overall_text = _text_similarity(old_info["text"], new_info["text"])
    pixel_values = [row["pixel"] for row in page_rows if row["pixel"] is not None]
    mean_pixel = sum(pixel_values) / len(pixel_values) if pixel_values else None
    lines = [
        "# PDF migration comparison",
        "",
        f"- **Old:** `{old_info['file']}` ({old_info['pages']} pages, {old_info['bytes']:,} bytes)",
        f"- **New:** `{new_info['file']}` ({new_info['pages']} pages, {new_info['bytes']:,} bytes)",
        f"- **Text similarity:** {_format_ratio(overall_text)}",
        f"- **Mean pixel similarity:** {_format_ratio(mean_pixel) if visual_available else 'n/a'}",
    ]
    if not visual_available:
        lines.append(
            "- **Visual comparison:** skipped (install PyMuPDF and Pillow from the dev/tooling extras for pixel similarity and page images)."
        )
    lines += [
        "",
        "| Page | Text similarity | Pixel similarity |",
        "| ---: | ---: | ---: |",
    ]
    for row in page_rows:
        lines.append(f"| {row['page']} | {_format_ratio(row['text'])} | {_format_ratio(row['pixel'])} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare a legacy PDF with a new isis-report-lib PDF for migration acceptance.")
    parser.add_argument("old", type=Path, help="Legacy/reference PDF (ReportLab, WeasyPrint, fpdf2, ...).")
    parser.add_argument("new", type=Path, help="New isis-report-lib PDF.")
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Directory for side-by-side/diff PNGs and migration-report.md.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=None,
        help="Write the Markdown report to this path too (default with --out: DIR/migration-report.md).",
    )
    parser.add_argument("--zoom", type=float, default=1.5, help="Rasterization zoom for pixel comparison (default: 1.5).")
    args = parser.parse_args(argv)
    if args.zoom <= 0:
        print("isis-report: error: --zoom must be positive", file=sys.stderr)
        return 2
    for path in (args.old, args.new):
        if not path.is_file():
            print(f"isis-report: error: PDF not found: {path}", file=sys.stderr)
            return 2
    try:
        old_bytes = args.old.read_bytes()
        new_bytes = args.new.read_bytes()
        old_info = _pdf_info(old_bytes, args.old)
        new_info = _pdf_info(new_bytes, args.new)
    except Exception as error:  # noqa: BLE001 - report bad PDFs without a traceback
        print(f"isis-report: error: cannot read PDF: {error}", file=sys.stderr)
        return 2

    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
    old_pages = _render_pages(old_bytes, args.zoom)
    new_pages = _render_pages(new_bytes, args.zoom)
    if old_pages is None or new_pages is None:
        old_pages = []
        new_pages = []
        visual_available = False
    else:
        visual_available = True
    page_rows: list[dict[str, Any]] = []
    for index in range(max(old_info["pages"], new_info["pages"])):
        old_text = old_info["page_text"][index] if index < len(old_info["page_text"]) else None
        new_text = new_info["page_text"][index] if index < len(new_info["page_text"]) else None
        text_ratio = _text_similarity(old_text, new_text) if old_text is not None and new_text is not None else None
        pixel_ratio: float | None = None
        if visual_available and index < len(old_pages) and index < len(new_pages):
            pixel_ratio = _pixel_similarity(old_pages[index], new_pages[index])
            if args.out is not None:
                _save_pair(index + 1, old_pages[index], new_pages[index], args.out)
        page_rows.append({"page": index + 1, "text": text_ratio, "pixel": pixel_ratio})

    report = _build_report(old_info, new_info, page_rows, visual_available=visual_available)
    if args.out is not None:
        (args.out / "migration-report.md").write_text(report, encoding="utf-8", newline="\n")
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report, encoding="utf-8", newline="\n")
    print(report, end="")
    if args.out is not None:
        print(f"images and report: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
