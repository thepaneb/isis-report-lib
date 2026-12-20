"""Typed errors and the PdfOptions TypedDict."""

import pytest

PAYLOAD = {
    "meta": {"title": "Order"},
    "layout": {"product": {"label": "Product", "format_mask": "str"}},
    "data": [{"product": "Pen"}, {"product": "Notebook"}],
}


def test_error_hierarchy_is_valueerror_compatible():
    from isis_report_lib import FormattingError, PayloadError, QuotaExceededError, ReportError, TemplateError

    for cls in (PayloadError, QuotaExceededError, FormattingError, TemplateError):
        assert issubclass(cls, ReportError)
        assert issubclass(cls, ValueError)


def test_quota_errors_are_typed():
    from isis_report_lib import QuotaExceededError, generate_xlsx

    with pytest.raises(QuotaExceededError):
        generate_xlsx(PAYLOAD, limits={"max_rows": 1})


def test_formatting_errors_are_typed():
    from isis_report_lib import FormattingError, format_value

    with pytest.raises(FormattingError):
        format_value(1, "int", locale="xx-YY")


def test_template_errors_are_typed(tmp_path):
    from isis_report_lib import TemplateError, render_html

    with pytest.raises(TemplateError):
        render_html(PAYLOAD, template_dir=str(tmp_path / "missing"))


def test_pdf_options_typeddict_is_exported():
    from isis_report_lib import PdfOptions

    assert "pdf_a" in PdfOptions.__annotations__
    assert "encryption" in PdfOptions.__annotations__
    assert "backend" in PdfOptions.__annotations__


def test_remaining_boundaries_raise_typed_errors():
    from isis_report_lib import InputError, PdfOptionError, SignatureError
    from isis_report_lib.inputs import from_json
    from isis_report_lib.pdf import _normalize_pdf_options
    from isis_report_lib.signing import sign_pdf

    with pytest.raises(PdfOptionError):
        _normalize_pdf_options({"pdf_ua": "yes"})
    with pytest.raises(InputError):
        from_json(12345)
    with pytest.raises(SignatureError):
        sign_pdf(b"%PDF-1.4", b"short")


def test_option_typeddicts_are_exported():
    from isis_report_lib import CsvOptions, RenderOptions, TextOptions

    assert "delimiter" in CsvOptions.__annotations__
    assert "sanitize" in TextOptions.__annotations__
    assert "template_name" in RenderOptions.__annotations__


def test_report_errors_expose_optional_field():
    from isis_report_lib import PayloadError

    assert PayloadError("bad").field is None
    error = PayloadError("bad", field="meta.title")
    assert error.field == "meta.title"
    assert str(error) == "bad"
    assert isinstance(error, ValueError)


def test_validation_errors_carry_field_paths():
    from isis_report_lib import (
        ExportError,
        FormattingError,
        LayoutError,
        PayloadError,
        QuotaExceededError,
        format_value,
        generate_csv,
        render_html,
        validate_payload,
    )
    from isis_report_lib.exporting.xlsx import _normalize_xlsx_options

    with pytest.raises(PayloadError) as exc:
        validate_payload({"meta": "bad"})
    assert exc.value.field == "meta"
    with pytest.raises(PayloadError) as exc:
        validate_payload({"meta": {"title": 123}})
    assert exc.value.field == "meta.title"
    with pytest.raises(PayloadError) as exc:
        render_html({"meta": {"title": "T", "summary_side": "middle"}, "data": []})
    assert exc.value.field == "meta.summary_side"
    with pytest.raises(PayloadError) as exc:
        render_html({"meta": {"title": "T", "limits": {"max_rows": 0}}, "data": []})
    assert exc.value.field == "meta.limits.max_rows"
    with pytest.raises(PayloadError) as exc:
        render_html({"meta": {"title": "T", "theme": "nope"}, "data": []})
    assert exc.value.field == "meta.theme"
    with pytest.raises(QuotaExceededError) as exc:
        generate_csv(PAYLOAD, limits={"max_rows": 1})
    assert exc.value.field == "meta.limits.max_rows"
    with pytest.raises(QuotaExceededError) as exc:
        generate_csv(PAYLOAD, limits={"max_bytes": 10})
    assert exc.value.field == "meta.limits.max_bytes"

    aggregate = {"meta": {"title": "T"}, "layout": {"v": {"label": "V", "aggregate": "mode"}}, "data": [{"v": 1}]}
    with pytest.raises(LayoutError, match="aggregate") as exc:
        render_html(aggregate)
    assert exc.value.field == "layout.v.aggregate"
    visible = {"meta": {"title": "T"}, "layout": {"v": {"label": "V", "visible_when": {"equals": 1}}}, "data": [{"v": 1}]}
    with pytest.raises(LayoutError, match="visible_when") as exc:
        render_html(visible)
    assert exc.value.field == "layout.v.visible_when"
    balance = {
        "meta": {"title": "T"},
        "layout": {"orders": {"amount": {"label": "A"}, "balance": {"label": "B", "running_balance": 42}}},
        "data": [{"orders": [{"amount": 1}]}],
    }
    with pytest.raises(LayoutError, match="running_balance") as exc:
        render_html(balance)
    assert exc.value.field == "layout.balance.running_balance"
    page_break = {
        "meta": {"title": "T"},
        "layout": {
            "orders": {
                "$page_break": "middle",
                "order": {"label": "Order"},
                "items": {"qty": {"label": "Qty"}},
            }
        },
        "data": [{"orders": [{"order": 1, "items": [{"qty": 1}]}]}],
    }
    with pytest.raises(LayoutError, match="page_break") as exc:
        render_html(page_break)
    assert exc.value.field == "layout.$page_break"
    image = {"meta": {"title": "T"}, "layout": {"v": {"label": "V", "image": True}}, "data": [{"v": "https://example.com/x.png"}]}
    with pytest.raises(LayoutError, match="image") as exc:
        render_html(image)
    assert exc.value.field == "layout.v.image"
    record = {"meta": {"title": "T"}, "layout": {"v": {"label": "V"}}, "data": [1]}
    with pytest.raises(LayoutError, match="Invalid data record") as exc:
        render_html(record)
    assert exc.value.field == "data.0"
    group = {"meta": {"title": "T"}, "layout": {"orders": {"order": {"label": "Order"}}}, "data": [{"orders": 1}]}
    with pytest.raises(LayoutError, match="Group field") as exc:
        render_html(group)
    assert exc.value.field == "data.orders"

    with pytest.raises(FormattingError, match="Unknown locale") as exc:
        format_value(1, "int", locale="xx-YY")
    assert exc.value.field == "meta.locale"
    with pytest.raises(FormattingError, match="Unknown rounding") as exc:
        format_value(1, "int", field={"name": "v", "rounding": "nope"})
    assert exc.value.field == "layout.v.rounding"
    with pytest.raises(FormattingError, match="substitutions") as exc:
        format_value(1, "int", field={"name": "v", "substitutions": "nope"})
    assert exc.value.field == "layout.v.substitutions"
    with pytest.raises(ExportError, match="must be an object") as exc:
        _normalize_xlsx_options("nope")
    assert exc.value.field == "xlsx_options"
    with pytest.raises(ExportError, match="Unsupported") as exc:
        _normalize_xlsx_options({"bad": True})
    assert exc.value.field == "xlsx_options.bad"
    with pytest.raises(ExportError, match="boolean") as exc:
        _normalize_xlsx_options({"excel_table": "yes"})
    assert exc.value.field == "xlsx_options.excel_table"


def test_media_chart_section_and_crosstab_errors_carry_fields(monkeypatch):
    from isis_report_lib import Media, PayloadError, build_crosstab, render_chart, render_html
    from isis_report_lib.charts import bar_chart, box_plot_chart, build_chart, bullet_chart, scatter_chart
    from isis_report_lib.media import normalize_image_src, normalize_watermark
    from isis_report_lib.sections import register_section, render_custom_section

    with pytest.raises(PayloadError) as exc:
        normalize_image_src("https://example.com/x.png")
    assert exc.value.field == "image"
    with pytest.raises(PayloadError) as exc:
        normalize_image_src("https://example.com/x.png", "meta.logo")
    assert exc.value.field == "meta.logo"
    with pytest.raises(PayloadError) as exc:
        normalize_watermark({"text": "x", "color": "red"})
    assert exc.value.field == "meta.watermark.color"
    with pytest.raises(PayloadError) as exc:
        normalize_watermark({"text": "x", "extra": 1})
    assert exc.value.field == "meta.watermark.extra"
    with pytest.raises(PayloadError) as exc:
        Media.image(b"")
    assert exc.value.field == "data"
    with pytest.raises(PayloadError) as exc:
        Media.image(b"x", mime_type="image/svg+xml")
    assert exc.value.field == "mime_type"

    with pytest.raises(PayloadError) as exc:
        render_chart(["not", "a", "spec"])
    assert exc.value.field == "spec"
    with pytest.raises(PayloadError) as exc:
        build_chart({"kind": "sankey", "labels": ["A"], "values": [1]})
    assert exc.value.field == "kind"
    for value in (True, "wide", 0):
        with pytest.raises(PayloadError) as exc:
            build_chart({"kind": "bar", "labels": ["A"], "values": [1], "width": value})
        assert exc.value.field == "width"
    with pytest.raises(PayloadError) as exc:
        build_chart({"kind": "bar", "labels": ["A"], "values": [1], "height": "tall"})
    assert exc.value.field == "height"
    with pytest.raises(PayloadError) as exc:
        build_chart({"kind": "gauge", "values": []})
    assert exc.value.field == "values"
    with pytest.raises(PayloadError) as exc:
        bar_chart(["A"], [])
    assert exc.value.field == "values"
    with pytest.raises(PayloadError) as exc:
        bar_chart([], [])
    assert exc.value.field == "labels"
    with pytest.raises(PayloadError) as exc:
        scatter_chart([], [1], x_values=["x"])
    assert exc.value.field == "x"
    with pytest.raises(PayloadError) as exc:
        scatter_chart([], [1, 2], x_values=[1])
    assert exc.value.field == "x"
    with pytest.raises(PayloadError) as exc:
        bullet_chart(["A"], [1], ["x"])
    assert exc.value.field == "targets"
    with pytest.raises(PayloadError) as exc:
        box_plot_chart(["A"], [[1], [2]])
    assert exc.value.field == "labels"

    with pytest.raises(PayloadError) as exc:
        register_section("", print)
    assert exc.value.field == "name"
    with pytest.raises(PayloadError) as exc:
        register_section("Bad Name", print)
    assert exc.value.field == "name"
    with pytest.raises(PayloadError) as exc:
        register_section("table", print)
    assert exc.value.field == "name"
    with pytest.raises(PayloadError) as exc:
        register_section("callout", "nope")
    assert exc.value.field == "renderer"
    import isis_report_lib.sections as sections

    monkeypatch.setattr(sections, "_CUSTOM_SECTIONS", {"broken": lambda section: 42})
    monkeypatch.setattr(sections, "_plugins_loaded", True)
    with pytest.raises(PayloadError) as exc:
        render_custom_section("broken", {})
    assert exc.value.field == "section"

    data = [{"r": "N", "c": "Q1", "v": 10}]
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, "nope")
    assert exc.value.field == "crosstab"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": "r", "columns": "c", "function": "mode", "measure": "v"})
    assert exc.value.field == "function"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": "r", "columns": "c"})
    assert exc.value.field == "measure"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": {"label": "x"}, "columns": "c", "measure": "v"})
    assert exc.value.field == "rows"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": "r", "columns": "c", "measure": "v", "totals": "yes"})
    assert exc.value.field == "totals"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": "r", "columns": "c", "measure": "v", "empty_text": 5})
    assert exc.value.field == "empty_text"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": {"field": "r", "footnote": ""}, "columns": "c", "measure": "v"})
    assert exc.value.field == "rows.footnote"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": "r", "columns": {"field": "c", "color_scale": "x"}, "measure": "v"})
    assert exc.value.field == "columns.color_scale"
    with pytest.raises(PayloadError) as exc:
        build_crosstab(data, {"rows": "r", "columns": "c", "measure": {"field": "v", "data_bar": "yes"}})
    assert exc.value.field == "measure.data_bar"

    payloads = [
        ({"meta": {"title": "T"}, "sections": [{"type": 1}]}, "sections.0.type"),
        ({"meta": {"title": "T"}, "sections": [{"type": "table", "data": 2}]}, "sections.0.data"),
        ({"meta": {"title": "T"}, "sections": [{"type": "table", "layout": 2}]}, "sections.0.layout"),
        ({"meta": {"title": "T"}, "sections": [{"type": "text", "paragraphs": "nope"}]}, "sections.0.paragraphs"),
        ({"meta": {"title": "T"}, "sections": [{"type": "kpi", "items": "nope"}]}, "sections.0.items"),
        ({"meta": {"title": "T"}, "sections": [{"type": "kpi", "items": [{"value": 1}]}]}, "sections.0.items.0"),
        (
            {"meta": {"title": "T"}, "sections": [{"type": "kpi", "items": [{"label": "N", "footnote": ""}]}]},
            "sections.0.items.0.footnote",
        ),
        ({"meta": {"title": "T"}, "sections": [{"type": "chart", "chart": {"kind": "sankey"}}]}, "sections.0.chart.kind"),
        (
            {
                "meta": {"title": "T"},
                "sections": [{"type": "crosstab", "data": data, "rows": "r", "columns": "c", "measure": "v", "function": "mode"}],
            },
            "sections.0.function",
        ),
        ({"meta": {"title": "T"}, "sections": [{"type": "image", "src": "file:///etc/passwd"}]}, "sections.0.src"),
        ({"meta": {"title": "T"}, "sections": [{"type": "image", "src": "file:///etc/passwd", "alt": 1}]}, "sections.0.src"),
        ({"meta": {"title": "T"}, "sections": [{"type": "html", "html": ""}]}, "sections.0.html"),
        ({"meta": {"title": "T"}, "sections": [{"type": "fancy"}]}, "sections.0.type"),
        ({"meta": {"title": "T"}, "sections": [{"type": "toc", "source": 5}]}, "sections.0.source"),
    ]
    for payload, field in payloads:
        with pytest.raises(PayloadError) as exc:
            render_html(payload)
        assert exc.value.field == field, (payload, field, str(exc.value))
    from isis_report_lib.service import _prepare_sections

    with pytest.raises(PayloadError) as exc:
        _prepare_sections(["nope"], {"title": "T"})
    assert exc.value.field == "sections.0"
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    for section, suffix in [
        ({"type": "image", "src": png, "align": "up"}, "align"),
        ({"type": "image", "src": png, "width": True}, "width"),
        ({"type": "image", "src": png, "alt": 1}, "alt"),
        ({"type": "image", "src": png, "caption": 1}, "caption"),
    ]:
        with pytest.raises(PayloadError) as exc:
            render_html({"meta": {"title": "T"}, "sections": [section]})
        assert exc.value.field == f"sections.0.{suffix}"


async def test_service_page_and_pdf_metadata_fields():
    from unittest.mock import AsyncMock, patch

    from isis_report_lib import PayloadError
    from isis_report_lib.service import TabularReportService

    service = TabularReportService()
    with (
        patch("isis_report_lib.rendering.arender_report_html", new_callable=AsyncMock) as mock_render,
        patch("isis_report_lib.pdf.get_pdf_from_html", new_callable=AsyncMock) as mock_pdf,
    ):
        mock_render.return_value = "<html>OK</html>"
        mock_pdf.return_value = b"%PDF-1.4"
        with pytest.raises(PayloadError) as exc:
            await service.execute(
                {
                    "meta": {"title": "T", "page": {"orientation": "diagonal"}},
                    "layout": {"v": {"label": "V"}},
                    "data": [{"v": 1}],
                }
            )
    assert exc.value.field == "meta.page.orientation"


async def test_service_invalid_pdf_metadata_field():
    from isis_report_lib import PayloadError
    from isis_report_lib.service import TabularReportService

    service = TabularReportService(pdf_options={"metadata": "bad"})
    with pytest.raises(PayloadError) as exc:
        await service.execute({"meta": {"title": "T"}, "layout": {"v": {"label": "V"}}, "data": [{"v": 1}]})
    assert exc.value.field == "pdf_options.metadata"


async def test_pdf_option_errors_carry_fields(monkeypatch):
    import isis_report_lib.pdf_processing.attachments as attachments_module
    from isis_report_lib import PdfOptionError, PdfProfile
    from isis_report_lib.pdf import _normalize_pdf_options, get_pdf_from_html, validate_allowed_hosts, validate_debug_dir
    from isis_report_lib.pdf_backends import _deny_external_urls, _page_css, render_weasyprint, resolve_backend
    from isis_report_lib.pdf_processing.attachments import _normalize_attachments
    from isis_report_lib.pdf_processing.encryption import _normalize_encryption
    from isis_report_lib.pdf_processing.metadata import _normalize_metadata
    from isis_report_lib.pdf_processing.postprocess import apply_pdf_metadata

    with pytest.raises(PdfOptionError) as exc:
        validate_allowed_hosts("example.com")
    assert exc.value.field == "allowed_hosts"
    with pytest.raises(PdfOptionError) as exc:
        validate_debug_dir("")
    assert exc.value.field == "debug_dir"
    option_cases = [
        ({"timeout": 0}, "timeout"),
        ({"scale": 9}, "scale"),
        ({"page_ranges": ""}, "page_ranges"),
        ({"print_background": "yes"}, "print_background"),
        ({"width": "8in"}, "width"),
        ({"width": "", "height": "11in"}, "width"),
        ({"pdf_ua": "yes"}, "pdf_ua"),
        ({"pdf_ua2": "yes"}, "pdf_ua2"),
        ({"pdf_ua": True, "pdf_ua2": True}, "pdf_ua2"),
        ({"pdf_ua": True, "footer_template": "<div/>"}, "footer_template"),
        ({"pdf_ua": True, "tagged": False}, "tagged"),
    ]
    for kwargs, field in option_cases:
        with pytest.raises(PdfOptionError) as exc:
            _normalize_pdf_options(kwargs)
        assert exc.value.field == field, (kwargs, field)

    with pytest.raises(PdfOptionError) as exc:
        await get_pdf_from_html("<html/>", pdf_a="4a")
    assert exc.value.field == "pdf_a"
    with pytest.raises(PdfOptionError) as exc:
        await get_pdf_from_html("<html/>", reproducible="yes")
    assert exc.value.field == "reproducible"
    with pytest.raises(PdfOptionError) as exc:
        await get_pdf_from_html("<html/>", pdf_a="2b", encryption={"user_password": "u"})
    assert exc.value.field == "encryption"

    with pytest.raises(PdfOptionError) as exc:
        PdfProfile().with_pdf_ua(3)
    assert exc.value.field == "pdf_ua"
    with pytest.raises(PdfOptionError) as exc:
        resolve_backend({"backend": "pagedjs"})
    assert exc.value.field == "backend"
    for options, field in [
        ({"pdf_ua": True}, "pdf_ua"),
        ({"pdf_ua2": True}, "pdf_ua2"),
        ({"pdf_a": "2b"}, "pdf_a"),
        ({"attachments": []}, "attachments"),
        ({"encryption": {}}, "encryption"),
        ({"reproducible": True}, "reproducible"),
        ({"metadata": {}}, "metadata"),
        ({"page_ranges": "1-2"}, "page_ranges"),
        ({"display_header_footer": True}, "display_header_footer"),
        ({"header_template": "<div/>"}, "header_template"),
        ({"footer_template": "<div/>"}, "footer_template"),
        ({"prefer_css_page_size": True}, "prefer_css_page_size"),
        ({"print_background": False}, "print_background"),
        ({"width": "8in"}, "width"),
    ]:
        if field == "attachments":
            options = {"attachments": [{"name": "a", "data": b"x"}]}
        elif field == "encryption":
            options = {"encryption": {"user_password": "u"}}
        elif field == "metadata":
            options = {"metadata": {"title": "T"}}
        with pytest.raises(PdfOptionError) as exc:
            render_weasyprint("<html/>", options)
        assert exc.value.field == field, (options, field)
    with pytest.raises(PdfOptionError) as exc:
        render_weasyprint('<html dir="rtl"><body>x</body></html>', {})
    assert exc.value.field == "meta.direction"
    with pytest.raises(PdfOptionError) as exc:
        render_weasyprint("<html/>", {}, allowed_hosts=["example.com"])
    assert exc.value.field == "allowed_hosts"
    with pytest.raises(PdfOptionError) as exc:
        render_weasyprint("<html/>", {}, debug_dir="debug")
    assert exc.value.field == "debug_dir"
    with pytest.raises(PdfOptionError) as exc:
        _page_css({"margin": 1})
    assert exc.value.field == "margin"
    with pytest.raises(PdfOptionError) as exc:
        _deny_external_urls("https://example.com/x")
    assert exc.value.field == "url"

    with pytest.raises(PdfOptionError) as exc:
        _normalize_metadata("x")
    assert exc.value.field == "metadata"
    with pytest.raises(PdfOptionError) as exc:
        _normalize_metadata({"bad": "x"})
    assert exc.value.field == "metadata.bad"
    with pytest.raises(PdfOptionError) as exc:
        _normalize_metadata({"title": 1})
    assert exc.value.field == "metadata.title"

    encryption_cases = [
        ("x", "encryption"),
        ({"bad": 1}, "encryption.bad"),
        ({"user_password": 1}, "encryption.user_password"),
        ({"owner_password": 1}, "encryption.owner_password"),
        ({"user_password": "a\x00b"}, "encryption.user_password"),
        ({"owner_password": "a\x00b"}, "encryption.owner_password"),
        ({"user_password": "x" * 129}, "encryption.user_password"),
        ({"owner_password": "x" * 129}, "encryption.owner_password"),
        ({}, "encryption.user_password"),
        ({"user_password": "u", "owner_password": ""}, "encryption.owner_password"),
        ({"user_password": "u", "permissions": "print"}, "encryption.permissions"),
        ({"user_password": "u", "permissions": {"bad": True}}, "encryption.permissions.bad"),
        ({"user_password": "u", "permissions": {"copy": 1}}, "encryption.permissions.copy"),
    ]
    for spec, field in encryption_cases:
        with pytest.raises(PdfOptionError) as exc:
            _normalize_encryption(spec)
        assert exc.value.field == field, (spec, field)

    attachment_cases = [
        ("x", "attachments"),
        (["x"], "attachments.0"),
        ([{"name": "a", "data": b"x", "bad": 1}], "attachments.0.bad"),
        ([{"name": "", "data": b"x"}], "attachments.0.name"),
        ([{"name": "a", "data": "x"}], "attachments.0.data"),
        ([{"name": "a", "data": b"x", "mime_type": ""}], "attachments.0.mime_type"),
        ([{"name": "a", "data": b"x", "description": 1}], "attachments.0.description"),
        ([{"name": "a", "data": b"x", "relationship": "banana"}], "attachments.0.relationship"),
        ([{"name": "a", "data": b"x"}, {"name": "a", "data": b"y"}], "attachments.1.name"),
    ]
    for specs, field in attachment_cases:
        with pytest.raises(PdfOptionError) as exc:
            _normalize_attachments(specs)
        assert exc.value.field == field, (specs, field)
    monkeypatch.setattr(attachments_module, "_MAX_ATTACHMENT_BYTES", 1)
    with pytest.raises(PdfOptionError) as exc:
        _normalize_attachments([{"name": "a", "data": b"too large"}])
    assert exc.value.field == "attachments"
    monkeypatch.undo()

    postprocess_cases = [
        ({"pdf_ua": "yes"}, "pdf_ua"),
        ({"pdf_ua2": "yes"}, "pdf_ua2"),
        ({"reproducible": "yes"}, "reproducible"),
        ({"pdf_ua": True, "pdf_ua2": True}, "pdf_ua2"),
        ({"pdf_a": "4a"}, "pdf_a"),
        ({"pdf_a": "4", "pdf_ua": True}, "pdf_a"),
        ({"pdf_a": "1a", "pdf_ua": True}, "pdf_a"),
        ({"pdf_a": "2b", "pdf_ua2": True}, "pdf_ua2"),
        ({"pdf_a": "2b", "attachments": [{"name": "a", "data": b"x"}]}, "attachments"),
        ({"pdf_a": "4", "attachments": [{"name": "a", "data": b"x"}]}, "attachments"),
        ({"pdf_a": "4f"}, "attachments"),
        ({"pdf_a": "2b", "encryption": {"user_password": "u"}}, "encryption"),
        ({"reproducible": True, "encryption": {"user_password": "u"}}, "reproducible"),
    ]
    for kwargs, field in postprocess_cases:
        with pytest.raises(PdfOptionError) as exc:
            apply_pdf_metadata(b"", **kwargs)
        assert exc.value.field == field, (kwargs, field)


def test_signing_errors_carry_fields():
    from isis_report_lib import SignatureError, signing
    from isis_report_lib.signing import generate_hmac_key, sign_pdf

    pdf = b"%PDF-1.4\n%%EOF\n"
    key = generate_hmac_key()
    with pytest.raises(SignatureError) as exc:
        generate_hmac_key(1)
    assert exc.value.field == "key"
    with pytest.raises(SignatureError) as exc:
        sign_pdf(pdf, b"short")
    assert exc.value.field == "key"
    with pytest.raises(SignatureError) as exc:
        sign_pdf(pdf, "not-bytes")  # type: ignore[arg-type]
    assert exc.value.field == "key"
    with pytest.raises(SignatureError) as exc:
        sign_pdf(pdf, key, alg="rot13")
    assert exc.value.field == "alg"
    with pytest.raises(SignatureError) as exc:
        sign_pdf(b"not a pdf", key)
    assert exc.value.field == "pdf"
    with pytest.raises(SignatureError) as exc:
        signing._split_blocks(pdf + b'\n%ISIS-SIGNATURE {"broken": }\n')
    assert exc.value.field == "signature"
    with pytest.raises(SignatureError) as exc:
        signing._key_candidates({}, None)
    assert exc.value.field == "key"
    with pytest.raises(SignatureError) as exc:
        signing._key_candidates("nope", None)
    assert exc.value.field == "key"
    with pytest.raises(SignatureError) as exc:
        signing._key_candidates(["nope"], None)
    assert exc.value.field == "key"


def test_input_errors_carry_fields(tmp_path, monkeypatch):
    import io
    import sys
    import types

    from isis_report_lib import InputError, inputs

    monkeypatch.setitem(sys.modules, "duckdb", types.ModuleType("duckdb"))
    with pytest.raises(InputError) as exc:
        inputs.from_arrow(object())
    assert exc.value.field == "table"
    with pytest.raises(InputError) as exc:
        inputs.from_duckdb(object(), "  ")
    assert exc.value.field == "query"
    with pytest.raises(InputError) as exc:
        inputs.from_dbapi(object())
    assert exc.value.field == "source"
    with pytest.raises(InputError) as exc:
        inputs.from_csv(io.StringIO("a\n1\n"), delimiter="--")
    assert exc.value.field == "delimiter"
    with pytest.raises(InputError) as exc:
        inputs.from_markdown(io.StringIO("no table"), table=-1)
    assert exc.value.field == "table"
    with pytest.raises(InputError) as exc:
        inputs.from_markdown(io.StringIO("no table"))
    assert exc.value.field == "markdown"
    with pytest.raises(InputError) as exc:
        inputs.from_rows([(1, 2)], columns=["a"])
    assert exc.value.field == "rows.1"
    with pytest.raises(InputError) as exc:
        inputs.from_rows([{"a": 1}], columns=["a", "a"])
    assert exc.value.field == "columns"
    with pytest.raises(InputError) as exc:
        inputs.from_xml(42)
    assert exc.value.field == "source"
    with pytest.raises(InputError) as exc:
        inputs.from_xml(io.StringIO('<!DOCTYPE x [<!ENTITY a "b">]><x/>'))
    assert exc.value.field == "xml"
    with pytest.raises(InputError) as exc:
        inputs.from_json(42)
    assert exc.value.field == "json"
    with pytest.raises(InputError) as exc:
        inputs.from_jsonl(io.StringIO("42\n"))
    assert exc.value.field == "jsonl"
    with pytest.raises(InputError) as exc:
        inputs.from_excel(tmp_path / "missing.xlsx", header_row=0)
    assert exc.value.field == "header_row"


def test_cli_and_mcp_errors_include_field(monkeypatch):
    import json

    from isis_report_lib import PayloadError
    from isis_report_lib.mcp import handle

    payload = json.dumps({"meta": {"title": "T", "summary_side": "middle"}, "data": []})
    response = handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "render_html", "arguments": {"payload": payload}},
        }
    )
    result = response["result"]
    assert result["isError"] is True
    assert result["structuredContent"]["field"] == "meta.summary_side"
    assert result["content"][0]["text"] == result["structuredContent"]["error"]
    chart = handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "render_chart", "arguments": {"spec": {"kind": "sankey"}}},
        }
    )["result"]
    assert chart["structuredContent"]["field"] == "kind"
    missing = handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "render_html", "arguments": {}},
        }
    )["result"]
    assert missing["structuredContent"]["field"] == "payload"
    from isis_report_lib.mcp import _tool_error

    assert "structuredContent" not in _tool_error("plain")
    assert _tool_error("bad", "x")["structuredContent"] == {"error": "bad", "field": "x"}
    assert PayloadError("bad", field="x").field == "x"


def test_more_chart_and_input_error_field_branches(tmp_path, monkeypatch):
    import io

    from isis_report_lib import InputError, PayloadError, inputs
    from isis_report_lib.charts import box_plot_chart, build_chart, bullet_chart, heatmap_chart, stacked_bar_chart

    with pytest.raises(PayloadError) as exc:
        build_chart({"kind": "scatter", "x": [1], "values": [1, 2]})
    assert exc.value.field == "x"
    with pytest.raises(PayloadError) as exc:
        build_chart({"kind": "scatter", "x": [1, 2], "values": [1, 2], "labels": ["a"]})
    assert exc.value.field == "labels"
    with pytest.raises(PayloadError) as exc:
        stacked_bar_chart(["A"], [["x"]])
    assert exc.value.field == "series"
    with pytest.raises(PayloadError) as exc:
        heatmap_chart([], [])
    assert exc.value.field == "labels"
    with pytest.raises(PayloadError) as exc:
        heatmap_chart(["A"], [])
    assert exc.value.field == "values"
    with pytest.raises(PayloadError) as exc:
        bullet_chart(["A"], [1], "x")  # type: ignore[arg-type]
    assert exc.value.field == "targets"
    with pytest.raises(PayloadError) as exc:
        bullet_chart(["A"], [1], [True])
    assert exc.value.field == "targets"
    with pytest.raises(PayloadError) as exc:
        box_plot_chart([], [True])
    assert exc.value.field == "values"

    with pytest.raises(InputError) as exc:
        inputs.from_rows([], columns=[])
    assert exc.value.field == "columns"

    class BadRead:
        def read(self):
            return 42

    with pytest.raises(InputError) as exc:
        inputs.from_xml(BadRead())
    assert exc.value.field == "source"
    from isis_report_lib import service

    monkeypatch.setattr(service, "DEFAULT_LIMITS", {"max_rows": 1000, "max_bytes": 1})
    with pytest.raises(InputError) as exc:
        inputs.from_xml(io.StringIO("<x/>"))
    assert exc.value.field == "xml"
    monkeypatch.undo()

    def deep(*args, **kwargs):
        raise RecursionError("deep")

    monkeypatch.setattr(inputs.json, "load", deep)
    path = tmp_path / "deep.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(InputError) as exc:
        inputs.from_json(path)
    assert exc.value.field == "json"


async def test_get_pdf_from_html_more_option_fields():
    from isis_report_lib import PdfOptionError
    from isis_report_lib.pdf import get_pdf_from_html

    with pytest.raises(PdfOptionError) as exc:
        await get_pdf_from_html("<html/>", pdf_a="1a", pdf_ua=True)
    assert exc.value.field == "pdf_a"
    with pytest.raises(PdfOptionError) as exc:
        await get_pdf_from_html("<html/>", pdf_a="2b", pdf_ua2=True)
    assert exc.value.field == "pdf_ua2"
    with pytest.raises(PdfOptionError) as exc:
        await get_pdf_from_html("<html/>", pdf_a="2b", attachments=[{"name": "a", "data": b"x"}])
    assert exc.value.field == "attachments"
