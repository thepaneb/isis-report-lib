"""Validate the generated PDF/A and PDF/UA markers with veraPDF.

Generates one reference PDF per profile with the real Chromium backend and runs
veraPDF on each with the matching flavour:

- PDF/A-2b, PDF/A-3b, PDF/A-4, PDF/A-4e, PDF/A-4f (with an attachment)
- PDF/UA-1
- Factur-X/ZUGFeRD hybrid invoice (PDF/A-3b with `factur-x.xml`)

This is a conformance *check* for the markers, not a certification claim in the
library: it fails the command when veraPDF reports a non-compliant file.

Usage::

    python scripts/check_pdfa.py                 # skip when veraPDF is absent
    python scripts/check_pdfa.py --require       # fail when veraPDF is absent (CI)
    python scripts/check_pdfa.py --out build/pdfa   # choose the output directory

veraPDF is used from ``PATH`` when installed, otherwise through the
``verapdf/cli`` Docker image.
"""

from __future__ import annotations

import argparse
import asyncio
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

PAYLOAD = {
    "meta": {"title": "Conformance check", "locale": "en-US"},
    "layout": {
        "product": {"label": "Product", "format_mask": "str", "alignment": "left"},
        "qty": {"label": "Qty", "format_mask": "int", "alignment": "right"},
    },
    "data": [{"product": "Pen", "qty": 2}, {"product": "Notebook", "qty": 5}],
}

ATTACHMENT = {"name": "data.xml", "data": b"<x/>", "mime_type": "application/xml"}

CASES = (
    ("pdfa-1a.pdf", {"pdf_a": "1a"}, ("1a",)),
    ("pdfa-1b.pdf", {"pdf_a": "1b"}, ("1b",)),
    ("pdfa-2a.pdf", {"pdf_a": "2a"}, ("2a",)),
    ("pdfa-2b.pdf", {"pdf_a": "2b"}, ("2b",)),
    ("pdfa-2u.pdf", {"pdf_a": "2u"}, ("2u",)),
    ("pdfa-3a.pdf", {"pdf_a": "3a"}, ("3a",)),
    ("pdfa-3b.pdf", {"pdf_a": "3b"}, ("3b",)),
    ("pdfa-3u.pdf", {"pdf_a": "3u"}, ("3u",)),
    ("pdfa-4.pdf", {"pdf_a": "4"}, ("4",)),
    ("pdfa-4e.pdf", {"pdf_a": "4e"}, ("4e",)),
    ("pdfa-4f.pdf", {"pdf_a": "4f", "attachments": [ATTACHMENT]}, ("4f",)),
    ("pdfua-1.pdf", {"pdf_ua": True}, ("ua1",)),
    ("pdfua-2.pdf", {"pdf_ua2": True}, ("ua2",)),
    ("pdfa-4e-ua2.pdf", {"pdf_a": "4e", "pdf_ua2": True}, ("4e", "ua2")),
    (
        "pdfa-4f-ua2.pdf",
        {"pdf_a": "4f", "pdf_ua2": True, "attachments": [ATTACHMENT]},
        ("4f", "ua2"),
    ),
    (
        "factur-x.pdf",
        {
            "factur_x": {
                "xml": (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100">'
                    "<rsm:ExchangedDocument/></rsm:CrossIndustryInvoice>"
                )
            }
        },
        ("3b",),
    ),
)


async def _generate(out: Path) -> None:
    from isis_report_lib import agenerate_pdf
    from isis_report_lib.pdf import close_browser

    try:
        for name, options, _flavours in CASES:
            pdf = await agenerate_pdf(PAYLOAD, pdf_options=options)
            (out / name).write_bytes(pdf)
            print(f"generated {name}")
    finally:
        await close_browser()


def _command(out: Path, name: str, flavour: str, use_docker: bool) -> list[str]:
    if use_docker:
        return [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{out}:/data",
            "verapdf/cli",
            "--format",
            "text",
            "-f",
            flavour,
            f"/data/{name}",
        ]
    return ["verapdf", "--format", "text", "-f", flavour, str(out / name)]


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate PDF/A and PDF/UA output with veraPDF.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).parent.parent / "build" / "pdfa-check",
        help="directory for the generated PDFs (default: build/pdfa-check)",
    )
    parser.add_argument("--require", action="store_true", help="fail when veraPDF is not available")
    args = parser.parse_args()

    use_docker = shutil.which("verapdf") is None
    if use_docker and shutil.which("docker") is None:
        message = "veraPDF not found (install it or Docker)"
        if args.require:
            print(f"error: {message}", file=sys.stderr)
            return 1
        print(f"skipped: {message}")
        return 0

    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    asyncio.run(_generate(out))
    failures = []
    for name, _options, flavours in CASES:
        for flavour in flavours:
            result = subprocess.run(  # noqa: S603 - argv from fixed profiles and a local path
                _command(out, name, flavour, use_docker), capture_output=True, text=True
            )
            output = (result.stdout + result.stderr).strip()
            status = "PASS" if result.returncode == 0 else "FAIL"
            print(f"[{status}] {name} ({flavour})" + (f": {output}" if status == "FAIL" else ""))
            if result.returncode != 0:
                failures.append(f"{name} ({flavour})")
    if failures:
        print("veraPDF failures: " + ", ".join(failures))
        return 1
    print(f"all PDF/A and PDF/UA reference files are compliant (outputs in {out})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
