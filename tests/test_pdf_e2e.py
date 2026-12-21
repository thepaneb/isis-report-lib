"""End-to-end test with a real browser. Requires `playwright install chromium`.

Automatically skipped when Chromium is not installed.
"""

import shutil
import sys
from pathlib import Path

import pytest

from isis_report_lib import agenerate_pdf, agenerate_pdf_from_toon

pytestmark = pytest.mark.browser


def _browser_available() -> bool:
    if shutil.which("chromium") or shutil.which("chrome") or shutil.which("google-chrome"):
        return True
    if sys.platform.startswith("win"):
        candidates = [Path.home() / "AppData" / "Local" / "ms-playwright"]
    elif sys.platform == "darwin":
        candidates = [Path.home() / "Library" / "Caches" / "ms-playwright"]
    else:
        candidates = [Path.home() / ".cache" / "ms-playwright"]
    return any(c.is_dir() and any(c.glob("chromium*")) for c in candidates)


needs_chromium = pytest.mark.skipif(
    not _browser_available(),
    reason="Chromium not found (run `playwright install chromium`)",
)

PAYLOAD = {
    "meta": {"title": "Order", "mode": "exact"},
    "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
    "data": [{"product": "Pen"}],
}


@pytest.fixture(scope="session", autouse=True)
async def _clean_browser():
    yield
    from isis_report_lib.pdf import close_browser

    await close_browser()


@needs_chromium
async def test_agenerate_pdf_starts_with_pdf_magic():
    pdf = await agenerate_pdf(PAYLOAD)
    assert pdf.startswith(b"%PDF")


@needs_chromium
async def test_pdf_options_accepted_by_chromium():
    pdf = await agenerate_pdf(
        PAYLOAD,
        pdf_options={
            "print_background": True,
            "scale": 0.8,
            "page_ranges": "1",
            "timeout": 30000,
        },
    )
    assert pdf.startswith(b"%PDF")
    pdf = await agenerate_pdf(
        PAYLOAD,
        pdf_options={"width": "8.5in", "height": "11in", "print_background": False},
    )
    assert pdf.startswith(b"%PDF")


@needs_chromium
async def test_pdf_ua_metadata_and_font_audit():
    import io

    from pypdf import PdfReader

    from isis_report_lib import audit_pdf_fonts

    payload = {**PAYLOAD, "meta": {**PAYLOAD["meta"], "company": "ACME", "locale": "en-US"}}
    pdf = await agenerate_pdf(payload, pdf_options={"pdf_ua": True})
    reader = PdfReader(io.BytesIO(pdf))
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-1.7")
    assert root["/Lang"] == "en-US"
    assert bool(root["/MarkInfo"]["/Marked"]) is True
    assert bool(root["/ViewerPreferences"]["/DisplayDocTitle"]) is True
    assert reader.metadata.title == "Order"
    assert reader.metadata.author == "ACME"
    assert "pdfuaid:part" in root["/Metadata"].get_object().get_data().decode("utf-8")
    assert audit_pdf_fonts(pdf)
    assert all(font.embedded for font in audit_pdf_fonts(pdf))


@needs_chromium
async def test_pdf_custom_footer_on_every_page():
    import io
    from datetime import date

    from pypdf import PdfReader

    payload = {
        "meta": {
            "title": "Delivery receipt",
            "locale": "en-US",
            "printed_at": "2026-12-21 10:00",
            "footer": {
                "text": "Delivery date: {value}\nSignature: ____________________",
                "field": "delivery_date",
            },
        },
        "layout": {
            "delivery_date": {"label": "Delivery date", "format_mask": "dd/MM/yyyy"},
            "item": {"label": "Item"},
        },
        "data": [{"delivery_date": date(2026, 12, 21), "item": f"Item {index}"} for index in range(120)],
    }
    reader = PdfReader(io.BytesIO(await agenerate_pdf(payload)))
    assert len(reader.pages) > 1
    for page in reader.pages:
        text = page.extract_text() or ""
        assert "Delivery date: 21/12/2026" in text
        assert "Signature: ____________________" in text


@needs_chromium
async def test_pdf_metadata_without_pdf_ua():
    import io

    from pypdf import PdfReader

    pdf = await agenerate_pdf(PAYLOAD, pdf_options={"metadata": {"keywords": "orders,q1"}})
    metadata = PdfReader(io.BytesIO(pdf)).metadata
    assert metadata.title == "Order"
    assert metadata.keywords == "orders,q1"


@needs_chromium
async def test_pdf_a_3b_with_attachment():
    import io

    from pypdf import PdfReader

    pdf = await agenerate_pdf(
        PAYLOAD,
        pdf_options={
            "pdf_a": "3b",
            "attachments": [{"name": "data.csv", "data": b"a,b\n1,2\n", "mime_type": "text/csv"}],
        },
    )
    reader = PdfReader(io.BytesIO(pdf))
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-1.7")
    assert root["/OutputIntents"]
    assert "pdfaid:part>3</pdfaid:part>" in root["/Metadata"].get_object().get_data().decode("utf-8")
    assert reader.attachments["data.csv"] == [b"a,b\n1,2\n"]


@pytest.mark.parametrize(
    ("pdf_a", "conformance"),
    [("4", None), ("4e", "E"), ("4f", "F")],
)
@needs_chromium
async def test_pdf_a_4_variants(pdf_a, conformance):
    import io

    from pypdf import PdfReader

    options = {"pdf_a": pdf_a}
    if pdf_a == "4f":
        options["attachments"] = [{"name": "data.xml", "data": b"<x/>", "mime_type": "application/xml"}]
    pdf = await agenerate_pdf(PAYLOAD, pdf_options=options)
    reader = PdfReader(io.BytesIO(pdf))
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-2.0")
    assert root["/OutputIntents"]
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "pdfaid:part>4</pdfaid:part>" in xmp
    assert "pdfaid:rev>2020</pdfaid:rev>" in xmp
    if conformance is None:
        assert "pdfaid:conformance" not in xmp
    else:
        assert f"pdfaid:conformance>{conformance}</pdfaid:conformance>" in xmp
    if pdf_a == "4f":
        assert reader.attachments["data.xml"] == [b"<x/>"]


@needs_chromium
async def test_pdf_ua2_markers_and_structure():
    import io

    from pypdf import PdfReader

    pdf = await agenerate_pdf(PAYLOAD, pdf_options={"pdf_ua2": True})
    reader = PdfReader(io.BytesIO(pdf))
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-2.0")
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfuaid:part>2</pdfuaid:part>" in xmp
    assert "<pdfuaid:rev>2024</pdfuaid:rev>" in xmp
    assert "/Namespaces" in root["/StructTreeRoot"].get_object()


@needs_chromium
async def test_pdf_reproducible_output():
    import asyncio

    payload = {**PAYLOAD, "meta": {**PAYLOAD["meta"], "printed_at": "2026-01-01 00:00"}}
    first = await agenerate_pdf(payload, pdf_options={"reproducible": True})
    await asyncio.sleep(1.1)  # a different wall-clock second
    second = await agenerate_pdf(payload, pdf_options={"reproducible": True})
    assert first == second
    assert b"D:20000101000000Z" in first


@needs_chromium
async def test_pdf_encryption_aes256():
    import io

    from pypdf import PdfReader

    pdf = await agenerate_pdf(
        PAYLOAD,
        pdf_options={"encryption": {"user_password": "user", "owner_password": "owner", "permissions": {"copy": False}}},
    )
    reader = PdfReader(io.BytesIO(pdf))
    assert reader.is_encrypted
    assert reader.decrypt("user") == 1
    assert reader.metadata.title == "Order"


@needs_chromium
async def test_agenerate_pdf_from_toon():
    pdf = await agenerate_pdf_from_toon("meta:\n  title: T\n  mode: exact\ndata[1]:\n  - product: Pen")
    assert pdf.startswith(b"%PDF")


@needs_chromium
async def test_agenerate_pdf_reuses_shared_browser():
    # Second call on the same loop: exercises pool reuse without relaunching the browser.
    assert (await agenerate_pdf(PAYLOAD)).startswith(b"%PDF")
    assert (await agenerate_pdf(PAYLOAD)).startswith(b"%PDF")


@needs_chromium
async def test_pdf_with_logo_watermark_toc_and_image():
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    payload = {
        "meta": {"title": "T", "company": "ACME", "logo": png, "watermark": {"text": "DRAFT", "opacity": 0.1}},
        "sections": [
            {"type": "toc", "title": "Contents"},
            {"type": "text", "title": "Intro", "paragraphs": ["Hello."]},
            {"type": "image", "title": "Logo", "src": png, "alt": "ACME logo", "width": 80},
            {
                "type": "table",
                "title": "Sales",
                "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
                "data": [{"product": "Pen"}],
            },
        ],
    }
    pdf = await agenerate_pdf(payload)
    assert pdf.startswith(b"%PDF")
    assert b"/Outlines" in pdf


@needs_chromium
async def test_agenerate_many_e2e():
    from isis_report_lib import agenerate_many

    results = await agenerate_many([PAYLOAD, PAYLOAD, PAYLOAD], max_concurrency=2)
    assert len(results) == 3
    assert all(pdf.startswith(b"%PDF") for pdf in results)


@needs_chromium
async def test_outbound_blocked_by_default_and_allowed_per_host(tmp_path):
    """Deny-by-default route guard, verified against a hermetic local server."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    hits: list[str] = []
    pixel = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01"
        b"\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(pixel)))
            self.end_headers()
            self.wfile.write(pixel)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        tpl = tmp_path / "img.jinja"
        tpl.write_text(f'<html><body><img src="http://127.0.0.1:{port}/p.png"></body></html>', encoding="utf-8")
        payload = {"meta": {"title": "T"}, "data": []}
        denied = await agenerate_pdf(payload, template_dir=tmp_path, template_name="img.jinja")
        assert denied.startswith(b"%PDF")
        assert hits == []
        allowed = await agenerate_pdf(payload, template_dir=tmp_path, template_name="img.jinja", allowed_hosts=["127.0.0.1"])
        assert allowed.startswith(b"%PDF")
        assert hits == ["/p.png"]
    finally:
        server.shutdown()
        thread.join(timeout=5)


@needs_chromium
async def test_debug_dump_writes_html_png_and_trace(tmp_path):
    debug = tmp_path / "debug"
    pdf = await agenerate_pdf(PAYLOAD, debug_dir=debug)
    assert pdf.startswith(b"%PDF")
    html = (debug / "report.html").read_text(encoding="utf-8")
    assert "<html" in html.lower()
    assert "Pen" in html
    assert (debug / "report.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert (debug / "trace.zip").read_bytes().startswith(b"PK")
