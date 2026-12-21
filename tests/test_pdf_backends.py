"""PDF backend selection and experimental WeasyPrint capability tests."""

import io

import pytest

from isis_report_lib.pdf_backends import (
    _deny_external_urls,
    _page_css,
    render_weasyprint,
    resolve_backend,
)


def test_backend_defaults_to_chromium(monkeypatch):
    monkeypatch.delenv("ISIS_REPORT_PDF_BACKEND", raising=False)
    assert resolve_backend({}) == "chromium"


def test_backend_env_fallback(monkeypatch):
    monkeypatch.setenv("ISIS_REPORT_PDF_BACKEND", "weasyprint")
    assert resolve_backend({}) == "weasyprint"
    assert resolve_backend({"backend": "chromium"}) == "chromium"


def test_backend_invalid_value():
    with pytest.raises(ValueError, match="Invalid PDF backend"):
        resolve_backend({"backend": "pagedjs"})
    with pytest.raises(ValueError, match="Invalid PDF backend"):
        resolve_backend({"backend": 1})


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"page_ranges": "1-2"}, "page_ranges"),
        ({"scale": 0.5}, "scale"),
        ({"timeout": 1000}, "timeout"),
        ({"display_header_footer": True}, "header/footer"),
        ({"header_template": "<div/>"}, "header_template"),
        ({"prefer_css_page_size": True}, "prefer_css_page_size"),
        ({"print_background": False}, "print_background"),
        ({"width": "8in"}, "width and height"),
    ],
)
def test_weasyprint_rejects_unsupported_options(options, message):
    with pytest.raises(ValueError, match=message):
        render_weasyprint("<html></html>", options)


def test_weasyprint_rejects_rtl_documents():
    with pytest.raises(ValueError, match="right-to-left"):
        render_weasyprint('<html dir="rtl"><body>ok</body></html>', {})
    with pytest.raises(ValueError, match="right-to-left"):
        render_weasyprint("<html><body DIR='RTL'>ok</body></html>", {})


def test_weasyprint_rejects_network_and_debug():
    with pytest.raises(ValueError, match="allowed_hosts"):
        render_weasyprint("<html></html>", {}, allowed_hosts=["example.com"])
    with pytest.raises(ValueError, match="debug_dir"):
        render_weasyprint("<html></html>", {}, debug_dir="out/debug")


async def test_get_pdf_from_html_dispatches_weasyprint(monkeypatch):
    from isis_report_lib import pdf

    seen = {}

    def fake_render(html, options, allowed_hosts, debug_dir):
        seen.update(html=html, options=options, allowed_hosts=allowed_hosts, debug_dir=debug_dir)
        return b"%PDF-weasyprint"

    monkeypatch.setattr(pdf, "render_weasyprint", fake_render)
    result = await pdf.get_pdf_from_html("<html>ok</html>", backend="weasyprint", format="A4")
    assert result == b"%PDF-weasyprint"
    assert seen["html"] == "<html>ok</html>"
    assert "backend" not in seen["options"]
    assert seen["options"]["format"] == "A4"


def test_weasyprint_stub_render_and_page_css(monkeypatch):
    import sys
    import types

    seen = {}

    class FakeHTML:
        def __init__(self, string, url_fetcher):
            seen["html"] = string
            seen["fetcher"] = url_fetcher

        def write_pdf(self, **kwargs):
            seen["pdf_kwargs"] = kwargs
            return b"%PDF-stub"

    class FakeCSS:
        def __init__(self, string):
            self.string = string

    monkeypatch.setitem(sys.modules, "weasyprint", types.SimpleNamespace(HTML=FakeHTML, CSS=FakeCSS, DEFAULT_OPTIONS={"pdf_tags": False}))
    pdf = render_weasyprint(
        "<html/>",
        {"format": "Letter", "landscape": True, "margin": {"top": "1in", "right": "2in"}, "weasyprint_footer_left": "Printed on X"},
    )
    assert pdf == b"%PDF-stub"
    assert seen["html"] == "<html/>"
    stylesheets = seen["pdf_kwargs"]["stylesheets"]
    assert "size: Letter landscape" in stylesheets[0].string
    assert "margin: 1in 2in .4in .15in" in stylesheets[0].string
    assert '@bottom-center { content: "Page " counter(page) " of " counter(pages)' in stylesheets[0].string
    assert '@bottom-left { content: "Printed on X"' in stylesheets[0].string
    assert '@bottom-right { content: "powered by";' in stylesheets[0].string
    assert "data:image/svg+xml" in stylesheets[0].string
    assert "background-size: 28px 28px" in stylesheets[0].string
    assert any("hr.divider" in stylesheet.string for stylesheet in stylesheets)
    assert any("bookmark-level: none" in stylesheet.string for stylesheet in stylesheets)
    assert "pdf_tags" not in seen["pdf_kwargs"]
    assert seen["fetcher"]("data:text/plain;base64,b2s=") == {"string": b"ok", "mime_type": "text/plain"}
    with pytest.raises(ValueError, match="external resources"):
        seen["fetcher"]("https://example.com/font.woff")


def test_weasyprint_outline_and_tagged(monkeypatch):
    import sys
    import types

    seen = {}

    class FakeHTML:
        def __init__(self, string, url_fetcher):
            pass

        def write_pdf(self, **kwargs):
            seen["pdf_kwargs"] = kwargs
            return b"%PDF-stub"

    class FakeCSS:
        def __init__(self, string):
            self.string = string

    monkeypatch.setitem(sys.modules, "weasyprint", types.SimpleNamespace(HTML=FakeHTML, CSS=FakeCSS, DEFAULT_OPTIONS={"pdf_tags": False}))
    render_weasyprint("<html/>", {"outline": True})
    assert seen["pdf_kwargs"]["pdf_tags"] is True
    assert not any("bookmark-level: none" in style.string for style in seen["pdf_kwargs"]["stylesheets"])

    render_weasyprint("<html/>", {"outline": False, "tagged": True})
    assert seen["pdf_kwargs"]["pdf_tags"] is True
    assert any("bookmark-level: none" in style.string for style in seen["pdf_kwargs"]["stylesheets"])

    render_weasyprint("<html/>", {})
    assert "pdf_tags" not in seen["pdf_kwargs"]


def test_weasyprint_tagged_requires_support(monkeypatch):
    import sys
    import types

    class FakeHTML:
        def __init__(self, string, url_fetcher):
            pass

        def write_pdf(self, **kwargs):  # pragma: no cover - guarded before the call
            raise AssertionError("write_pdf should not be called")

    class FakeCSS:
        def __init__(self, string):
            pass

    monkeypatch.setitem(sys.modules, "weasyprint", types.SimpleNamespace(HTML=FakeHTML, CSS=FakeCSS))
    with pytest.raises(ValueError, match="WeasyPrint >= 66"):
        render_weasyprint("<html/>", {"tagged": True})


def test_weasyprint_page_css_width_height():
    css = _page_css({"width": "8in", "height": "11in", "margin": "1in", "weasyprint_footer_left": "Printed on X"})
    assert "size: 8in 11in" in css
    assert "margin: 1in" in css
    assert 'content: "Page " counter(page) " of " counter(pages)' in css
    # Footer parity with Chromium: 10px text aligned to the top of the bottom
    # margin, with the brand logo and page-edge padding at the same offsets.
    assert "font-size: 10px" in css
    assert "vertical-align: top" in css
    assert "padding-left: 0.25in" in css
    assert "padding-right: 52px" in css
    assert "background-position: right 24px top" in css


def test_weasyprint_page_css_multiline_footer():
    css = _page_css({"weasyprint_footer_left": "Line 1\nLine 2"})
    assert 'content: "Line 1\\A Line 2"' in css
    assert "white-space: pre-wrap" in css


def test_weasyprint_missing_dependency(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "weasyprint", None)
    with pytest.raises(ImportError, match="weasyprint"):
        render_weasyprint("<html/>", {})


def _fetcher_payload(url):
    result = _deny_external_urls(url)
    if isinstance(result, dict):
        return result["string"], result["mime_type"]
    return result.read(), result.content_type


def test_data_url_fetcher_decodes_data_uri():
    assert _fetcher_payload("data:text/plain;base64,b2s=") == (b"ok", "text/plain")
    assert _fetcher_payload("data:text/plain,hello%20world") == (b"hello world", "text/plain")
    with pytest.raises(ValueError, match="external resources"):
        _deny_external_urls("https://example.com/font.woff")


async def test_service_passes_weasyprint_footer(monkeypatch):
    from isis_report_lib import pdf
    from isis_report_lib.service import TabularReportService

    seen = {}

    async def fake_pdf(html, allowed_hosts=None, debug_dir=None, **options):
        seen.update(options)
        return b"%PDF-service-weasyprint"

    monkeypatch.setattr(pdf, "get_pdf_from_html", fake_pdf)
    service = TabularReportService(pdf_options={"backend": "weasyprint"})
    result = await service.execute(
        {
            "meta": {"title": "Weasy", "locale": "en-US"},
            "layout": {"value": {"label": "Value"}},
            "data": [{"value": "ok"}],
        }
    )
    assert result == b"%PDF-service-weasyprint"
    assert seen["outline"] is True
    assert "footer_template" not in seen
    assert seen["weasyprint_footer_left"].startswith("Printed on ")


def test_weasyprint_integration_when_available():
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError) as exc:
        pytest.skip(f"WeasyPrint is not importable: {exc}")
    from isis_report_lib import generate_pdf, render_html

    html = render_html({"meta": {"title": "WeasyPrint"}, "data": [{"value": "ok"}], "layout": {"value": {"label": "V"}}})
    assert render_weasyprint(html, {"format": "A4"}).startswith(b"%PDF")
    pdf = generate_pdf(
        {"meta": {"title": "WeasyPrint"}, "data": [{"value": "ok"}], "layout": {"value": {"label": "V"}}},
        {"backend": "weasyprint", "format": "A4"},
    )
    assert pdf.startswith(b"%PDF")


def test_weasyprint_outline_and_tags_when_available():
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError) as exc:
        pytest.skip(f"WeasyPrint is not importable: {exc}")
    from pypdf import PdfReader

    from isis_report_lib import render_html

    html = render_html({"meta": {"title": "WeasyPrint"}, "data": [{"value": "ok"}], "layout": {"value": {"label": "V"}}})
    tagged = PdfReader(io.BytesIO(render_weasyprint(html, {"format": "A4", "outline": True}))).trailer["/Root"]
    assert "/Outlines" in tagged
    assert "/StructTreeRoot" in tagged
    plain = PdfReader(io.BytesIO(render_weasyprint(html, {"format": "A4", "outline": False}))).trailer["/Root"]
    assert "/Outlines" not in plain
    assert "/StructTreeRoot" not in plain
