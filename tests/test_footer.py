"""Per-page PDF footer from ``meta.footer`` / ``layout.$footer``."""

from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

from isis_report_lib import LayoutError, PayloadError, Report
from isis_report_lib.service import TabularReportService, prepare_report


async def _pdf_options_for(payload: dict, pdf_options: dict | None = None) -> dict:
    service = TabularReportService(pdf_options=pdf_options)
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute(payload)
        return dict(mock_pdf.call_args.kwargs)


def test_default_footer_custom_lines_are_escaped_and_keep_standard_row():
    from isis_report_lib.pdf import default_footer

    html = default_footer(
        "2026-12-21 10:00",
        locale="en-US",
        footer=["Delivery date: 21/12/2026", "<script>alert(1)</script>", "Signature: ____"],
    )
    assert "Delivery date: 21/12/2026<br>&lt;script&gt;alert(1)&lt;/script&gt;<br>Signature: ____" in html
    assert "<script>" not in html
    assert "Printed on 2026-12-21 10:00" in html
    assert "pageNumber" in html and "powered by" in html
    assert html.index("Delivery date") < html.index("Printed on")
    assert "A<br>B" in default_footer(footer="A\nB")


def test_meta_footer_field_uses_first_record_and_layout_format():
    payload = {
        "meta": {
            "title": "Delivery receipt",
            "locale": "pt-BR",
            "footer": {
                "text": "Delivery date: {value}\nSignature: ____________________",
                "field": "delivery_date",
            },
        },
        "layout": {"delivery_date": {"label": "Delivery date", "format_mask": "dd/MM/yyyy"}},
        "data": [
            {"delivery_date": date(2026, 12, 21)},
            {"delivery_date": date(2027, 1, 2)},
        ],
    }
    report = Report(payload)
    assert report.meta["footer"]["lines"] == [
        "Delivery date: 21/12/2026",
        "Signature: ____________________",
    ]
    assert "{value}" not in report.meta["footer"]["text"]


async def test_service_prints_meta_footer_lines_and_expands_margin():
    payload = {
        "meta": {
            "title": "Delivery receipt",
            "locale": "en-US",
            "printed_at": "2026-12-21 10:00",
            "footer": "Delivery date: 21/12/2026\nSignature: ____________________",
        },
        "layout": {"value": {"label": "Value"}},
        "data": [{"value": "ok"}],
    }
    options = await _pdf_options_for(payload)
    footer = options["footer_template"]
    assert "Delivery date: 21/12/2026<br>Signature: ____________________" in footer
    assert "Printed on 2026-12-21 10:00" in footer
    assert "pageNumber" in footer
    assert options["margin"]["bottom"] == "0.70in"


def test_meta_footer_field_object_and_placeholder_variants():
    payload = {
        "meta": {
            "title": "Receipt",
            "locale": "en-US",
            "footer": {"text": "Date: {delivery_date}", "field": {"name": "delivery_date", "format_mask": "dd/MM/yyyy"}},
        },
        "layout": {"delivery_date": {"label": "Delivery date", "format_mask": "date"}},
        "data": [{"delivery_date": date(2026, 12, 21)}],
    }
    report = Report(payload)
    assert report.meta["footer"]["text"] == "Date: 21/12/2026"

    appended = {
        **payload,
        "meta": {
            "title": "Receipt",
            "locale": "en-US",
            "footer": {"text": "Date: ", "field": {"name": "delivery_date", "format_mask": "dd/MM/yyyy"}},
        },
    }
    assert Report(appended).meta["footer"]["text"] == "Date: 21/12/2026"


def test_layout_dollar_footer_alias_and_sections_first_record():
    payload = {
        "meta": {"title": "Receipt", "locale": "en-US"},
        "layout": {
            "delivery_date": {"label": "Delivery date", "format_mask": "dd/MM/yyyy"},
            "$footer": {"text": "Delivery date: ", "field": "delivery_date"},
        },
        "data": [{"delivery_date": date(2026, 12, 21)}],
    }
    assert Report(payload).meta["footer"]["lines"] == ["Delivery date: 21/12/2026"]

    sections = {
        "meta": {
            "title": "Composed",
            "locale": "en-US",
            "footer": {"text": "Date: {value}", "field": "delivery_date"},
        },
        "sections": [
            {"type": "text", "paragraphs": ["Hi"]},
            {
                "type": "table",
                "layout": {"delivery_date": {"label": "Delivery date", "format_mask": "dd/MM/yyyy"}},
                "data": [{"delivery_date": date(2026, 12, 21)}],
            },
        ],
    }
    assert Report(sections).meta["footer"]["text"] == "Date: 21/12/2026"


async def test_custom_footer_respects_explicit_margin_and_footer_template():
    payload = {
        "meta": {
            "title": "T",
            "locale": "en-US",
            "footer": "Custom line",
            "page": {"margins": {"bottom": "2in"}},
        },
        "layout": {"value": {"label": "Value"}},
        "data": [{"value": "ok"}],
    }
    options = await _pdf_options_for(payload)
    assert options["margin"]["bottom"] == "2in"
    assert "Custom line" in options["footer_template"]

    explicit = await _pdf_options_for(payload, {"footer_template": "CUSTOM"})
    assert explicit["footer_template"] == "CUSTOM"

    pdf_ua = await _pdf_options_for(payload, {"pdf_ua": True})
    assert "footer_template" not in pdf_ua


async def test_weasyprint_custom_footer_lines_and_margin():
    payload = {
        "meta": {
            "title": "T",
            "locale": "en-US",
            "printed_at": "2026-12-21 10:00",
            "footer": "Delivery date: 21/12/2026\nSignature: ____",
        },
        "layout": {"value": {"label": "Value"}},
        "data": [{"value": "ok"}],
    }
    options = await _pdf_options_for(payload, {"backend": "weasyprint"})
    assert "footer_template" not in options
    assert options["weasyprint_footer_left"] == "Delivery date: 21/12/2026\nSignature: ____\nPrinted on 2026-12-21 10:00"
    assert options["margin"]["bottom"] == "0.70in"


def test_footer_config_validation_is_field_aware():
    base = {
        "meta": {"title": "T"},
        "layout": {"a": {"label": "A"}},
        "data": [{"a": 1}],
    }
    for footer, field in [
        (123, "meta.footer"),
        ("   ", "meta.footer"),
        ({}, "meta.footer"),
        ({"text": 1}, "meta.footer.text"),
        ({"text": "x", "extra": 1}, "meta.footer.extra"),
        ({"text": "x", "field": 1}, "meta.footer.field"),
        ({"text": "x", "field": ""}, "meta.footer.field"),
        ({"text": "x", "field": {"format_mask": "date"}}, "meta.footer.field.name"),
        ({"text": "x", "field": {"name": "a", "other": 1}}, "meta.footer.field.other"),
        ({"text": "x", "field": {"name": "a", "format_mask": ""}}, "meta.footer.field.format_mask"),
        ({"text": "x", "field": {"name": "a", "timezone": "Not/AZone"}}, "meta.footer.field.timezone"),
        ({"text": "x", "field": {"name": "a", "rounding": "bad"}}, "meta.footer.field.rounding"),
    ]:
        with pytest.raises(PayloadError) as excinfo:
            prepare_report({**base, "meta": {"title": "T", "footer": footer}})
        assert excinfo.value.field == field, footer

    with pytest.raises(LayoutError) as excinfo:
        prepare_report({**base, "layout": {"a": {"label": "A"}, "$footer": 5}})
    assert excinfo.value.field == "layout.$footer"

    with pytest.raises(LayoutError) as excinfo:
        prepare_report({**base, "layout": {"a": {"label": "A"}, "$footer": {"text": "x", "bad": 1}}})
    assert excinfo.value.field == "layout.$footer.bad"

    with pytest.raises(PayloadError) as excinfo:
        prepare_report(
            {
                **base,
                "meta": {"title": "T", "footer": "Meta"},
                "layout": {"a": {"label": "A"}, "$footer": "Layout"},
            }
        )
    assert excinfo.value.field == "meta.footer"


def test_footer_field_substitutions_and_missing_field_errors():
    payload = {
        "meta": {
            "title": "T",
            "footer": {"text": "Status: {value}", "field": {"name": "status"}},
        },
        "layout": {"status": {"label": "Status", "format_mask": "str", "substitutions": {"A": "Active"}}},
        "data": [{"status": "A"}],
    }
    assert Report(payload).meta["footer"]["text"] == "Status: Active"

    with pytest.raises(PayloadError) as excinfo:
        prepare_report(
            {
                "meta": {"title": "T", "footer": {"text": "Status: {value}", "field": {"name": "status"}}},
                "layout": {"status": {"label": "Status", "format_mask": "str", "substitutions": "bad"}},
                "data": [{"status": 1}],
            }
        )
    assert excinfo.value.field == "meta.footer.field.substitutions"
