"""PDF backend selection and experimental WeasyPrint capability tests."""

import pytest

from isis_report_lib.pdf_backends import render_weasyprint, resolve_backend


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
