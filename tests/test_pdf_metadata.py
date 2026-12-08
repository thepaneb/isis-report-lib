"""PDF metadata, PDF/UA markers and font audit tests."""

import io
from pathlib import Path

import pytest

from isis_report_lib.pdf_metadata import FontAudit, apply_pdf_metadata, audit_pdf_fonts

FIXTURE = Path(__file__).resolve().parents[1] / "docs" / "assets" / "gallery" / "board-pack.pdf"


def _reader(pdf: bytes):
    from pypdf import PdfReader

    return PdfReader(io.BytesIO(pdf))


def test_apply_pdf_metadata_sets_info():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Board & Pack", "author": "ACME", "subject": "Quarterly", "keywords": "finance, q1", "language": "pt-BR"},
    )
    reader = _reader(pdf)
    assert reader.metadata.title == "Board & Pack"
    assert reader.metadata.author == "ACME"
    assert reader.metadata.subject == "Quarterly"
    assert reader.metadata.keywords == "finance, q1"


def test_apply_pdf_metadata_sets_pdfua_markers():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Board Pack", "author": "ACME", "language": "pt-BR"},
        pdf_ua=True,
    )
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf[:8] == b"%PDF-1.7"
    assert root["/Lang"] == "pt-BR"
    assert bool(root["/MarkInfo"]["/Marked"]) is True
    assert bool(root["/ViewerPreferences"]["/DisplayDocTitle"]) is True
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfuaid:part>1</pdfuaid:part>" in xmp
    assert "<dc:title>" in xmp


def test_apply_pdf_metadata_escapes_xmp():
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "A & B <C>", "language": "en-US"}, pdf_ua=True)
    xmp = _reader(pdf).trailer["/Root"]["/Metadata"].get_object().get_data().decode("utf-8")
    assert "A &amp; B &lt;C&gt;" in xmp


def test_apply_pdf_metadata_noop_without_options():
    pdf = FIXTURE.read_bytes()
    assert apply_pdf_metadata(pdf) == pdf
    assert apply_pdf_metadata(pdf, {"title": None}) == pdf


def test_apply_pdf_metadata_pdfua_defaults_language():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    out = io.BytesIO()
    writer.write(out)
    pdf = apply_pdf_metadata(out.getvalue(), {"title": "T"}, pdf_ua=True)
    assert _reader(pdf).trailer["/Root"]["/Lang"] == "en-US"


def test_font_is_embedded_branches():
    from pypdf.generic import DictionaryObject, NameObject

    from isis_report_lib.pdf_metadata import _font_is_embedded

    assert _font_is_embedded(DictionaryObject()) is False
    assert _font_is_embedded(DictionaryObject({NameObject("/FontDescriptor"): DictionaryObject({})})) is False
    assert (
        _font_is_embedded(
            DictionaryObject({NameObject("/FontDescriptor"): DictionaryObject({NameObject("/FontFile2"): DictionaryObject()})})
        )
        is True
    )
    descendants = DictionaryObject(
        {
            NameObject("/DescendantFonts"): [
                DictionaryObject({NameObject("/FontDescriptor"): DictionaryObject({NameObject("/FontFile3"): DictionaryObject()})})
            ]
        }
    )
    assert _font_is_embedded(descendants) is True


def test_audit_pdf_fonts_handles_missing_resources():
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.pages[0].pop("/Resources", None)
    out = io.BytesIO()
    writer.write(out)
    assert audit_pdf_fonts(out.getvalue()) == []

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.pages[0][NameObject("/Resources")] = DictionaryObject()
    out = io.BytesIO()
    writer.write(out)
    assert audit_pdf_fonts(out.getvalue()) == []


@pytest.mark.parametrize(
    ("metadata", "message"),
    [
        ({"unknown": "x"}, "Unsupported PDF metadata"),
        ({"title": 1}, "must be a string"),
        ("title", "must be an object"),
    ],
)
def test_apply_pdf_metadata_rejects_invalid(metadata, message):
    with pytest.raises(ValueError, match=message):
        apply_pdf_metadata(FIXTURE.read_bytes(), metadata)


def test_apply_pdf_metadata_rejects_invalid_ua_flag():
    with pytest.raises(ValueError, match="boolean"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, pdf_ua="yes")


def test_audit_pdf_fonts_reports_embedded_fonts():
    fonts = audit_pdf_fonts(FIXTURE.read_bytes())
    assert fonts
    assert all(isinstance(font, FontAudit) for font in fonts)
    assert all(font.embedded for font in fonts)
    assert any("Arial" in font.name for font in fonts)
