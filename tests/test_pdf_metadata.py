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


def test_apply_pdf_metadata_pdfa_output_intent_and_xmp():
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Archive", "language": "en-US"}, pdf_a="2b")
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf[:8] == b"%PDF-1.7"
    intents = root["/OutputIntents"]
    assert len(intents) == 1
    intent = intents[0].get_object()
    assert intent["/S"] == "/GTS_PDFA1"
    assert intent["/DestOutputProfile"].get_object()["/N"] == 3
    assert intent["/DestOutputProfile"].get_object().get_data().startswith(b"\x00\x00")
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfaid:part>2</pdfaid:part>" in xmp
    assert "<pdfaid:conformance>B</pdfaid:conformance>" in xmp


def test_apply_pdf_metadata_pdfa3b_attachment_round_trip():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Archive", "language": "en-US"},
        pdf_a="3b",
        attachments=[{"name": "data.csv", "data": b"a,b\n1,2\n", "mime_type": "text/csv", "description": "Source"}],
    )
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert "/AF" in root
    assert reader.attachments["data.csv"] == [b"a,b\n1,2\n"]
    embedded = root["/Names"]["/EmbeddedFiles"]["/Names"][1].get_object()
    assert embedded["/EF"]["/F"].get_object()["/Subtype"] == "/text/csv"
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfaid:part>3</pdfaid:part>" in xmp


def test_apply_pdf_metadata_pdfa2b_rejects_attachments():
    with pytest.raises(ValueError, match="PDF/A-2b"):
        apply_pdf_metadata(
            FIXTURE.read_bytes(),
            {"title": "Archive"},
            pdf_a="2b",
            attachments=[{"name": "data.csv", "data": b"a,b\n"}],
        )


@pytest.mark.parametrize(
    ("attachments", "message"),
    [
        ("not-a-list", "must be a list"),
        ([{"name": "", "data": b"x"}], "name must be"),
        ([{"name": "a.txt", "data": "x"}], "data must be bytes"),
        ([{"name": "a.txt", "data": b"x", "mime_type": ""}], "mime_type"),
        ([{"name": "a.txt", "data": b"x", "description": 1}], "description"),
        ([{"name": "a.txt", "data": b"x"}, {"name": "a.txt", "data": b"y"}], "Duplicate"),
        ([{"name": "a.txt", "data": b"x", "bad": 1}], "Unsupported"),
    ],
)
def test_apply_pdf_metadata_rejects_invalid_attachments(attachments, message):
    with pytest.raises(ValueError, match=message):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, attachments=attachments)


def test_apply_pdf_metadata_rejects_invalid_pdfa():
    with pytest.raises(ValueError, match="PDF/A conformance"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, pdf_a="4f")


def test_apply_pdf_metadata_pdfa_defaults_language():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    out = io.BytesIO()
    writer.write(out)
    pdf = apply_pdf_metadata(out.getvalue(), {"title": "T"}, pdf_a="2b")
    assert _reader(pdf).trailer["/Root"]["/Lang"] == "en-US"


def test_apply_pdf_metadata_rejects_non_object_attachment():
    with pytest.raises(ValueError, match="must be an object"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, attachments=["nope"])


def test_apply_pdf_metadata_rejects_oversized_attachments(monkeypatch):
    import isis_report_lib.pdf_metadata as metadata

    monkeypatch.setattr(metadata, "_MAX_ATTACHMENT_BYTES", 1)
    with pytest.raises(ValueError, match="exceed"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, attachments=[{"name": "a", "data": b"too large"}])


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
