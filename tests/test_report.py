"""Tests for the Report facade (preparation reuse and export parity)."""

import pytest

from isis_report_lib import (
    Report,
    generate_csv,
    generate_docx,
    generate_json,
    generate_jsonl,
    generate_markdown,
    render_html,
    render_text,
)

PAYLOAD = {
    "meta": {"title": "Order", "mode": "exact", "locale": "en-US"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int"},
            "total": {"label": "Total", "format_mask": "float", "aggregate": "sum"},
            "items": {"qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"}},
        },
    },
    "data": [{"company": "ACME", "orders": [{"order": 1, "total": 10.0, "items": [{"qty": 2}, {"qty": 3}]}]}],
}


def test_report_export_parity():
    report = Report(PAYLOAD)
    assert report.render_html() == render_html(PAYLOAD)
    assert report.export_csv() == generate_csv(PAYLOAD)
    assert report.export_markdown() == generate_markdown(PAYLOAD)
    assert report.export_json() == generate_json(PAYLOAD)
    assert report.export_jsonl() == generate_jsonl(PAYLOAD)
    assert report.export_text() == render_text(PAYLOAD)
    assert report.export_csv(bom=True).startswith("\ufeff")
    assert report.export_xlsx()


def test_report_prepares_once(monkeypatch):
    import isis_report_lib.service as service

    calls = []
    original = service.prepare_report

    def counting(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "prepare_report", counting)
    import importlib.util

    report = Report(PAYLOAD)
    report.render_html()
    report.export_csv()
    report.export_xlsx()
    report.export_jsonl()
    if importlib.util.find_spec("docx"):
        report.export_docx()
    if importlib.util.find_spec("pyarrow"):
        report.export_parquet()
    assert len(calls) == 1


def test_report_from_toon_and_meta():
    from isis_report_lib import generate_csv_from_toon
    from isis_report_lib.toon import parse_toon

    text = "meta:\n  title: Order\n  mode: exact\ndata[1]:\n  - product: Pen\n"
    report = Report.from_toon(text)
    assert report.meta["title"] == "Order"
    assert report.export_csv() == generate_csv_from_toon(text)
    assert Report(parse_toon(text)).export_csv() == report.export_csv()


def test_report_pdf_uses_the_pipeline(monkeypatch):
    import isis_report_lib.api as api

    seen = {}

    def fake_generate_pdf(
        payload, pdf_options=None, template_dir=None, template_name="tabular.jinja", allowed_hosts=None, limits=None, debug_dir=None
    ):
        seen.update({"payload": payload, "pdf_options": pdf_options, "limits": limits})
        return b"%PDF-fake"

    monkeypatch.setattr(api, "generate_pdf", fake_generate_pdf)
    report = Report(PAYLOAD, limits={"max_rows": 100})
    assert report.export_pdf({"format": "A4"}) == b"%PDF-fake"
    assert seen["pdf_options"] == {"format": "A4"}
    assert seen["limits"] == {"max_rows": 100}


def test_report_rejects_invalid_payload():

    with pytest.raises(ValueError):
        Report({"meta": "bad"})


def test_report_sections_payload_uses_sections_template():
    payload = {"meta": {"title": "S"}, "sections": [{"type": "text", "paragraphs": ["Hi"]}]}
    report = Report(payload)
    assert "Hi" in report.render_html()


def test_report_repr_and_notebook_display():
    from isis_report_lib import Report

    report = Report(PAYLOAD)
    assert report._repr_html_() == report.render_html()
    assert "Order" in report._repr_html_()
    assert "Report(title='Order'" in repr(report)


def test_report_context_manager():
    from isis_report_lib import Report, generate_csv

    with Report(PAYLOAD) as report:
        assert report.export_csv() == generate_csv(PAYLOAD)
    with pytest.raises(ValueError, match="closed"):
        report.export_csv()


def _docx_content(data: bytes, docx: object) -> tuple[list[str], list[list[list[str]]]]:
    import io

    document = docx.Document(io.BytesIO(data))  # type: ignore[attr-defined]
    return (
        [paragraph.text for paragraph in document.paragraphs],
        [[[cell.text for cell in row.cells] for row in table.rows] for table in document.tables],
    )


def test_report_docx_parquet_and_sections_exports():
    docx = pytest.importorskip("docx")
    report = Report(PAYLOAD)
    assert _docx_content(report.export_docx(), docx) == _docx_content(generate_docx(PAYLOAD), docx)
    assert report.export_docx({"reproducible": True}) == generate_docx(PAYLOAD, docx_options={"reproducible": True})
    composed = {"meta": {"title": "S"}, "sections": [{"type": "text", "paragraphs": ["Hi"]}]}
    assert _docx_content(Report(composed).export_docx(), docx) == _docx_content(generate_docx(composed), docx)
    pytest.importorskip("pyarrow")
    parquet = report.export_parquet()
    assert parquet[:4] == b"PAR1"
    with pytest.raises(ValueError, match="Unknown table"):
        report.export_parquet(table="missing")
