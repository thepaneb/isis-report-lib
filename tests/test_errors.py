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
