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
