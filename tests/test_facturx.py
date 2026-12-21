"""Factur-X/ZUGFeRD hybrid invoices (validation, PDF/A-3b, XMP and CLI)."""

import io
import json
from pathlib import Path

import pytest

from isis_report_lib import FacturX, PdfProfile
from isis_report_lib.cli import main
from isis_report_lib.errors import PdfOptionError
from isis_report_lib.pdf_metadata import (
    apply_pdf_metadata,
    extract_pdf_attachment,
    list_pdf_attachments,
)
from isis_report_lib.pdf_options import _MAX_FACTUR_X_BYTES, _normalize_factur_x

FIXTURE = Path(__file__).resolve().parents[1] / "docs" / "assets" / "gallery" / "board-pack.pdf"

XML = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100">'
    "<rsm:ExchangedDocument/></rsm:CrossIndustryInvoice>"
)


def _reader(pdf: bytes):
    from pypdf import PdfReader

    return PdfReader(io.BytesIO(pdf))


def test_facturx_builder_defaults_and_fluent_setters():
    invoice = FacturX(XML)
    assert invoice.to_dict() == {
        "xml": XML,
        "level": "EN16931",
        "file_name": "factur-x.xml",
        "version": "1.0",
    }
    custom = invoice.with_level("basic-wl").with_file_name("invoice.xml").with_version("2.0")
    assert custom is invoice
    assert custom.to_dict() == {
        "xml": XML,
        "level": "BASIC WL",
        "file_name": "invoice.xml",
        "version": "2.0",
    }


@pytest.mark.parametrize(
    ("value", "display"),
    [
        ("minimum", "MINIMUM"),
        ("MINIMUM", "MINIMUM"),
        ("basic-wl", "BASIC WL"),
        ("basic wl", "BASIC WL"),
        ("basic_wl", "BASIC WL"),
        ("BASIC", "BASIC"),
        ("en16931", "EN16931"),
        ("EN 16931", "EN16931"),
        ("en-16931", "EN16931"),
        ("extended", "EXTENDED"),
        ("EXTENDED", "EXTENDED"),
    ],
)
def test_facturx_level_aliases(value, display):
    assert FacturX(XML, level=value).to_dict()["level"] == display


@pytest.mark.parametrize(
    ("kwargs", "message", "field"),
    [
        ({"xml": ""}, "empty", "factur_x.xml"),
        ({"xml": "   "}, "empty", "factur_x.xml"),
        ({"xml": 123}, "must be a string", "factur_x.xml"),
        ({"xml": XML + "\x00"}, "NUL", "factur_x.xml"),
        ({"xml": XML + "<!DOCTYPE x>"}, "DOCTYPE", "factur_x.xml"),
        ({"xml": XML + "<!entity x>"}, "ENTITY", "factur_x.xml"),
        ({"xml": XML, "level": "pro"}, "Unsupported Factur-X level", "factur_x.level"),
        ({"xml": XML, "level": 3}, "level must be a string", "factur_x.level"),
        ({"xml": XML, "file_name": ""}, "file_name", "factur_x.file_name"),
        ({"xml": XML, "file_name": "a\x00b"}, "file_name", "factur_x.file_name"),
        ({"xml": XML, "file_name": 3}, "file_name", "factur_x.file_name"),
        ({"xml": XML, "version": " "}, "version", "factur_x.version"),
        ({"xml": XML, "version": 1}, "version", "factur_x.version"),
    ],
)
def test_facturx_rejects_invalid_options(kwargs, message, field):
    with pytest.raises(PdfOptionError, match=message) as excinfo:
        FacturX(**kwargs)
    assert excinfo.value.field == field


def test_normalize_factur_x_rejects_unknown_keys():
    with pytest.raises(PdfOptionError, match="Unsupported Factur-X keys") as excinfo:
        _normalize_factur_x({"xml": XML, "unknown": "x"})
    assert excinfo.value.field == "factur_x.unknown"


def test_facturx_rejects_oversized_xml():
    oversized = XML + ("x" * (_MAX_FACTUR_X_BYTES + 1))
    with pytest.raises(PdfOptionError, match="exceeds") as excinfo:
        FacturX(oversized)
    assert excinfo.value.field == "factur_x.xml"


def test_normalize_factur_x_accepts_mapping_string_builder_and_none():
    assert _normalize_factur_x(None) is None
    assert _normalize_factur_x(XML)["level"] == "EN16931"
    assert _normalize_factur_x(FacturX(XML, level="minimum"))["level"] == "MINIMUM"
    assert _normalize_factur_x({"xml": XML, "level": "extended"})["level"] == "EXTENDED"
    with pytest.raises(PdfOptionError, match="must be a FacturX builder") as excinfo:
        _normalize_factur_x(["not", "valid"])
    assert excinfo.value.field == "factur_x"
    with pytest.raises(PdfOptionError, match="xml is required") as excinfo:
        _normalize_factur_x({"level": "minimum"})
    assert excinfo.value.field == "factur_x.xml"


def test_pdf_profile_with_factur_x_selects_pdf_a3b():
    invoice = FacturX(XML, level="minimum")
    options = PdfProfile().with_factur_x(invoice).to_dict()
    assert options == {"factur_x": invoice.to_dict(), "pdf_a": "3b"}


def test_apply_pdf_metadata_facturx_embeds_invoice_and_xmp():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Invoice", "language": "en-US"},
        factur_x=FacturX(XML),
    )
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-1.7")
    assert root["/OutputIntents"]
    assert reader.attachments["factur-x.xml"] == [XML.encode("utf-8")]
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    for expected in (
        "<pdfaid:part>3</pdfaid:part>",
        "<pdfaid:conformance>B</pdfaid:conformance>",
        "<fx:DocumentType>INVOICE</fx:DocumentType>",
        "<fx:DocumentFileName>factur-x.xml</fx:DocumentFileName>",
        "<fx:Version>1.0</fx:Version>",
        "<fx:ConformanceLevel>EN16931</fx:ConformanceLevel>",
        'xmlns:fx="urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#"',
        "<pdfaSchema:schema>Factur-X PDFA Extension Schema</pdfaSchema:schema>",
        "<pdfaSchema:namespaceURI>urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#</pdfaSchema:namespaceURI>",
        "<pdfaSchema:prefix>fx</pdfaSchema:prefix>",
        "<pdfaProperty:name>DocumentFileName</pdfaProperty:name>",
        "<pdfaProperty:name>DocumentType</pdfaProperty:name>",
        "<pdfaProperty:name>Version</pdfaProperty:name>",
        "<pdfaProperty:name>ConformanceLevel</pdfaProperty:name>",
    ):
        assert expected in xmp, expected
    filespec = root["/AF"][0].get_object()
    assert filespec["/F"] == "factur-x.xml"
    assert filespec["/UF"] == "factur-x.xml"
    assert filespec["/Desc"] == "Factur-X invoice"
    assert filespec["/AFRelationship"] == "/Data"
    assert filespec["/EF"]["/F"].get_object()["/Subtype"] == "/application/xml"
    infos = list_pdf_attachments(pdf)
    assert [(item.name, item.mime_type, item.description, item.relationship) for item in infos] == [
        ("factur-x.xml", "application/xml", "Factur-X invoice", "Data")
    ]
    assert extract_pdf_attachment(pdf, "factur-x.xml") == XML.encode("utf-8")


def test_apply_pdf_metadata_facturx_custom_fields_and_attachments():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Invoice", "language": "en-US"},
        attachments=[{"name": "data.csv", "data": b"a,b\n", "mime_type": "text/csv"}],
        factur_x=FacturX(XML, level="basic-wl", file_name="invoice.xml", version="2.0"),
    )
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert set(reader.attachments) == {"data.csv", "invoice.xml"}
    assert len(root["/AF"]) == 2
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<fx:DocumentFileName>invoice.xml</fx:DocumentFileName>" in xmp
    assert "<fx:Version>2.0</fx:Version>" in xmp
    assert "<fx:ConformanceLevel>BASIC WL</fx:ConformanceLevel>" in xmp


def test_apply_pdf_metadata_facturx_escapes_xmp_values():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Invoice", "language": "en-US"},
        factur_x=FacturX(XML, file_name="a&b.xml", version="1.0<beta>"),
    )
    xmp = _reader(pdf).trailer["/Root"]["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<fx:DocumentFileName>a&amp;b.xml</fx:DocumentFileName>" in xmp
    assert "<fx:Version>1.0&lt;beta&gt;</fx:Version>" in xmp
    assert extract_pdf_attachment(pdf, "a&b.xml") == XML.encode("utf-8")


def test_apply_pdf_metadata_facturx_with_pdf_ua_keeps_both_schemas():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Invoice", "language": "en-US"},
        pdf_ua=True,
        factur_x=FacturX(XML),
    )
    xmp = _reader(pdf).trailer["/Root"]["/Metadata"].get_object().get_data().decode("utf-8")
    assert xmp.count("<pdfaExtension:schemas>") == 1
    assert "<pdfuaid:part>1</pdfuaid:part>" in xmp
    assert "<pdfaSchema:prefix>pdfuaid</pdfaSchema:prefix>" in xmp
    assert "<pdfaSchema:prefix>fx</pdfaSchema:prefix>" in xmp


def test_apply_pdf_metadata_facturx_explicit_pdfa3b_and_reproducible():
    kwargs = {
        "pdf_a": "3b",
        "factur_x": FacturX(XML),
        "reproducible": True,
    }
    first = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Invoice", "language": "en-US"}, **kwargs)
    second = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Invoice", "language": "en-US"}, **kwargs)
    assert first == second
    assert "<pdfaid:part>3</pdfaid:part>" in _reader(first).trailer["/Root"]["/Metadata"].get_object().get_data().decode("utf-8")


@pytest.mark.parametrize("profile", ["1b", "2b", "2u", "3a", "3u", "4", "4e", "4f"])
def test_apply_pdf_metadata_facturx_rejects_other_pdfa_profiles(profile):
    with pytest.raises(PdfOptionError, match="PDF/A-3b") as excinfo:
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Invoice"}, pdf_a=profile, factur_x=FacturX(XML))
    assert excinfo.value.field == "pdf_a"


def test_apply_pdf_metadata_facturx_rejects_encryption_and_pdf_ua2():
    with pytest.raises(PdfOptionError, match="does not allow encryption") as excinfo:
        apply_pdf_metadata(
            FIXTURE.read_bytes(),
            {"title": "Invoice"},
            factur_x=FacturX(XML),
            encryption={"user_password": "u"},
        )
    assert excinfo.value.field == "encryption"
    with pytest.raises(PdfOptionError, match="PDF 2.0") as excinfo:
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Invoice"}, factur_x=FacturX(XML), pdf_ua2=True)
    assert excinfo.value.field == "pdf_ua2"


def test_apply_pdf_metadata_facturx_rejects_duplicate_attachment_and_size_limit(monkeypatch):
    with pytest.raises(PdfOptionError, match="already attached") as excinfo:
        apply_pdf_metadata(
            FIXTURE.read_bytes(),
            {"title": "Invoice"},
            attachments=[{"name": "factur-x.xml", "data": b"<x/>"}],
            factur_x=FacturX(XML),
        )
    assert excinfo.value.field == "attachments"
    import isis_report_lib.pdf_processing.postprocess as postprocess

    monkeypatch.setattr(postprocess, "_MAX_ATTACHMENT_BYTES", 10)
    with pytest.raises(PdfOptionError, match="exceed 10 bytes") as excinfo:
        apply_pdf_metadata(
            FIXTURE.read_bytes(),
            {"title": "Invoice"},
            attachments=[{"name": "a.txt", "data": b"12345"}],
            factur_x=FacturX(XML),
        )
    assert excinfo.value.field == "attachments"


def test_apply_pdf_metadata_facturx_rejects_invalid_spec():
    with pytest.raises(PdfOptionError, match="DOCTYPE") as excinfo:
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Invoice"}, factur_x={"xml": XML + "<!DOCTYPE x>"})
    assert excinfo.value.field == "factur_x.xml"


class FakePage:
    def __init__(self, pdf_bytes: bytes):
        self.pdf_bytes = pdf_bytes
        self.pdf_kwargs: dict[str, object] | None = None
        self.closed = False

    def on(self, event, handler):
        pass

    async def set_content(self, html, timeout=None):
        self.html = html

    async def pdf(self, **kwargs):
        self.pdf_kwargs = kwargs
        return self.pdf_bytes

    async def close(self):
        self.closed = True


@pytest.fixture
def fake_page(monkeypatch):
    fake = FakePage(FIXTURE.read_bytes())
    called = {"count": 0}

    async def fake_new_page(allowed_hosts=None):
        called["count"] += 1
        return fake

    monkeypatch.setattr("isis_report_lib.pdf.new_page", fake_new_page)
    return fake, called


async def test_get_pdf_from_html_facturx_selects_pdf_a3b(fake_page):
    from isis_report_lib.pdf import get_pdf_from_html

    fake, called = fake_page
    pdf = await get_pdf_from_html("<html/>", factur_x=FacturX(XML, level="minimum"))
    assert called["count"] == 1
    assert fake.pdf_kwargs is not None
    assert "factur_x" not in fake.pdf_kwargs and "pdf_a" not in fake.pdf_kwargs
    assert fake.closed is True
    reader = _reader(pdf)
    assert reader.attachments["factur-x.xml"] == [XML.encode("utf-8")]
    xmp = reader.trailer["/Root"]["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfaid:part>3</pdfaid:part>" in xmp
    assert "<fx:ConformanceLevel>MINIMUM</fx:ConformanceLevel>" in xmp


@pytest.mark.parametrize(
    ("kwargs", "message", "field"),
    [
        ({"factur_x": FacturX(XML), "pdf_a": "2b"}, "PDF/A-3b", "pdf_a"),
        ({"factur_x": FacturX(XML), "encryption": {"user_password": "u"}}, "encryption", "encryption"),
        ({"factur_x": {"xml": "   "}}, "empty", "factur_x.xml"),
        ({"factur_x": {"xml": XML + "<!DOCTYPE x>"}}, "DOCTYPE", "factur_x.xml"),
    ],
)
async def test_get_pdf_from_html_facturx_validation_before_rendering(fake_page, kwargs, message, field):
    from isis_report_lib.pdf import get_pdf_from_html

    _, called = fake_page
    with pytest.raises(PdfOptionError, match=message) as excinfo:
        await get_pdf_from_html("<html/>", **kwargs)
    assert excinfo.value.field == field
    assert called["count"] == 0


def test_weasyprint_rejects_facturx():
    from isis_report_lib.pdf_backends import render_weasyprint

    with pytest.raises(PdfOptionError, match="Factur-X") as excinfo:
        render_weasyprint("<html/>", {"factur_x": FacturX(XML)})
    assert excinfo.value.field == "factur_x"


async def test_service_merges_metadata_for_facturx(monkeypatch):
    from isis_report_lib import pdf
    from isis_report_lib.service import TabularReportService

    seen: dict = {}

    async def fake_pdf(html, allowed_hosts=None, debug_dir=None, **options):
        seen.update(options)
        return b"%PDF-fake"

    monkeypatch.setattr(pdf, "get_pdf_from_html", fake_pdf)
    service = TabularReportService(pdf_options={"factur_x": FacturX(XML)})
    result = await service.execute(
        {
            "meta": {"title": "Board Pack", "company": "ACME", "sub_title": "Q1", "locale": "pt-BR"},
            "layout": {"value": {"label": "Value"}},
            "data": [{"value": "ok"}],
        }
    )
    assert result == b"%PDF-fake"
    assert isinstance(seen["factur_x"], FacturX)
    assert seen["metadata"] == {
        "title": "Board Pack",
        "author": "ACME",
        "subject": "Q1",
        "language": "pt-BR",
        "creator": "isis-report-lib",
    }


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


PAYLOAD = {
    "meta": {"title": "Order", "mode": "exact"},
    "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
    "data": [{"product": "Pen"}],
}


def test_cli_facturx_usage_errors(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    xml = _write(tmp_path, "invoice.xml", XML)
    out = tmp_path / "out.pdf"
    assert main(["generate", str(src), "-o", str(out), "--factur-x-level", "minimum"]) == 2
    assert "requires --factur-x" in capsys.readouterr().err
    assert main(["generate", str(src), "-o", str(out), "--factur-x", str(xml), "--format", "csv"]) == 2
    assert "only apply to PDF output" in capsys.readouterr().err
    assert main(["generate", str(src), "-o", str(out), "--factur-x", str(tmp_path / "missing.xml")]) == 2
    assert "Factur-X XML file not found" in capsys.readouterr().err


def test_cli_facturx_forwards_builder(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    xml = _write(tmp_path, "invoice.xml", XML)
    out = tmp_path / "out.pdf"
    seen: dict = {}

    def fake_generate(payload, opts, *args, **kwargs):
        seen.update(opts)
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "-o", str(out), "--factur-x", str(xml), "--factur-x-level", "basic-wl"]) == 0
    assert out.read_bytes() == b"%PDF-mock"
    assert seen["factur_x"].to_dict() == {
        "xml": XML,
        "level": "BASIC WL",
        "file_name": "factur-x.xml",
        "version": "1.0",
    }
    capsys.readouterr()

    batch = tmp_path / "reports"
    batch.mkdir()
    (batch / "a.json").write_text(json.dumps(PAYLOAD), encoding="utf-8")
    calls: list[dict] = []

    def fake_batch(payload, opts, *args, **kwargs):
        calls.append(dict(opts))
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_batch)
    out_dir = tmp_path / "out"
    assert main(["generate", str(batch), "-o", str(out_dir), "--format", "pdf", "--factur-x", str(xml)]) == 0
    assert len(calls) == 1 and calls[0]["factur_x"].to_dict()["level"] == "EN16931"


def test_cli_facturx_default_level_and_json_error(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    xml = _write(tmp_path, "invoice.xml", XML)
    out = tmp_path / "out.pdf"
    seen: dict = {}

    def fake_generate(payload, opts, *args, **kwargs):
        seen["factur_x"] = opts["factur_x"]
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "-o", str(out), "--factur-x", str(xml)]) == 0
    assert seen["factur_x"].to_dict()["level"] == "EN16931"
    capsys.readouterr()

    bad = _write(tmp_path, "bad.xml", XML + "<!DOCTYPE x>")
    assert main(["generate", str(src), "-o", str(out), "--factur-x", str(bad), "--json"]) == 2
    error = json.loads(capsys.readouterr().err)
    assert error["field"] == "factur_x.xml"
    assert "DOCTYPE" in error["error"]


def test_completions_and_man_include_facturx():
    from isis_report_lib.cli import build_parser
    from isis_report_lib.completions import render_completions, render_man_page

    parser = build_parser()
    assert "--factur-x" in render_completions("bash", parser)
    man = render_man_page(parser, format="text")
    assert "--factur-x" in man and "--factur-x-level" in man
