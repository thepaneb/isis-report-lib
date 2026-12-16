"""PDF/UA and metadata wiring tests."""

import pytest

from isis_report_lib.pdf import _normalize_pdf_options


def test_pdf_ua_forces_tagged_and_disables_header_footer():
    options, _ = _normalize_pdf_options({"pdf_ua": True, "format": "A4"})
    assert options["tagged"] is True
    assert options["display_header_footer"] is False


def test_pdf_ua2_forces_tagged_and_disables_header_footer():
    options, _ = _normalize_pdf_options({"pdf_ua2": True, "format": "A4"})
    assert options["tagged"] is True
    assert options["display_header_footer"] is False


def test_pdf_ua2_rejects_conflicts():
    with pytest.raises(ValueError, match="cannot be combined"):
        _normalize_pdf_options({"pdf_ua": True, "pdf_ua2": True})
    with pytest.raises(ValueError, match="boolean"):
        _normalize_pdf_options({"pdf_ua2": "yes"})


def test_pdf_ua_rejects_conflicts():
    with pytest.raises(ValueError, match="tagged=True"):
        _normalize_pdf_options({"pdf_ua": True, "tagged": False})
    with pytest.raises(ValueError, match="header/footer"):
        _normalize_pdf_options({"pdf_ua": True, "footer_template": "<div/>"})
    with pytest.raises(ValueError, match="boolean"):
        _normalize_pdf_options({"pdf_ua": "yes"})


async def test_service_adds_metadata_and_pdf_ua(monkeypatch):
    from isis_report_lib import pdf
    from isis_report_lib.service import TabularReportService

    seen = {}

    async def fake_pdf(html, allowed_hosts=None, debug_dir=None, **options):
        seen.update(options)
        return b"%PDF-fake"

    monkeypatch.setattr(pdf, "get_pdf_from_html", fake_pdf)
    service = TabularReportService(pdf_options={"pdf_ua": True})
    result = await service.execute(
        {
            "meta": {"title": "Board Pack", "company": "ACME", "sub_title": "Q1", "locale": "pt-BR"},
            "layout": {"value": {"label": "Value"}},
            "data": [{"value": "ok"}],
        }
    )
    assert result == b"%PDF-fake"
    assert seen["pdf_ua"] is True
    assert seen["metadata"] == {
        "title": "Board Pack",
        "author": "ACME",
        "subject": "Q1",
        "language": "pt-BR",
        "creator": "isis-report-lib",
    }
    assert "footer_template" not in seen


async def test_service_adds_metadata_for_encryption(monkeypatch):
    from isis_report_lib import pdf
    from isis_report_lib.service import TabularReportService

    seen = {}

    async def fake_pdf(html, allowed_hosts=None, debug_dir=None, **options):
        seen.update(options)
        return b"%PDF-fake"

    monkeypatch.setattr(pdf, "get_pdf_from_html", fake_pdf)
    service = TabularReportService(pdf_options={"encryption": {"user_password": "secret"}})
    await service.execute(
        {
            "meta": {"title": "Board Pack", "company": "ACME", "locale": "pt-BR"},
            "layout": {"value": {"label": "Value"}},
            "data": [{"value": "ok"}],
        }
    )
    assert seen["encryption"] == {"user_password": "secret"}
    assert seen["metadata"]["title"] == "Board Pack"
    assert seen["metadata"]["author"] == "ACME"
    assert "footer_template" in seen


async def test_service_merges_explicit_metadata(monkeypatch):
    from isis_report_lib import pdf
    from isis_report_lib.service import TabularReportService

    seen = {}

    async def fake_pdf(html, allowed_hosts=None, debug_dir=None, **options):
        seen.update(options)
        return b"%PDF-fake"

    monkeypatch.setattr(pdf, "get_pdf_from_html", fake_pdf)
    service = TabularReportService(pdf_options={"metadata": {"title": "Custom", "keywords": "a,b"}})
    await service.execute(
        {
            "meta": {"title": "Board Pack", "company": "ACME", "locale": "en-US"},
            "layout": {"value": {"label": "Value"}},
            "data": [{"value": "ok"}],
        }
    )
    assert seen["metadata"]["title"] == "Custom"
    assert seen["metadata"]["author"] == "ACME"
    assert seen["metadata"]["keywords"] == "a,b"


async def test_service_rejects_invalid_metadata():
    from isis_report_lib.service import TabularReportService

    service = TabularReportService(pdf_options={"metadata": "bad"})
    with pytest.raises(ValueError, match="metadata must be an object"):
        await service.execute(
            {
                "meta": {"title": "Board Pack"},
                "layout": {"value": {"label": "Value"}},
                "data": [{"value": "ok"}],
            }
        )


def test_render_html_title_and_table_scope():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {"title": "Board Pack"},
            "layout": {
                "company": {"label": "Company"},
                "orders": {"total": {"label": "Total", "format_mask": "float"}},
            },
            "data": [{"company": "ACME", "orders": [{"total": 1.5}]}],
        }
    )
    assert "<title>Board Pack</title>" in html
    assert 'scope="col"' in html


def test_weasyprint_rejects_pdf_ua_and_metadata():
    from isis_report_lib.pdf_backends import render_weasyprint

    with pytest.raises(ValueError, match="PDF/UA"):
        render_weasyprint("<html/>", {"pdf_ua": True})
    with pytest.raises(ValueError, match="PDF/UA"):
        render_weasyprint("<html/>", {"pdf_ua2": True})
    with pytest.raises(ValueError, match="PDF/A"):
        render_weasyprint("<html/>", {"pdf_a": "2b"})
    with pytest.raises(ValueError, match="attachments"):
        render_weasyprint("<html/>", {"attachments": [{"name": "a", "data": b"x"}]})
    with pytest.raises(ValueError, match="encryption"):
        render_weasyprint("<html/>", {"encryption": {"user_password": "u"}})
    with pytest.raises(ValueError, match="reproducible"):
        render_weasyprint("<html/>", {"reproducible": True})
    with pytest.raises(ValueError, match="metadata"):
        render_weasyprint("<html/>", {"metadata": {"title": "T"}})


async def test_get_pdf_from_html_rejects_invalid_pdfa():
    from isis_report_lib.pdf import get_pdf_from_html

    with pytest.raises(ValueError, match="PDF/A conformance"):
        await get_pdf_from_html("<html/>", pdf_a="4a")


async def test_get_pdf_from_html_rejects_encryption_conflicts_before_rendering():
    from isis_report_lib.pdf import get_pdf_from_html

    with pytest.raises(ValueError, match="cannot be combined"):
        await get_pdf_from_html("<html/>", pdf_a="2b", encryption={"user_password": "u"})
    with pytest.raises(ValueError, match="cannot be combined"):
        await get_pdf_from_html("<html/>", pdf_ua=True, encryption={"user_password": "u"})


async def test_get_pdf_from_html_rejects_pdfa4_conflicts():
    from isis_report_lib.pdf import get_pdf_from_html

    with pytest.raises(ValueError, match="requires at least one embedded file"):
        await get_pdf_from_html("<html/>", pdf_a="4f")
    with pytest.raises(ValueError, match="PDF/A-compliant embedded files"):
        await get_pdf_from_html("<html/>", pdf_a="4", attachments=[{"name": "a.txt", "data": b"x"}])
    with pytest.raises(ValueError, match="PDF/UA-1"):
        await get_pdf_from_html(
            "<html/>",
            pdf_a="4f",
            pdf_ua=True,
            attachments=[{"name": "a.txt", "data": b"x"}],
        )
