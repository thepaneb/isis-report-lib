"""HTML rendering tests (no browser needed) and pipeline tests with mocks."""

import asyncio
import json
import re
from unittest.mock import AsyncMock, patch

import pytest

from isis_report_lib import arender_html, render_html, render_html_from_toon
from isis_report_lib.layout import build_report
from isis_report_lib.service import TabularReportService

PAYLOAD = {
    "meta": {"title": "Order", "sub_title": "2024", "mode": "exact"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
        },
    },
    "data": [{"company": "ACME", "orders": [{"order": 750, "total": 4000}]}],
}


def test_render_html_template_format_data_no_layout():
    html = render_html({"meta": {"title": "T"}, "data": [{"fields": {"name": "John"}}]})
    assert "John" in html


def test_render_html_sync_contains_values():
    html = render_html(PAYLOAD)
    assert "Order" in html
    assert "ACME" in html
    assert "750" in html
    assert "4.000,00" in html


def test_render_html_respects_meta_locale():
    payload = {
        "meta": {"title": "Order", "mode": "exact", "locale": "en-US"},
        "layout": {
            "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
        },
        "data": [{"total": 4000}],
    }
    html = render_html(payload)
    assert "4,000.00" in html


async def test_arender_html_matches_sync():
    assert await arender_html(PAYLOAD) == render_html(PAYLOAD)


def test_render_html_from_toon():
    html = render_html_from_toon("meta:\n  title: T\n  mode: exact\ndata[1]:\n  - name: John")
    assert "John" in html


def test_accent_color_overrides_brand():
    html = render_html({"meta": {"title": "T", "accent_color": "#FF0000"}, "data": []})
    assert "--brand-color: #FF0000" in html


def test_default_brand_color_without_accent():
    html = render_html({"meta": {"title": "T"}, "data": []})
    assert "--brand-color: #0A2F46" in html
    assert "accent_color" not in html


async def test_generate_pdf_sync_api_inside_running_loop():
    """Sync API called with a running loop uses the helper thread and returns the PDF (mock)."""
    from isis_report_lib import generate_pdf

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        assert generate_pdf(PAYLOAD).startswith(b"%PDF")
        mock_pdf.assert_awaited_once()


def test_generate_pdf_accepts_report_payload_model():
    from isis_report_lib import ReportPayload, generate_pdf

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        payload = ReportPayload(meta={"title": "T"}, data=[{"a": 1}])
        assert generate_pdf(payload).startswith(b"%PDF")


def test_generate_pdf_from_toon_sync():
    from isis_report_lib import generate_pdf_from_toon

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        assert generate_pdf_from_toon("meta:\n  title: T\n  mode: exact\ndata[1]:\n  - a: 1").startswith(b"%PDF")


def test_package_version_fallback(monkeypatch):
    import importlib
    import importlib.metadata

    import isis_report_lib

    def boom(name):
        from isis_report_lib import PackageNotFoundError

        raise PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", boom)
    try:
        reloaded = importlib.reload(isis_report_lib)
        assert reloaded.__version__ == "0.0.0+unknown"
    finally:
        importlib.reload(isis_report_lib)


def test_render_report_html_sync_entrypoint():
    from isis_report_lib.rendering import render_report_html

    html = render_report_html(dataset={"groups": []}, layout={"groups": {"header": []}}, meta={"title": "T"})
    assert "T" in html


def test_render_html_inline_css():
    html = render_html({"meta": {"title": "T"}, "data": [{"a": 1}]}, inline_css=True)
    assert "<style" not in html
    assert 'style="' in html
    plain = render_html({"meta": {"title": "T"}, "data": [{"a": 1}]})
    assert "<style>" in plain or "<style" in plain


def test_inline_css_missing_extra(monkeypatch):
    import sys

    from isis_report_lib import rendering

    monkeypatch.setitem(sys.modules, "css_inline", None)
    with pytest.raises(ImportError, match="pip install isis-report-lib\\[email\\]"):
        rendering._inline_css("<html></html>")


def test_render_with_custom_template_dir(tmp_path):
    tpl = tmp_path / "custom.jinja"
    tpl.write_text("<html><body>CUSTOM:{{ meta.title }}</body></html>", encoding="utf-8")
    html = render_html({"meta": {"title": "Hi"}, "data": []}, template_dir=tmp_path, template_name="custom.jinja")
    assert "CUSTOM:Hi" in html


def test_render_custom_dir_falls_back_to_bundled(tmp_path):
    html = render_html(PAYLOAD, template_dir=tmp_path)
    assert "ACME" in html


def test_custom_template_head_block_injects_styles_after_bundled(tmp_path):
    tpl = tmp_path / "brand.jinja"
    tpl.write_text(
        "{% extends 'tabular.jinja' %}\n"
        "{% block head %}<style>"
        "@font-face { font-family: 'Brand Sans'; src: url('data:font/woff2;base64,AAAA') format('woff2'); }"
        ":root { --custom-font: 'Brand Sans', Arial, sans-serif; }"
        "</style>{% endblock %}\n",
        encoding="utf-8",
    )
    html = render_html(PAYLOAD, template_dir=tmp_path, template_name="brand.jinja")
    head = html.split("</head>", 1)[0]
    assert "@font-face" in head and "data:font/woff2;base64,AAAA" in head
    assert "--custom-font: 'Brand Sans', Arial, sans-serif" in head
    assert head.index("--custom-font: 'Brand Sans'") > head.index("--custom-font: sans-serif")


def test_render_missing_template_dir_fails():
    with pytest.raises(ValueError, match="Template directory not found"):
        render_html(PAYLOAD, template_dir="/nonexistent-dir")


async def test_generate_with_custom_template_uses_it(tmp_path):
    from unittest.mock import AsyncMock, patch

    tpl = tmp_path / "custom.jinja"
    tpl.write_text("<html><body>CUSTOM</body></html>", encoding="utf-8")
    service = TabularReportService(template_dir=tmp_path, template_name="custom.jinja")
    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        assert await service.execute(PAYLOAD) == b"%PDF-1.4"
        (html,) = mock_pdf.call_args.args
        assert "CUSTOM" in html


def test_render_html_infers_layout_without_layout_key():
    html = render_html({"meta": {"title": "T"}, "data": [{"name": "John", "age": 30}]})
    assert "John" in html


async def test_execute_success_with_mocks():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        result = await service.execute(PAYLOAD)
        assert result == b"%PDF-1.4"


async def test_execute_fills_printed_at_by_default():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T"}, "data": []})
        meta = mock_render.call_args.kwargs["meta"]
        assert meta["title"] == "T"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", meta["printed_at"])


async def test_execute_with_template_format_data_no_layout():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        payload = {"meta": {"title": "T"}, "data": [{"fields": {"name": "John"}}]}
        assert await service.execute(payload) == b"%PDF-1.4"
        assert mock_render.call_args.kwargs["dataset"] == {"groups": payload["data"], "summary": None}


async def test_execute_keeps_explicit_printed_at():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T", "printed_at": "custom"}, "data": []})
        assert mock_render.call_args.kwargs["meta"]["printed_at"] == "custom"


def test_default_footer_layout():
    from isis_report_lib.pdf import default_footer

    html = default_footer("2024-01-01 10:00")
    assert "powered by" in html
    assert "<svg" in html
    assert "Impresso em 2024-01-01 10:00" in html
    assert "pageNumber" in html
    assert html.index("Impresso em") < html.index("Página") < html.index("powered by")


def test_default_footer_english():
    from isis_report_lib.pdf import default_footer

    html = default_footer("2024-01-01 10:00", locale="en-US")
    assert "Printed on 2024-01-01 10:00" in html
    assert "Page <span" in html and " of <span" in html


def test_default_footer_locale_labels():
    from isis_report_lib.pdf import default_footer, footer_labels

    cases = {
        "es-ES": "Impreso el",
        "fr-FR": "Imprimé le",
        "de-DE": "Gedruckt am",
        "it-IT": "Stampato il",
        "nl-NL": "Afgedrukt op",
        "ja-JP": "Printed on",
    }
    for locale, printed in cases.items():
        assert printed in default_footer("2024-01-01 10:00", locale=locale), locale
        assert footer_labels(locale)[0] == printed


def test_footer_labels_fall_back_to_english():
    from isis_report_lib.pdf import footer_labels

    assert footer_labels(None) == ("Printed on", "Page", "of")
    assert footer_labels("xx-YY") == ("Printed on", "Page", "of")
    assert footer_labels("PT_br") == ("Impresso em", "Página", "de")


def test_default_footer_without_date():
    from isis_report_lib.pdf import default_footer

    assert "pageNumber" in default_footer()
    assert "Printed on" not in default_footer()


async def test_execute_puts_printed_at_in_pdf_footer():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T", "printed_at": "2024-01-01 10:00"}, "data": []})
        footer = mock_pdf.call_args.kwargs["footer_template"]
        assert "Impresso em 2024-01-01 10:00" in footer


async def test_execute_footer_follows_meta_locale():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T", "locale": "en-US"}, "data": []})
        assert "Printed on" in mock_pdf.call_args.kwargs["footer_template"]


async def test_execute_keeps_custom_footer_template():
    service = TabularReportService(pdf_options={"footer_template": "CUSTOM"})
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T"}, "data": []})
        assert mock_pdf.call_args.kwargs["footer_template"] == "CUSTOM"


async def test_execute_maps_meta_page_to_pdf_options():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T", "page": {"size": "Letter", "orientation": "landscape"}}, "data": []})
        kwargs = mock_pdf.call_args.kwargs
        assert kwargs["format"] == "Letter"
        assert kwargs["landscape"] is True
        assert kwargs["margin"]["top"] == ".15in"


async def test_execute_forwards_pdf_accessibility_options():
    service = TabularReportService(pdf_options={"outline": True, "tagged": True, "prefer_css_page_size": True})
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T"}, "data": []})
        kwargs = mock_pdf.call_args.kwargs
        assert kwargs["outline"] is True
        assert kwargs["tagged"] is True
        assert kwargs["prefer_css_page_size"] is True


async def test_execute_forwards_new_pdf_options_and_width_overrides_format():
    service = TabularReportService(
        pdf_options={
            "scale": 0.8,
            "page_ranges": "1-2",
            "width": "8.5in",
            "height": "11in",
            "print_background": False,
            "timeout": 2500,
        }
    )
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T", "page": {"size": "A4"}}, "data": []})
        kwargs = mock_pdf.call_args.kwargs
        assert "format" not in kwargs
        assert kwargs["width"] == "8.5in"
        assert kwargs["height"] == "11in"
        assert kwargs["scale"] == 0.8
        assert kwargs["page_ranges"] == "1-2"
        assert kwargs["print_background"] is False
        assert kwargs["timeout"] == 2500


async def test_execute_enables_pdf_outline_by_default():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T"}, "data": []})
        assert mock_pdf.call_args.kwargs["outline"] is True


async def test_execute_pdf_outline_can_be_disabled():
    service = TabularReportService(pdf_options={"outline": False})
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T"}, "data": []})
        assert mock_pdf.call_args.kwargs["outline"] is False


async def test_agenerate_many_keeps_input_order():
    from isis_report_lib import agenerate_many

    calls = []

    async def fake_pdf(html, **kwargs):
        n = len(calls) + 1
        calls.append(html)
        await asyncio.sleep(0.01 * (3 - n))  # later calls finish first
        return f"%PDF-{n}".encode()

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.side_effect = fake_pdf
        payloads = [
            {"meta": {"title": "A"}, "data": []},
            {"meta": {"title": "B"}, "data": []},
            {"meta": {"title": "C"}, "data": []},
        ]
        results = await agenerate_many(payloads)
        assert results == [b"%PDF-1", b"%PDF-2", b"%PDF-3"]
        assert len(calls) == 3


async def test_agenerate_many_respects_max_concurrency():
    from isis_report_lib import agenerate_many

    current, peak = 0, 0

    async def tracking_pdf(html, **kwargs):
        nonlocal current, peak
        current += 1
        peak = max(peak, current)
        await asyncio.sleep(0.01)
        current -= 1
        return b"%PDF"

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.side_effect = tracking_pdf
        payloads = [{"meta": {"title": "T"}, "data": []} for _ in range(6)]
        results = await agenerate_many(payloads, max_concurrency=2)
        assert len(results) == 6
        assert peak <= 2


async def test_agenerate_many_rejects_bad_concurrency():
    from isis_report_lib import agenerate_many

    with pytest.raises(ValueError, match="max_concurrency"):
        await agenerate_many([], max_concurrency=0)


async def test_agenerate_many_empty_list():
    from isis_report_lib import agenerate_many

    assert await agenerate_many([]) == []


def test_generate_many_sync():
    from isis_report_lib import generate_many

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        results = generate_many([{"meta": {"title": "A"}, "data": []}, {"meta": {"title": "B"}, "data": []}])
        assert results == [b"%PDF-1.4", b"%PDF-1.4"]


async def test_execute_explicit_pdf_options_win_over_meta_page():
    service = TabularReportService(pdf_options={"format": "Legal"})
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute({"meta": {"title": "T", "page": {"size": "A3"}}, "data": []})
        assert mock_pdf.call_args.kwargs["format"] == "Legal"


async def test_execute_rejects_invalid_orientation():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        with pytest.raises(ValueError, match="Invalid page orientation"):
            await service.execute({"meta": {"title": "T", "page": {"orientation": "diagonal"}}, "data": []})


AGG_PAYLOAD = {
    "meta": {"title": "Order", "mode": "exact"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
            "items": {
                "qty": {"label": "Qty", "format_mask": "int", "alignment": "right", "aggregate": "sum"},
                "unit_price": {"label": "Unit", "format_mask": "float", "alignment": "right"},
            },
        },
    },
    "data": [
        {
            "company": "ACME",
            "orders": [
                {"order": 2, "total": 2000, "items": [{"qty": 4, "unit_price": 500}]},
                {
                    "order": 1,
                    "total": 4000,
                    "items": [
                        {"qty": 1, "unit_price": 1500},
                        {"qty": 2, "unit_price": 1250},
                    ],
                },
            ],
        }
    ],
}


SECTIONS_PAYLOAD = {
    "meta": {"title": "Board Pack", "mode": "exact"},
    "sections": [
        {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."]},
        {
            "type": "table",
            "title": "Sales",
            "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
            "data": [{"product": "Pen"}],
        },
        {"type": "kpi", "items": [{"label": "Orders", "value": 42}]},
        {"type": "chart", "title": "Trend", "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]}},
    ],
}


def test_sections_build_and_render():
    html = render_html(SECTIONS_PAYLOAD)
    assert "Board Pack" in html
    assert "Hello." in html and "World." in html
    assert "Pen" in html
    assert "42" in html
    assert "<svg" in html and "Trend" in html


def test_sections_toc_links_titled_sections():
    payload = {
        "meta": {"title": "T"},
        "sections": [
            {"type": "toc", "title": "Contents"},
            {"type": "text", "title": "Intro", "paragraphs": ["Hi"]},
            {
                "type": "table",
                "title": "Sales",
                "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
                "data": [{"product": "Pen"}],
            },
        ],
    }
    html = render_html(payload)
    assert 'id="section-1"' in html
    assert 'id="section-2"' in html
    assert 'href="#section-1"' in html
    assert 'href="#section-2"' in html
    assert ">Intro</a>" in html and ">Sales</a>" in html
    # The TOC section itself is not an entry.
    assert html.count('href="#section-') == 2


async def test_sections_generate_pdf_uses_sections_template():
    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        await service.execute(SECTIONS_PAYLOAD)
        assert mock_render.call_args.kwargs["template_name"] == "sections.jinja"
        assert len(mock_render.call_args.kwargs["dataset"]["sections"]) == 4


def test_sections_rejects_garbage():
    with pytest.raises(ValueError, match=r"Invalid payload \(1 problem\): sections\.0"):
        render_html({"meta": {"title": "T"}, "sections": ["nope"]})
    with pytest.raises(ValueError, match="Unknown section type"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "fancy"}]})
    with pytest.raises(ValueError, match="Invalid text section"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "text", "paragraphs": "nope"}]})
    with pytest.raises(ValueError, match="Invalid kpi section"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "kpi", "items": "nope"}]})
    with pytest.raises(ValueError, match="Invalid kpi item"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "kpi", "items": [{"value": 1}]}]})
    with pytest.raises(ValueError, match="Unknown chart kind"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "chart", "chart": {"kind": "sankey"}}]})


def test_running_balance_in_detail_table():
    payload = {
        "meta": {"title": "Statement", "mode": "exact"},
        "layout": {
            "date": {"label": "Date", "format_mask": "date", "alignment": "left"},
            "moves": {
                "desc": {"label": "Description", "format_mask": "str", "alignment": "left"},
                "amount": {"label": "Amount", "format_mask": "float", "alignment": "right"},
                "balance": {"label": "Balance", "format_mask": "float", "alignment": "right", "running_balance": "amount"},
            },
        },
        "data": [
            {
                "date": "2024-01-01",
                "moves": [
                    {"desc": "In", "amount": 100},
                    {"desc": "Out", "amount": -30},
                ],
            }
        ],
    }
    html = render_html(payload)
    assert "70,00" in html
    dataset, _layout = build_report(payload["data"], payload["layout"])
    rows = dataset["groups"][0]["details"]["moves"]["rows"]
    assert [r["balance"] for r in rows] == [100, 70]


def test_render_html_with_aggregates_shows_totals():
    html = render_html(AGG_PAYLOAD)
    # Detail tfoot: 1+2 and 4.
    assert "<tfoot>" in html
    # Group footer: 6.000,00. Summary: 6.000,00 and 7.
    assert html.count("6.000,00") >= 2
    assert ">7<" in html


def test_render_html_applies_cell_rules():
    payload = {
        "meta": {"title": "T", "mode": "exact"},
        "layout": {
            "total": {
                "label": "Total",
                "format_mask": "float",
                "alignment": "right",
                "aggregate": "sum",
                "cell_rules": [{"lt": 0, "color": "#C00000", "bold": True}],
            },
        },
        "data": [{"total": -5}, {"total": 10}],
    }
    html = render_html(payload)
    assert "color:#C00000;font-weight:bold" in html


async def test_execute_propagates_render_error():
    service = TabularReportService()
    with patch("isis_report_lib.rendering.arender_report_html", side_effect=ValueError("fail")):
        with pytest.raises(ValueError, match="fail"):
            await service.execute(PAYLOAD)


def _limited(rows, **limits):
    return {"meta": {"title": "T", "limits": dict(limits)}, "data": rows}


def test_quotas_reject_over_max_rows():
    with pytest.raises(ValueError, match=r"exceeding the max_rows limit \(2\)"):
        render_html(_limited([{"a": 1}, {"a": 2}, {"a": 3}], max_rows=2))


def test_quotas_count_nested_records():
    payload = _limited([{"g": "x", "items": [{"a": 1}, {"a": 2}]}], max_rows=2)  # 1 parent + 2 children
    with pytest.raises(ValueError, match="3 data records"):
        render_html(payload)
    ok = _limited([{"g": "x", "items": [{"a": 1}, {"a": 2}]}], max_rows=3)
    assert "T" in render_html(ok)


def test_quotas_cover_sections():
    payload = {
        "meta": {"title": "T", "limits": {"max_rows": 2}},
        "sections": [
            {"type": "table", "title": "A", "data": [{"x": 1}, {"x": 2}]},
            {"type": "kpi", "title": "B", "items": [{"label": "N", "value": 1}]},
        ],
    }
    with pytest.raises(ValueError, match="3 data records"):
        render_html(payload)
    payload["meta"]["limits"] = {"max_rows": 3}
    assert "T" in render_html(payload)


def test_quotas_reject_over_max_bytes():
    with pytest.raises(ValueError, match=r"exceeding the max_bytes limit \(1\)"):
        render_html(_limited([], max_bytes=1))


def test_quotas_skip_non_section_entries():
    # Non-dict sections never reach counting: the envelope gate rejects first.
    payload = {
        "meta": {"title": "T", "limits": {"max_rows": 10}},
        "sections": [{"type": "table", "title": "A", "data": [{"x": 1}]}, "nope"],
    }
    with pytest.raises(ValueError, match=r"Invalid payload \(1 problem\): sections\.1"):
        render_html(payload)


def test_quotas_invalid_limits_fail_closed():
    for limits in (
        "10",
        [10],
        {"max_rows": 0},
        {"max_rows": -1},
        {"max_rows": 1.5},
        {"max_rows": True},
        {"max_bytes": "big"},
        {"max_row": 5},
    ):
        with pytest.raises(ValueError):
            render_html({"meta": {"title": "T", "limits": limits}, "data": []})


def test_quotas_empty_and_none_payload_limits_are_ignored():
    assert "T" in render_html({"meta": {"title": "T", "limits": {}}, "data": []})
    assert "T" in render_html({"meta": {"title": "T", "limits": {"max_rows": None}}, "data": []})
    assert "T" in render_html({"meta": {"title": "T"}, "data": [{"a": 1}] * 100})


def test_operator_limits_default_apply(monkeypatch):
    from isis_report_lib import service

    monkeypatch.setattr(service, "DEFAULT_LIMITS", {"max_rows": 1, "max_bytes": 10_000})
    with pytest.raises(ValueError, match=r"max_rows limit \(1\)"):
        render_html({"meta": {"title": "T"}, "data": [{"a": 1}, {"a": 2}]})


def test_payload_limits_cannot_raise_operator_cap():
    payload = {"meta": {"title": "T", "limits": {"max_rows": 100}}, "data": [{"a": 1}, {"a": 2}]}
    with pytest.raises(ValueError, match=r"max_rows limit \(1\)"):
        render_html(payload, limits={"max_rows": 1})


def test_payload_limits_can_tighten_operator_cap():
    payload = {"meta": {"title": "T", "limits": {"max_rows": 1}}, "data": [{"a": 1}, {"a": 2}]}
    with pytest.raises(ValueError, match=r"max_rows limit \(1\)"):
        render_html(payload, limits={"max_rows": 100})


def test_payload_limits_can_add_a_cap():
    payload = {"meta": {"title": "T", "limits": {"max_bytes": 1}}, "data": []}
    with pytest.raises(ValueError, match=r"max_bytes limit \(1\)"):
        render_html(payload, limits={"max_rows": 10})


def test_operator_limits_can_be_disabled(monkeypatch):
    from isis_report_lib import service

    monkeypatch.setattr(service, "DEFAULT_LIMITS", {"max_rows": 1})
    assert "T" in render_html({"meta": {"title": "T"}, "data": [{"a": 1}, {"a": 2}]}, limits={})


def test_quota_size_recursion_fails_closed(monkeypatch):
    from isis_report_lib import service, validation

    def boom(*args, **kwargs):
        raise RecursionError("boom")

    monkeypatch.setattr(validation.json.JSONEncoder, "iterencode", boom)
    with pytest.raises(ValueError, match="nested too deeply"):
        service._check_payload_quotas({}, {"max_bytes": 10})


def test_payload_size_matches_json_dumps():
    from isis_report_lib import validation

    payloads = [
        {},
        {"a": 1, "b": [1, 2.5, None, True, False], "c": "texto ção 😀", "d": {"x": "y"}},
        {"meta": {"title": "T"}, "data": [{"n": index, "s": f"item-{index}"} for index in range(50)]},
        {"numeric": {"1": "int key", "null": "none key", "2.5": "float key"}},
        {"nan": float("nan"), "inf": float("inf")},
    ]
    for payload in payloads:
        expected = len(json.dumps(payload, sort_keys=True, default=str).encode("utf-8"))
        assert validation._payload_size(payload, 10**9) == expected

    # Same failure mode as json.dumps(sort_keys=True) on mixed key types.
    mixed = {"weird": {1: "int key", None: "none key"}}
    with pytest.raises(TypeError):
        json.dumps(mixed, sort_keys=True, default=str)
    with pytest.raises(TypeError):
        validation._payload_size(mixed, 10**9)


def test_payload_size_stops_at_the_limit():
    from isis_report_lib import validation

    payload = {"data": [{"a": index} for index in range(1000)]}
    full = len(json.dumps(payload, sort_keys=True, default=str).encode("utf-8"))
    with pytest.raises(validation._SizeLimitReached) as exc:
        validation._payload_size(payload, 100)
    assert 100 < exc.value.size <= full


def test_quotas_enforced_across_outputs():
    from isis_report_lib import generate_csv

    payload = _limited([{"a": 1}, {"a": 2}], max_rows=1)
    with pytest.raises(ValueError, match="max_rows"):
        generate_csv(payload)


def test_report_payload_model_preserves_limits():
    from isis_report_lib import ReportPayload, generate_csv

    payload = ReportPayload(meta={"title": "T", "limits": {"max_rows": 1}}, data=[{"a": 1}, {"a": 2}])
    with pytest.raises(ValueError, match="max_rows"):
        generate_csv(payload)


def test_envelope_rejects_unknown_keys():
    with pytest.raises(ValueError, match="Invalid payload"):
        render_html({"meta": {"title": "T"}, "data": [], "bogus": 1})
    with pytest.raises(ValueError, match="Invalid payload"):
        render_html({"meta": {"title": "T", "bogus": 1}, "data": []})
    # several problems are summarized, not truncated silently
    with pytest.raises(ValueError, match=r"Invalid payload \(5 problems\): .* \(\+2 more\)"):
        render_html({"meta": {"title": 123}, "data": [], "a": 1, "b": 2, "c": 3, "d": 4})


def test_envelope_rejects_mistyped_values():
    with pytest.raises(ValueError, match="Invalid payload"):
        render_html({"meta": {"title": 123}, "data": []})
    with pytest.raises(ValueError, match="Invalid payload"):
        render_html({"meta": {"title": "T"}, "layout": [1, 2], "data": []})
    with pytest.raises(ValueError, match="Invalid payload"):
        render_html({"meta": {"title": "T"}, "data": {"a": 1}})
    with pytest.raises(ValueError, match="Invalid payload"):
        render_html({"meta": {"title": "T"}, "sections": {}})


def test_envelope_rejects_non_dict_payload():
    from isis_report_lib.service import prepare_report

    with pytest.raises(ValueError, match="Invalid payload"):
        prepare_report([{"a": 1}])


def test_envelope_accepts_report_payload_model():
    from isis_report_lib import ReportPayload

    schema = ReportPayload.model_json_schema()
    assert "sections" in schema["properties"]
    assert "limits" in schema["$defs"]["MetaInfo"]["properties"]


def test_prepare_sections_rejects_non_dict_directly():
    from isis_report_lib.service import _prepare_sections

    with pytest.raises(ValueError, match="Invalid section"):
        _prepare_sections(["nope"], {"title": "T"})


def test_sections_reject_bad_data_and_layout_shapes():
    """Regression (found by fuzzing): malformed section data/layout must fail
    closed with ValueError, not AttributeError/TypeError during shaping."""
    with pytest.raises(ValueError, match="Invalid table section data"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "table", "data": 2}]})
    with pytest.raises(ValueError, match="Invalid crosstab section data"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "crosstab", "data": "x"}]})
    with pytest.raises(ValueError, match="Invalid table section layout"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "table", "data": [], "layout": 2}]})


def test_sections_tolerate_null_data_and_layout():
    html = render_html({"meta": {"title": "T"}, "sections": [{"type": "table", "data": None, "layout": None}]})
    assert "T" in html


def test_service_rejects_bad_allowed_hosts():
    with pytest.raises(ValueError, match="allowed_hosts"):
        TabularReportService(allowed_hosts=["https://example.com"])


def test_generate_pdf_passes_allowed_hosts():
    from isis_report_lib import generate_pdf

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        generate_pdf(PAYLOAD, allowed_hosts=["example.com"])
        assert mock_pdf.await_args.kwargs["allowed_hosts"] == ["example.com"]


def test_generate_pdf_default_denies_network():
    from isis_report_lib import generate_pdf

    with patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf:
        mock_pdf.return_value = b"%PDF-1.4"
        generate_pdf(PAYLOAD)
        assert mock_pdf.await_args.kwargs["allowed_hosts"] is None


def test_render_html_data_bar_gradient():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {"title": "T"},
            "layout": {"v": {"label": "V", "format_mask": "int", "data_bar": True}},
            "data": [{"v": 1}, {"v": 5}],
        }
    )
    assert "background-image:linear-gradient(to right, #0A2F46 0%, transparent 0%)" in html
    assert "background-image:linear-gradient(to right, #0A2F46 100%, transparent 100%)" in html


def test_render_html_part_styles():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {
                "title": "T",
                "style": {
                    "header": {"background": "#123456", "color": "#ffffff", "bold": False},
                    "title": {"color": "#0A2F46", "italic": True},
                    "summary": {"background": "#f5f5f5"},
                },
            },
            "layout": {"v": {"label": "V", "format_mask": "int", "aggregate": "sum"}},
            "data": [{"v": 1}],
        }
    )
    assert ".report thead th { color:#ffffff;background:#123456 }" in html
    assert ".header-table h2 { color:#0a2f46;font-style:italic }" in html
    assert ".summary { background:#f5f5f5 }" in html


def test_invalid_meta_style_rejected():
    import pytest

    from isis_report_lib import render_html

    payload = {"meta": {"title": "T"}, "data": [{"a": 1}]}
    with pytest.raises(ValueError, match="meta.style"):
        render_html({**payload, "meta": {**payload["meta"], "style": {"body": {}}}})
    with pytest.raises(ValueError, match="meta.style.header"):
        render_html({**payload, "meta": {**payload["meta"], "style": {"header": {"shadow": True}}}})
    with pytest.raises(ValueError, match="meta.style.header.color"):
        render_html({**payload, "meta": {**payload["meta"], "style": {"header": {"color": "red"}}}})
    with pytest.raises(ValueError, match="meta.style.title.bold"):
        render_html({**payload, "meta": {**payload["meta"], "style": {"title": {"bold": "yes"}}}})


def test_render_html_markdown_cell():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {"title": "T"},
            "layout": {"v": {"label": "V", "markdown": True}},
            "data": [{"v": "**bold** <script>alert</script>"}],
        }
    )
    assert "<strong>bold</strong> &lt;script&gt;alert&lt;/script&gt;" in html
    assert "<script>alert" not in html


def test_markdown_stays_plain_in_csv_and_xlsx():
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_csv, generate_xlsx

    payload = {"meta": {"title": "T"}, "layout": {"v": {"label": "V", "markdown": True}}, "data": [{"v": "**bold**"}]}
    assert "**bold**" in generate_csv(payload)
    sheet = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert sheet.cell(row=3, column=1).value == "**bold**"


def test_render_html_spanner_row():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {"title": "T"},
            "layout": {
                "items": {
                    "qty": {"label": "Qty", "spanner": "Amounts"},
                    "price": {"label": "Price", "spanner": "Amounts"},
                    "total": {"label": "Total"},
                }
            },
            "data": [{"items": [{"qty": 1, "price": 2, "total": 3}]}],
        }
    )
    assert '<tr class="spanners">' in html
    assert '<th colspan="2" scope="colgroup">Amounts</th>' in html
    assert '<th aria-hidden="true"></th>' in html


def test_render_html_interactive_adds_script():
    from isis_report_lib import render_html

    payload = {"meta": {"title": "T"}, "layout": {"v": {"label": "V"}}, "data": [{"v": 1}]}
    assert "<script>" not in render_html(payload)
    interactive = render_html(payload, interactive=True)
    assert "Filter table rows" in interactive
    assert "aria-sort" in interactive


def test_interactive_html_escapes_payload_scripts():
    from isis_report_lib import render_html

    payload = {
        "meta": {"title": "</script><script>alert(1)</script>"},
        "layout": {"v": {"label": "V"}},
        "data": [{"v": 1}],
    }
    html = render_html(payload, interactive=True)
    assert "<script>alert(1)</script>" not in html
    assert html.count("<script>") == 1


def test_component_library_macros(tmp_path):
    from isis_report_lib.rendering import render_report_html

    template = tmp_path / "components_test.jinja"
    template.write_text(
        "{% from 'components.jinja' import cover, signature_block, disclaimer, kpi_grid %}"
        "{{ cover('Annual', subtitle='2026', company='ACME', lines=[('Period', 'FY26')]) }}"
        "{{ kpi_grid([{'label': 'Total', 'value': 1234.5, 'format_mask': 'float'}], fmt) }}"
        "{{ signature_block('Gil', role='CFO', date='2026-12-17') }}"
        "{{ disclaimer('Not financial advice.') }}",
        encoding="utf-8",
    )
    html = render_report_html(
        dataset={"groups": []},
        layout={"groups": {"header": []}},
        meta={"title": "T", "locale": "en-US"},
        template_name="components_test.jinja",
        template_dir=str(tmp_path),
    )
    assert "Annual" in html and "FY26" in html
    assert "1,234.50" in html
    assert "Gil" in html and "CFO" in html
    assert "Not financial advice." in html


def test_render_html_column_widths():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {"title": "T"},
            "layout": {
                "items": {
                    "qty": {"label": "Qty", "width": "20%"},
                    "price": {"label": "Price", "width": "8ch"},
                }
            },
            "data": [{"items": [{"qty": 1, "price": 2.5}]}],
        }
    )
    assert "<colgroup>" in html
    assert '<col style="width: 20%"/>' in html
    assert '<col style="width: 8ch"/>' in html


def test_render_html_page_break():
    from isis_report_lib import render_html

    base = {
        "order": {"label": "Code", "format_mask": "int"},
        "items": {"qty": {"label": "Qty", "format_mask": "int"}},
    }
    payload = {
        "meta": {"title": "T"},
        "layout": {"orders": {"$page_break": "before", **base}},
        "data": [
            {"orders": [{"order": 1, "items": [{"qty": 1}]}, {"order": 2, "items": [{"qty": 2}]}, {"order": 3, "items": [{"qty": 3}]}]}
        ],
    }
    html = render_html(payload)
    assert html.count('<div style="break-before: page;"></div>') == 2
    after = render_html({**payload, "layout": {"orders": {"$page_break": "after", **base}}})
    assert after.count('<div style="break-after: page;"></div>') == 2


def test_group_header_renders_fields_by_name():
    from isis_report_lib import render_html

    payload = {
        "meta": {"title": "T"},
        "layout": {
            "orders": {
                "order": {"label": "Order"},
                "customer": {"label": "Customer"},
                "city": {"label": "City"},
                "items": {"qty": {"label": "Qty"}},
            }
        },
        "data": [{"orders": [{"order": 1, "city": "Recife", "items": [{"qty": 2}]}]}],
    }
    html = render_html(payload)
    assert "Recife" in html
    assert "Customer" in html
    assert "City" in html


def test_hide_if_missing_option():
    from isis_report_lib import render_html

    payload = {
        "meta": {"title": "T"},
        "layout": {
            "orders": {
                "order": {"label": "Order"},
                "customer": {"label": "Customer", "hide_if_missing": True},
                "city": {"label": "City"},
                "items": {"qty": {"label": "Qty"}},
            }
        },
        "data": [{"orders": [{"order": 1, "city": "Recife", "items": [{"qty": 2}]}]}],
    }
    html = render_html(payload)
    assert "Customer" not in html
    assert "City" in html and "Recife" in html


def test_detail_caption():
    from isis_report_lib import render_html
    from isis_report_lib.layout import build_report

    payload = {
        "meta": {"title": "T"},
        "layout": {
            "orders": {
                "order": {"label": "Order"},
                "items": {"$caption": "Line items", "qty": {"label": "Qty"}},
            }
        },
        "data": [{"orders": [{"order": 1, "items": [{"qty": 2}]}]}],
    }
    _dataset, layout = build_report(payload["data"], payload["layout"])
    assert "Line items" in str(layout)
    html = render_html(payload)
    assert '<caption class="table-caption">Line items</caption>' in html
    with pytest.raises(ValueError, match="caption"):
        build_report(
            payload["data"],
            {"orders": {"order": {"label": "Order"}, "items": {"$caption": "", "qty": {"label": "Qty"}}}},
        )


def test_html_section_is_sanitized():
    from isis_report_lib import render_html

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {"type": "html", "title": "Notice", "html": "<p>Hello</p><script>alert(1)</script><img src=x>"},
        ],
    }
    html = render_html(payload)
    assert "Notice" in html
    assert "<p>Hello</p>" in html
    assert "<script>alert(1)</script>" not in html
    assert "<img src=x>" not in html
    with pytest.raises(ValueError, match="html section"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "html"}]})
    with pytest.raises(ValueError, match="html section"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "html", "html": "  "}]})


def test_html_section_exports_as_text():
    from isis_report_lib import generate_csv

    payload = {
        "meta": {"title": "T"},
        "sections": [{"type": "html", "title": "Notice", "html": "<p>Hello <b>world</b></p>"}],
    }
    text = generate_csv(payload)
    assert "Hello world" in text


def test_normalize_limits_and_check_quotas():
    import pytest as pytest_module

    from isis_report_lib import QuotaExceededError, check_quotas, normalize_limits

    assert normalize_limits(None) == {}
    assert normalize_limits({}) == {}
    assert normalize_limits({"max_rows": 10}) == {"max_rows": 10}
    with pytest_module.raises(ValueError, match="Unknown"):
        normalize_limits({"max_pages": 1})
    with pytest_module.raises(ValueError, match="positive"):
        normalize_limits({"max_rows": 0})

    payload = {"meta": {"title": "T"}, "data": [{"v": 1}, {"v": 2}]}
    check_quotas(payload)
    check_quotas(payload, limits={})
    check_quotas(payload, limits={"max_rows": 5})
    with pytest_module.raises(QuotaExceededError):
        check_quotas(payload, limits={"max_rows": 1})
    tightened = {"meta": {"limits": {"max_rows": 1}}, "data": [{"v": 1}, {"v": 2}]}
    with pytest_module.raises(QuotaExceededError):
        check_quotas(tightened)
    loosened = {"meta": {"limits": {"max_rows": 1}}, "data": [{"v": 1}, {"v": 2}]}
    with pytest_module.raises(QuotaExceededError):
        check_quotas(loosened, limits={"max_rows": 100})
    with pytest_module.raises(ValueError, match="must be an object"):
        check_quotas("nope")


async def test_agenerate_many_with_options(monkeypatch):
    from isis_report_lib import agenerate_many_with
    from isis_report_lib import pdf as pdf_module

    seen = []

    async def fake_pdf(html, allowed_hosts=None, debug_dir=None, **options):
        seen.append(options.get("format"))
        return b"%PDF-fake"

    monkeypatch.setattr(pdf_module, "get_pdf_from_html", fake_pdf)
    payload = {"meta": {"title": "T"}, "data": [{"v": 1}]}
    results = await agenerate_many_with([(payload, {"format": "A3"}), (payload, {"format": "Letter"})], max_concurrency=1)
    assert results == [b"%PDF-fake", b"%PDF-fake"]
    assert seen == ["A3", "Letter"]
    with pytest.raises(ValueError, match="pairs"):
        await agenerate_many_with([payload])
    with pytest.raises(ValueError, match="max_concurrency"):
        await agenerate_many_with([], max_concurrency=0)


def test_render_html_tooltips():
    from isis_report_lib import render_html

    html = render_html(
        {
            "meta": {"title": "T"},
            "layout": {
                "items": {
                    "qty": {"label": "Qty", "tooltip": "Units sold"},
                    "note": {"label": "Note"},
                    "price": {"label": "Price", "tooltip_field": "note"},
                }
            },
            "data": [{"items": [{"qty": 1, "note": 'say "hi" <b>', "price": 2.0}]}],
        }
    )
    assert 'title="Units sold"' in html
    assert "title=" in html
    assert "&#34;hi&#34; &lt;b&gt;" in html


def test_tooltip_options_are_validated():
    from isis_report_lib.layout import build_report

    with pytest.raises(ValueError, match="tooltip"):
        build_report([{"v": 1}], {"v": {"label": "V", "tooltip": ""}})
    with pytest.raises(ValueError, match="tooltip_field"):
        build_report([{"v": 1}], {"v": {"label": "V", "tooltip_field": 1}})


def test_validate_payload_helper():
    from isis_report_lib import PayloadError, validate_payload

    normalized = validate_payload({"meta": {"title": "T"}, "data": [{"v": 1}]})
    assert normalized["meta"]["title"] == "T"
    assert validate_payload({"data": [1, 2]})["data"] == [1, 2]
    with pytest.raises(PayloadError, match="Invalid payload"):
        validate_payload({"meta": "bad"})
    with pytest.raises(PayloadError, match="Invalid payload"):
        validate_payload(42)


def test_validate_payload_summary_helper():
    from isis_report_lib import PayloadError, QuotaExceededError, ReportPayload, validate_payload_summary

    table_payload = {
        "meta": {"title": "Hi"},
        "layout": {"a": {"label": "A", "format_mask": "int", "aggregate": "sum"}},
        "data": [{"a": 1}, {"a": 2}],
    }
    assert validate_payload_summary(table_payload) == {
        "valid": True,
        "title": "Hi",
        "locale": "pt-BR",
        "tables": [{"key": "data", "rows": 2, "columns": ["a"]}],
        "summary": 1,
        "sections": 0,
    }
    assert validate_payload_summary(ReportPayload(meta={"title": "Model"}, data=[{"a": 1}])) == {
        "valid": True,
        "title": "Model",
        "locale": "pt-BR",
        "tables": [{"key": "data", "rows": 1, "columns": ["a"]}],
        "summary": 0,
        "sections": 0,
    }
    composed = {
        "meta": {"title": "Composed", "locale": "en-US"},
        "sections": [
            {
                "type": "table",
                "title": "Items",
                "data": [{"name": "Pen", "qty": 1}],
                "layout": {"name": {"label": "Name"}, "qty": {"label": "Qty", "format_mask": "int"}},
            },
            {"type": "text", "title": "Notes", "paragraphs": ["Hello"]},
            {"type": "kpi", "title": "KPI", "items": [{"label": "Total", "value": 1}]},
        ],
    }
    assert validate_payload_summary(composed) == {
        "valid": True,
        "title": "Composed",
        "locale": "en-US",
        "tables": [
            {"key": "Items", "rows": 1, "columns": ["name", "qty"]},
            {"key": "Notes", "rows": 1, "columns": ["text"]},
            {"key": "KPI", "rows": 1, "columns": ["label", "value"]},
        ],
        "summary": 0,
        "sections": 3,
    }
    with pytest.raises(PayloadError, match="summary_side") as exc:
        validate_payload_summary({"meta": {"title": "T", "summary_side": "middle"}, "data": []})
    assert exc.value.field == "meta.summary_side"
    with pytest.raises(QuotaExceededError) as quota:
        validate_payload_summary(table_payload, limits={"max_rows": 1})
    assert quota.value.field == "meta.limits.max_rows"


def test_validate_project_summary_helper(tmp_path):
    from isis_report_lib import DEFAULT_LIMITS, PayloadError, ReportPayload, validate_project_summary

    table_payload = {
        "meta": {"title": "Hi"},
        "layout": {"a": {"label": "A", "format_mask": "int", "aggregate": "sum"}},
        "data": [{"a": 1}, {"a": 2}],
    }
    report = validate_project_summary(table_payload)
    assert report["valid"] is True
    assert report["title"] == "Hi" and report["locale"] == "pt-BR"
    assert report["tables"] == [{"key": "data", "rows": 2, "columns": ["a"]}]
    assert report["summary"] == 1 and report["sections"] == 0
    assert report["limits"] == dict(DEFAULT_LIMITS)
    assert report["template"] == {
        "name": "tabular.jinja",
        "valid": True,
        "variables": report["template"]["variables"],
        "unknown_variables": [],
    }
    assert "meta" in report["template"]["variables"]
    assert report["errors"] == []

    limited = validate_project_summary(table_payload, limits={"max_rows": 10})
    assert limited["valid"] is True and limited["limits"] == {"max_rows": 10, "max_bytes": DEFAULT_LIMITS["max_bytes"]}
    tightened = validate_project_summary(
        {"meta": {"title": "T", "limits": {"max_rows": 1}}, "layout": {"a": {"label": "A"}}, "data": [{"a": 1}]},
        limits={"max_rows": 10},
    )
    assert tightened["valid"] is True and tightened["limits"]["max_rows"] == 1
    assert validate_project_summary(table_payload, limits={})["limits"] == {}
    model = validate_project_summary(ReportPayload(meta={"title": "Model"}, data=[{"a": 1}]))
    assert model["valid"] is True and model["title"] == "Model"

    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "good.jinja").write_text("{{ dataset.groups | length }} {{ meta.title }}", encoding="utf-8")
    (templates / "bad.jinja").write_text("{{ mystery }}{{ dataset.groups }}", encoding="utf-8")
    (templates / "broken.jinja").write_text("{% if %}", encoding="utf-8")
    good = validate_project_summary(table_payload, template_name="good.jinja", template_dir=templates)
    assert good["valid"] is True and good["template"]["name"] == "good.jinja"
    assert good["errors"] == [] and "meta" in good["template"]["variables"]
    bad = validate_project_summary(table_payload, template_name="bad.jinja", template_dir=templates)
    assert bad["valid"] is False and bad["title"] == "Hi"
    assert bad["tables"] == [{"key": "data", "rows": 2, "columns": ["a"]}]
    assert bad["template"]["valid"] is False and bad["template"]["unknown_variables"] == ["mystery"]
    assert bad["errors"] == [
        {
            "kind": "template",
            "field": "template.unknown_variables",
            "message": "Template 'bad.jinja' uses unknown variables: mystery",
        }
    ]
    broken = validate_project_summary(table_payload, template_name="broken.jinja", template_dir=templates)
    assert broken["valid"] is False and broken["template"]["valid"] is False
    assert broken["errors"][0]["kind"] == "template" and broken["errors"][0]["field"] == "broken.jinja"
    missing = validate_project_summary(table_payload, template_name="missing.jinja", template_dir=templates)
    assert missing["valid"] is False and missing["errors"][0]["field"] == "missing.jinja"
    bad_dir = validate_project_summary(table_payload, template_dir=tmp_path / "nope")
    assert bad_dir["valid"] is False and bad_dir["errors"][0]["kind"] == "template"

    composed = {"meta": {"title": "S"}, "sections": [{"type": "text", "paragraphs": ["Hi"]}]}
    sections = validate_project_summary(composed)
    assert sections["valid"] is True and sections["template"]["name"] == "sections.jinja"
    assert sections["sections"] == 1

    invalid = validate_project_summary(
        {"meta": {"title": "Raw", "locale": "en-US"}, "data": "nope"},
        template_name="bad.jinja",
        template_dir=templates,
    )
    assert invalid["valid"] is False
    assert invalid["title"] == "Raw" and invalid["locale"] == "en-US"
    assert invalid["tables"] == [] and invalid["summary"] == 0 and invalid["sections"] == 0
    assert invalid["limits"] == dict(DEFAULT_LIMITS)
    assert [entry["kind"] for entry in invalid["errors"]] == ["payload", "template"]
    assert invalid["errors"][0]["field"] == "data"
    assert invalid["template"]["unknown_variables"] == ["mystery"]

    quota = validate_project_summary(table_payload, limits={"max_rows": 1})
    assert quota["valid"] is False and quota["errors"][0]["kind"] == "quota"
    assert quota["errors"][0]["field"] == "meta.limits.max_rows"
    assert quota["limits"] == {"max_rows": 1, "max_bytes": DEFAULT_LIMITS["max_bytes"]}
    assert quota["template"]["valid"] is True
    with pytest.raises(PayloadError):
        validate_project_summary(table_payload, limits={"max_rows": 0})


def test_image_cells():
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_csv, generate_xlsx, render_html

    pixel = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    payload = {
        "meta": {"title": "T"},
        "layout": {"items": {"photo": {"label": "Photo", "image": True}, "name": {"label": "Name"}}},
        "data": [{"items": [{"photo": pixel, "name": "Pen"}, {"photo": None, "name": "Book"}]}],
    }
    html = render_html(payload)
    assert f'<img src="{pixel}" alt="Photo"' in html
    assert html.count("<img") == 1
    csv_text = generate_csv(payload)
    assert "Photo" in csv_text and "base64" not in csv_text
    sheet = load_workbook(io.BytesIO(generate_xlsx(payload))).worksheets[0]
    assert sheet.cell(row=3, column=1).value == "Photo"
    with pytest.raises(ValueError, match="image"):
        render_html({**payload, "data": [{"items": [{"photo": "https://example.com/x.png", "name": "X"}]}]})
