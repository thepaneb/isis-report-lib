"""PDF backend selection and experimental WeasyPrint capability tests."""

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
        ({"tagged": True}, "tagged"),
        ({"outline": True}, "outline"),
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

        def write_pdf(self, stylesheets):
            seen["stylesheets"] = stylesheets
            return b"%PDF-stub"

    class FakeCSS:
        def __init__(self, string):
            self.string = string

    monkeypatch.setitem(sys.modules, "weasyprint", types.SimpleNamespace(HTML=FakeHTML, CSS=FakeCSS))
    pdf = render_weasyprint(
        "<html/>",
        {"format": "Letter", "landscape": True, "margin": {"top": "1in", "right": "2in"}, "weasyprint_footer_left": "Printed on X"},
    )
    assert pdf == b"%PDF-stub"
    assert seen["html"] == "<html/>"
    assert "size: Letter landscape" in seen["stylesheets"][0].string
    assert "margin: 1in 2in .4in .15in" in seen["stylesheets"][0].string
    assert '@bottom-center { content: "Page " counter(page) " of " counter(pages)' in seen["stylesheets"][0].string
    assert '@bottom-left { content: "Printed on X"' in seen["stylesheets"][0].string
    assert any("hr.divider" in stylesheet.string for stylesheet in seen["stylesheets"])
    assert seen["fetcher"]("data:text/plain;base64,b2s=") == {"string": b"ok", "mime_type": "text/plain"}
    with pytest.raises(ValueError, match="external resources"):
        seen["fetcher"]("https://example.com/font.woff")


def test_weasyprint_page_css_width_height():
    css = _page_css({"width": "8in", "height": "11in", "margin": "1in"})
    assert "size: 8in 11in" in css
    assert "margin: 1in" in css
    assert 'content: "Page " counter(page) " of " counter(pages)' in css


def test_weasyprint_missing_dependency(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "weasyprint", None)
    with pytest.raises(ImportError, match="weasyprint"):
        render_weasyprint("<html/>", {})


def test_data_url_fetcher_decodes_data_uri():
    assert _deny_external_urls("data:text/plain;base64,b2s=") == {"string": b"ok", "mime_type": "text/plain"}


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
    assert "outline" not in seen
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
