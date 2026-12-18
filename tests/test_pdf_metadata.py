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


def _kids(element):
    """Raw /K children of a structure element as a list (pypdf resolves values)."""
    kids = element.raw_get("/K")
    return list(kids) if isinstance(kids, list) else [kids]


def test_apply_pdf_metadata_sets_pdfua2_markers_and_repairs():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Board Pack", "author": "ACME", "language": "pt-BR"},
        pdf_ua2=True,
    )
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf[:8] == b"%PDF-2.0"
    assert root["/Lang"] == "pt-BR"
    assert bool(root["/MarkInfo"]["/Marked"]) is True
    assert bool(root["/ViewerPreferences"]["/DisplayDocTitle"]) is True
    struct_root = root["/StructTreeRoot"].get_object()
    assert len(struct_root["/Namespaces"]) == 1
    document = _kids(struct_root)[0].get_object()
    assert document["/NS"].get_object()["/NS"] == "http://iso.org/pdf2/ssn"
    assert document["/NS"].get_object()["/Type"] == "/Namespace"
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfuaid:part>2</pdfuaid:part>" in xmp
    assert "<pdfuaid:rev>2024</pdfuaid:rev>" in xmp


def test_apply_pdf_metadata_pdfua2_with_pdfa4e():
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T", "language": "en-US"}, pdf_a="4e", pdf_ua2=True)
    root = _reader(pdf).trailer["/Root"]
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfuaid:part>2</pdfuaid:part>" in xmp
    assert "<pdfaid:part>4</pdfaid:part>" in xmp
    assert "<pdfaid:conformance>E</pdfaid:conformance>" in xmp
    assert "pdfaExtension:schemas" in xmp
    assert "<pdfaSchema:prefix>pdfuaid</pdfaSchema:prefix>" in xmp


def test_apply_pdf_metadata_rejects_pdfua2_conflicts():
    fixture = FIXTURE.read_bytes()
    with pytest.raises(ValueError, match="cannot be combined"):
        apply_pdf_metadata(fixture, pdf_ua=True, pdf_ua2=True)
    with pytest.raises(ValueError, match="PDF 2.0"):
        apply_pdf_metadata(fixture, pdf_a="2b", pdf_ua2=True)
    with pytest.raises(ValueError, match="cannot be combined"):
        apply_pdf_metadata(fixture, pdf_ua2=True, encryption={"user_password": "u"})


def _structure_fixture() -> bytes:
    """A minimal tagged PDF with the structure problems PDF/UA-2 repairs."""
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, BooleanObject, DictionaryObject, NameObject, NumberObject, TextStringObject

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    root = writer.root_object
    root[NameObject("/Lang")] = TextStringObject("en-US")
    root[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): BooleanObject(True)})
    struct_root_ref = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/StructTreeRoot")}))

    def element(kind: str, parent, kids):
        return writer._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/StructElem"),
                    NameObject("/S"): NameObject(kind),
                    NameObject("/P"): parent,
                    NameObject("/K"): ArrayObject(kids),
                }
            )
        )

    document_ref = element("/Document", struct_root_ref, [])
    nonstruct_ref = element("/NonStruct", document_ref, [NumberObject(1)])
    figure_ref = element("/Figure", document_ref, [NumberObject(2)])
    table_ref = element("/Table", document_ref, [])
    wide_row = element("/TR", table_ref, [element("/TD", table_ref, []), element("/TD", table_ref, [])])
    narrow_row = element("/TR", table_ref, [element("/TD", table_ref, [])])
    writer.get_object(table_ref)[NameObject("/K")] = ArrayObject([wide_row, narrow_row])
    writer.get_object(document_ref)[NameObject("/K")] = ArrayObject([NumberObject(0), nonstruct_ref, figure_ref, table_ref])
    writer.get_object(struct_root_ref)[NameObject("/K")] = ArrayObject([document_ref])
    root[NameObject("/StructTreeRoot")] = struct_root_ref
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_pdfua2_repairs_content_items_nonstruct_figure_alt_and_tables():
    pdf = apply_pdf_metadata(_structure_fixture(), {"title": "T", "language": "en-US"}, pdf_ua2=True)
    struct_root = _reader(pdf).trailer["/Root"]["/StructTreeRoot"].get_object()
    document = _kids(struct_root)[0].get_object()
    kids = _kids(document)
    # The bare MCID 0 is wrapped in a P element; the NonStruct is flattened to
    # its content item (which is then wrapped); the Figure got an /Alt.
    assert len(kids) == 4
    assert kids[0].get_object()["/S"] == "/P"
    assert int(kids[0].get_object()["/K"]) == 0
    assert kids[1].get_object()["/S"] == "/P"
    assert int(kids[1].get_object()["/K"]) == 1
    figure = kids[2].get_object()
    assert figure["/S"] == "/Figure"
    assert figure["/Alt"] == "Figure"
    for kid in kids:
        assert kid.get_object()["/P"] is document
    # The narrow table row was padded to the widest row.
    table = kids[3].get_object()
    rows = [_kids(row) for row in _kids(table)]
    assert [len(row) for row in rows] == [2, 2]


def test_destination_y_variants():
    from pypdf.generic import ArrayObject, NameObject, NumberObject

    from isis_report_lib.pdf_processing.compliance import _destination_y

    page = NumberObject(1)
    assert _destination_y(ArrayObject([page, NameObject("/XYZ"), NumberObject(0), NumberObject(120), NumberObject(0)])) == 120.0
    assert _destination_y(ArrayObject([page, NameObject("/FitH"), NumberObject(80)])) == 80.0
    assert _destination_y(ArrayObject([page, NameObject("/FitBH"), NumberObject(70)])) == 70.0
    assert _destination_y(ArrayObject([page, NameObject("/Fit")])) is None
    assert _destination_y([page]) is None


def test_destination_array_resolves_named_destinations():
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

    from isis_report_lib.pdf_processing.compliance import _destination_array

    writer = _writer_with_page()
    page = writer.pages[0].indirect_reference
    direct = ArrayObject([page, NameObject("/Fit")])
    converted = _destination_array(writer, direct)
    assert converted is not None and converted[0].idnum == page.idnum and converted[1] == "/Fit"
    assert _destination_array(writer, DictionaryObject({NameObject("/D"): direct}))[1] == "/Fit"
    writer.root_object[NameObject("/Dests")] = DictionaryObject({NameObject("/chapter"): direct})
    assert _destination_array(writer, TextStringObject("chapter"))[1] == "/Fit"
    names = DictionaryObject({NameObject("/Names"): ArrayObject([TextStringObject("deep"), direct])})
    writer.root_object[NameObject("/Names")] = DictionaryObject({NameObject("/Dests"): names})
    assert _destination_array(writer, NameObject("/deep"))[1] == "/Fit"
    assert _destination_array(writer, NameObject("/missing")) is None
    assert _destination_array(writer, 42) is None


def _rich_structure_fixture() -> bytes:
    """A tagged PDF exercising every PDF/UA-2 repair branch."""
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, BooleanObject, DictionaryObject, NameObject, NumberObject, TextStringObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    page_ref = page.indirect_reference
    root = writer.root_object
    root[NameObject("/Lang")] = TextStringObject("en-US")
    root[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): BooleanObject(True)})
    struct_root_ref = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/StructTreeRoot")}))

    def element(kind: str, parent, kids):
        return writer._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/StructElem"),
                    NameObject("/S"): NameObject(kind),
                    NameObject("/P"): parent,
                    NameObject("/K"): ArrayObject(kids),
                }
            )
        )

    document = element("/Document", struct_root_ref, [])
    writer.get_object(document).update({NameObject("/Pg"): page_ref})
    mcr = DictionaryObject({NameObject("/Type"): NameObject("/MCR"), NameObject("/MCID"): NumberObject(1), NameObject("/Pg"): page_ref})
    document_kids = [NumberObject(0), mcr]

    table = element("/Table", document, [])
    thead = element("/THead", table, [])
    row_wide = element("/TR", thead, [element("/TD", thead, []), element("/TD", thead, [])])
    row_narrow = element("/TR", thead, [element("/TD", thead, [])])
    writer.get_object(thead)[NameObject("/K")] = ArrayObject([row_wide, row_narrow])
    document_kids.append(table)

    table_content = element("/Table", document, [NumberObject(2)])
    row_content = element("/TR", document, [NumberObject(3)])
    list_ref = element("/L", document, [])
    list_item = element("/LI", list_ref, [NumberObject(4)])
    writer.get_object(list_ref)[NameObject("/K")] = ArrayObject([list_item])
    figure = element("/Figure", document, [])
    span = element("/Span", figure, [NumberObject(5)])
    writer.get_object(figure)[NameObject("/K")] = ArrayObject([span])
    writer.get_object(span)[NameObject("/Alt")] = TextStringObject("Inherited")
    document_kids.extend([table_content, row_content, list_ref, figure])
    writer.get_object(document)[NameObject("/K")] = ArrayObject(document_kids)
    writer.get_object(struct_root_ref)[NameObject("/K")] = ArrayObject([document])
    root[NameObject("/StructTreeRoot")] = struct_root_ref

    # Named destinations, outline and a link annotation.
    named = ArrayObject([page_ref, NameObject("/XYZ"), NumberObject(0), NumberObject(50), NumberObject(0)])
    root[NameObject("/Dests")] = DictionaryObject({NameObject("/deep"): named})
    outline_item_2 = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Title"): TextStringObject("Second"),
                NameObject("/A"): DictionaryObject({NameObject("/S"): NameObject("/GoTo"), NameObject("/D"): TextStringObject("deep")}),
            }
        )
    )
    outline_item_1 = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Title"): TextStringObject("First"),
                NameObject("/Dest"): ArrayObject([page_ref, NameObject("/XYZ"), NumberObject(0), NumberObject(100), NumberObject(0)]),
                NameObject("/Next"): outline_item_2,
            }
        )
    )
    outlines = writer._add_object(DictionaryObject({NameObject("/First"): outline_item_1, NameObject("/Last"): outline_item_2}))
    root[NameObject("/Outlines")] = outlines
    link = writer._add_object(
        DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Link"),
                NameObject("/Rect"): ArrayObject([NumberObject(0), NumberObject(0), NumberObject(10), NumberObject(10)]),
                NameObject("/Dest"): ArrayObject([page_ref, NameObject("/Fit")]),
                NameObject("/A"): DictionaryObject(
                    {
                        NameObject("/S"): NameObject("/GoTo"),
                        NameObject("/D"): ArrayObject([page_ref, NameObject("/FitH"), NumberObject(150)]),
                    }
                ),
            }
        )
    )
    page[NameObject("/Annots")] = ArrayObject([link])
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_pdfua2_repairs_all_structure_branches():
    pdf = apply_pdf_metadata(_rich_structure_fixture(), {"title": "T", "language": "en-US"}, pdf_ua2=True)
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    struct_root = root["/StructTreeRoot"].get_object()
    document = _kids(struct_root)[0].get_object()
    page = reader.pages[0].indirect_reference
    kinds = [kid.get_object().get("/S") for kid in _kids(document) if kid.get_object().get("/S")]
    assert "/Table" in kinds and "/L" in kinds

    # Outline destinations become structure destinations, including a named one.
    outline = root["/Outlines"].get_object()
    first = outline["/First"].get_object()
    assert first["/Dest"][0].idnum != page.idnum
    second = first["/Next"].get_object()
    assert second["/A"]["/D"][0].idnum != page.idnum

    # Link annotation destinations (direct and through a GoTo action).
    annotation = reader.pages[0]["/Annots"][0].get_object()
    assert annotation["/Dest"][0].idnum != page.idnum
    assert annotation["/A"]["/D"][0].idnum != page.idnum

    # Content items under Table/TR/LI are wrapped in TD/TR/LBody.
    tables = [kid.get_object() for kid in _kids(document) if kid.get_object().get("/S") == "/Table"]
    assert any(_kids(table) and _kids(table)[0].get_object().get("/S") == "/TR" for table in tables)
    rows = [kid.get_object() for kid in _kids(document) if kid.get_object().get("/S") == "/TR"]
    assert rows and all(kid.get_object().get("/S") == "/TD" for kid in _kids(rows[0]))
    lists = [kid.get_object() for kid in _kids(document) if kid.get_object().get("/S") == "/L"]
    assert lists and all(kid.get_object().get("/S") == "/LBody" for kid in _kids(_kids(lists[0])[0].get_object()))

    # Figure /Alt is inherited from its child.
    figures = [kid.get_object() for kid in _kids(document) if kid.get_object().get("/S") == "/Figure"]
    assert figures and figures[0]["/Alt"] == "Inherited"


def _writer_with_page():
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    return writer


def test_structure_destination_picks_mcid_then_page_then_fallback():
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

    from isis_report_lib.pdf_processing.compliance import _structure_destination

    writer = _writer_with_page()
    page = writer.pages[0].indirect_reference
    element = writer._add_object(DictionaryObject({NameObject("/S"): NameObject("/P")}))
    fallback = writer._add_object(DictionaryObject({NameObject("/S"): NameObject("/Document")}))
    destination = ArrayObject([page, NameObject("/XYZ"), NumberObject(0), NumberObject(50), NumberObject(0)])

    converted = _structure_destination(writer, destination, {page.idnum: element}, {}, {}, fallback)
    assert converted[0].idnum == element.idnum
    assert converted[1] == "/XYZ"

    other = writer._add_object(DictionaryObject({NameObject("/S"): NameObject("/Span")}))
    converted = _structure_destination(
        writer, destination, {page.idnum: element}, {(page.idnum, 7): other}, {(page.idnum, 7): 48.0}, fallback
    )
    assert converted[0].idnum == other.idnum

    converted = _structure_destination(writer, destination, {}, {}, {}, fallback)
    assert converted[0].idnum == fallback.idnum
    assert _structure_destination(writer, ArrayObject([NameObject("/X")]), {}, {}, {}, fallback) is None


def test_page_text_positions_reads_marked_content():
    from pypdf.generic import DecodedStreamObject, NameObject

    from isis_report_lib.pdf_processing.compliance import _page_text_positions

    writer = _writer_with_page()
    page = writer.pages[0]
    stream = DecodedStreamObject()
    stream.set_data(
        b"/OC << /MCID 3 >> BDC BT 1 0 0 1 0 100 Tm (hi) Tj ET EMC "
        b"q BMC (artifact) Tj EMC Q "
        b"/OC << /MCID 4 >> BDC BT 1 0 0 1 0 60 Tm (a) Tj 0 -20 Td (b) Tj ET EMC"
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    assert _page_text_positions(writer, page) == {3: 100.0, 4: 40.0}


def test_mark_and_struct_items_edge_cases():
    from pypdf.generic import DictionaryObject

    from isis_report_lib.pdf_processing.common import _mark
    from isis_report_lib.pdf_processing.compliance import _struct_items

    assert _mark(set(), 5) is True
    assert _struct_items(None, DictionaryObject()) == []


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
    assert root["/Metadata"].get_object()["/Type"] == "/Metadata"
    assert root["/Metadata"].get_object()["/Subtype"] == "/XML"
    assert "<pdfaid:part>2</pdfaid:part>" in xmp
    assert "<pdfaid:conformance>B</pdfaid:conformance>" in xmp
    # pypdf may expose the /ID entries as bytes or as a decoded text string;
    # only the presence of two identical, non-empty identifiers matters here.
    ids = reader.trailer["/ID"]
    assert len(ids) == 2 and ids[0] == ids[1] and len(ids[0]) > 0


def test_scan_stream_cids_walks_form_xobjects():
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    from isis_report_lib.pdf_processing.compliance import _scan_stream_cids

    writer = _writer_with_page()
    font_ref = writer._add_object(
        DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0")})
    )
    form = DecodedStreamObject()
    form.set_data(b"/F1 10 Tf (AB) Tj")
    form.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form")})
    form_ref = writer._add_object(form)
    resources = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref}),
            NameObject("/XObject"): DictionaryObject({NameObject("/X1"): form_ref}),
        }
    )
    content = DecodedStreamObject()
    content.set_data(b"q /X1 Do Q")
    used: dict = {}
    _scan_stream_cids(writer, content, resources, used, 0)
    assert used[font_ref.idnum] == {0x4142}


def test_scan_stream_cids_ignores_malformed_input():
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    from isis_report_lib.pdf_processing.compliance import _scan_stream_cids

    writer = _writer_with_page()
    used: dict = {}
    _scan_stream_cids(writer, "not a stream", DictionaryObject(), used, 0)
    assert used == {}
    font_ref = writer._add_object(DictionaryObject())
    image_ref = writer._add_object(DictionaryObject({NameObject("/Subtype"): NameObject("/Image")}))
    resources = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref}),
            NameObject("/XObject"): DictionaryObject({NameObject("/Img"): image_ref}),
        }
    )
    content = DecodedStreamObject()
    content.set_data(b"/Missing 10 Tf (x) Tj /F1 10 Tf 42 Tj q /Img Do Q")
    _scan_stream_cids(writer, content, resources, used, 0)
    assert used == {font_ref.idnum: set()}


@pytest.mark.parametrize(
    ("profile", "part", "conformance", "header"),
    [
        ("1a", "1", "A", b"%PDF-1.4"),
        ("2a", "2", "A", b"%PDF-1.7"),
        ("2u", "2", "U", b"%PDF-1.7"),
        ("3a", "3", "A", b"%PDF-1.7"),
        ("3u", "3", "U", b"%PDF-1.7"),
    ],
)
def test_apply_pdf_metadata_pdfa_a_u_profiles(profile, part, conformance, header):
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T", "language": "en-US"}, pdf_a=profile)
    assert pdf.startswith(header)
    xmp = _reader(pdf).trailer["/Root"]["/Metadata"].get_object().get_data().decode("utf-8")
    assert f"<pdfaid:part>{part}</pdfaid:part>" in xmp
    assert f"<pdfaid:conformance>{conformance}</pdfaid:conformance>" in xmp


def test_pdfa_attachment_rules_by_part():
    attachment = [{"name": "a.xml", "data": b"<x/>"}]
    for profile in ("1a", "1b", "2a", "2b", "2u"):
        with pytest.raises(ValueError, match="embedded files"):
            apply_pdf_metadata(FIXTURE.read_bytes(), pdf_a=profile, attachments=attachment)
    for profile in ("3a", "3b", "3u"):
        assert isinstance(apply_pdf_metadata(FIXTURE.read_bytes(), pdf_a=profile, attachments=attachment), bytes)


def test_pdfa_a_u_conflicts_with_pdf_ua():
    fixture = FIXTURE.read_bytes()
    with pytest.raises(ValueError, match="PDF/UA-1"):
        apply_pdf_metadata(fixture, pdf_a="1a", pdf_ua=True)
    for profile in ("2a", "2u", "3a", "3u"):
        with pytest.raises(ValueError, match="PDF 2.0"):
            apply_pdf_metadata(fixture, pdf_a=profile, pdf_ua2=True)


def test_apply_pdf_metadata_pdfa1b_markers_and_cid_sets():
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Archive", "language": "en-US"}, pdf_a="1b")
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-1.4")
    assert root["/OutputIntents"]
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfaid:part>1</pdfaid:part>" in xmp
    assert "<pdfaid:conformance>B</pdfaid:conformance>" in xmp
    assert "/Info" not in reader.trailer
    descriptors = _font_descriptors(reader)
    assert descriptors
    for descriptor in descriptors:
        assert descriptor["/CIDSet"].get_object().get_data()


def _font_descriptors(reader):
    descriptors = []
    for page in reader.pages:
        resources = page.get("/Resources")
        resources = resources.get_object() if resources is not None else None
        fonts = resources.get("/Font") if resources is not None else None
        fonts = fonts.get_object() if fonts is not None else None
        for font in (fonts or {}).values():
            descendants = font.get_object().get("/DescendantFonts")
            if not descendants:
                continue
            descriptor = descendants[0].get_object()["/FontDescriptor"]
            descriptors.append(descriptor.get_object())
    return descriptors


def test_cid_set_bytes_and_width_cids():
    from pypdf.generic import ArrayObject, NumberObject

    from isis_report_lib.pdf_processing.compliance import _cid_set_bytes, _width_cids

    assert _cid_set_bytes(set()) == b"\x00"
    assert _cid_set_bytes({0}) == b"\x80"
    assert _cid_set_bytes({8}) == b"\x00\x80"
    assert _cid_set_bytes({0, 9}) == b"\x80\x40"
    widths = ArrayObject([NumberObject(1), ArrayObject([NumberObject(0), NumberObject(0)]), NumberObject(5), NumberObject(7)])
    assert _width_cids(widths) == {1, 2, 5, 6, 7}
    assert _width_cids(ArrayObject([NumberObject(1)])) == set()
    assert _width_cids(ArrayObject([NumberObject(1), ArrayObject([NumberObject(0)]), "x"])) == {1}


def test_apply_pdf_metadata_rejects_pdfa1b_conflicts():
    fixture = FIXTURE.read_bytes()
    with pytest.raises(ValueError, match="embedded files"):
        apply_pdf_metadata(fixture, pdf_a="1b", attachments=[{"name": "a", "data": b"x"}])
    with pytest.raises(ValueError, match="PDF/UA-1"):
        apply_pdf_metadata(fixture, pdf_a="1b", pdf_ua=True)


def test_apply_pdf_metadata_pdfa4f_header_xmp_and_attachment():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Archive", "language": "en-US"},
        pdf_a="4f",
        attachments=[{"name": "data.xml", "data": b"<x/>", "mime_type": "application/xml"}],
    )
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-2.0")
    assert root["/OutputIntents"]
    assert reader.attachments["data.xml"] == [b"<x/>"]
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfaid:part>4</pdfaid:part>" in xmp
    assert "<pdfaid:conformance>F</pdfaid:conformance>" in xmp
    assert "<pdfaid:rev>2020</pdfaid:rev>" in xmp
    assert "/Info" not in reader.trailer


@pytest.mark.parametrize(("pdf_a", "conformance"), [("4", None), ("4e", "E")])
def test_apply_pdf_metadata_pdfa4_variants_header_and_xmp(pdf_a, conformance):
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "Archive", "language": "en-US"}, pdf_a=pdf_a)
    reader = _reader(pdf)
    root = reader.trailer["/Root"]
    assert pdf.startswith(b"%PDF-2.0")
    assert root["/OutputIntents"]
    xmp = root["/Metadata"].get_object().get_data().decode("utf-8")
    assert "<pdfaid:part>4</pdfaid:part>" in xmp
    assert "<pdfaid:rev>2020</pdfaid:rev>" in xmp
    if conformance is None:
        assert "pdfaid:conformance" not in xmp
    else:
        assert f"<pdfaid:conformance>{conformance}</pdfaid:conformance>" in xmp
    assert "/Info" not in reader.trailer


def test_apply_pdf_metadata_pdfa4e_allows_attachments():
    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "Engineering", "language": "en-US"},
        pdf_a="4e",
        attachments=[{"name": "data.xml", "data": b"<x/>", "mime_type": "application/xml"}],
    )
    assert _reader(pdf).attachments["data.xml"] == [b"<x/>"]


def test_apply_pdf_metadata_pdfa4_rejects_arbitrary_attachments():
    with pytest.raises(ValueError, match="PDF/A-compliant embedded files"):
        apply_pdf_metadata(
            FIXTURE.read_bytes(),
            {"title": "Archive"},
            pdf_a="4",
            attachments=[{"name": "data.xml", "data": b"<x/>"}],
        )


def test_apply_pdf_metadata_pdfa4f_requires_attachment():
    with pytest.raises(ValueError, match="requires at least one embedded file"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, pdf_a="4f")


@pytest.mark.parametrize("pdf_a", ["4", "4e", "4f"])
def test_apply_pdf_metadata_pdfa4_rejects_pdf_ua(pdf_a):
    attachments = [{"name": "a.xml", "data": b"<x/>"}] if pdf_a == "4f" else None
    with pytest.raises(ValueError, match="PDF/UA-1"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, pdf_a=pdf_a, pdf_ua=True, attachments=attachments)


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
    assert embedded["/F"] == "data.csv"
    assert embedded["/UF"] == "data.csv"
    assert embedded["/Desc"] == "Source"
    assert embedded["/AFRelationship"] == "/Data"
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
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, pdf_a="4a")


def test_apply_pdf_metadata_encrypts_aes256_and_permissions():
    from pypdf.constants import UserAccessPermissions

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"user_password": "user", "owner_password": "owner", "permissions": {"copy": False}},
    )
    reader = _reader(pdf)
    assert pdf.startswith(b"%PDF-1.7")
    assert reader.is_encrypted
    encrypt = reader.trailer["/Encrypt"]
    assert encrypt["/V"] == 5
    assert encrypt["/R"] == 6
    assert encrypt["/Length"] == 256
    assert encrypt["/CF"]["/StdCF"]["/CFM"] == "/AESV3"
    assert reader.decrypt("user") == 1
    assert not (reader.user_access_permissions & UserAccessPermissions.EXTRACT)
    assert reader.user_access_permissions & UserAccessPermissions.PRINT
    assert _reader(pdf).decrypt("owner") == 2


def test_apply_pdf_metadata_encryption_defaults_owner_to_user():
    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), encryption={"user_password": "secret"})
    assert _reader(pdf).decrypt("secret") == 2
    assert not _reader(pdf).decrypt("")


def test_apply_pdf_metadata_encryption_without_user_password():
    from pypdf.constants import UserAccessPermissions

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"owner_password": "owner", "permissions": {"print": False}},
    )
    reader = _reader(pdf)
    assert reader.decrypt("") == 1
    assert not (reader.user_access_permissions & UserAccessPermissions.PRINT)


def test_apply_pdf_metadata_encryption_disabling_print_disables_high_quality():
    from pypdf.constants import UserAccessPermissions

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"user_password": "u", "permissions": {"print": False, "print_high_quality": True}},
    )
    reader = _reader(pdf)
    assert reader.decrypt("u")
    assert not (reader.user_access_permissions & UserAccessPermissions.PRINT)
    assert not (reader.user_access_permissions & UserAccessPermissions.PRINT_TO_REPRESENTATION)


def test_encrypted_pdf_can_be_signed_and_verified():
    from isis_report_lib.signing import generate_hmac_key, sign_pdf, verify_pdf

    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), encryption={"user_password": "secret"})
    key = generate_hmac_key()
    signed = sign_pdf(pdf, key)
    assert verify_pdf(signed, key).valid
    assert _reader(signed).decrypt("secret")


def test_apply_pdf_metadata_rejects_encryption_conflicts():
    with pytest.raises(ValueError, match="cannot be combined"):
        apply_pdf_metadata(FIXTURE.read_bytes(), pdf_a="2b", encryption={"user_password": "u"})
    with pytest.raises(ValueError, match="cannot be combined"):
        apply_pdf_metadata(FIXTURE.read_bytes(), pdf_ua=True, encryption={"user_password": "u"})


@pytest.mark.parametrize(
    ("encryption", "message"),
    [
        ("nope", "must be an object"),
        ({}, "requires a user or owner password"),
        ({"user_password": 1}, "passwords must be strings"),
        ({"user_password": "a\x00b"}, "NUL"),
        ({"user_password": "x" * 129}, "limited to"),
        ({"user_password": "é" * 64}, "limited to"),
        ({"user_password": "u", "owner_password": ""}, "owner_password must not be empty"),
        ({"user_password": "u", "bad": 1}, "Unsupported"),
        ({"user_password": "u", "permissions": "print"}, "permissions must be an object"),
        ({"user_password": "u", "permissions": {"copy": 1}}, "must be booleans"),
        ({"user_password": "u", "permissions": {"bad": True}}, "Unsupported PDF permission"),
    ],
)
def test_apply_pdf_metadata_rejects_invalid_encryption(encryption, message):
    with pytest.raises(ValueError, match=message):
        apply_pdf_metadata(FIXTURE.read_bytes(), encryption=encryption)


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
    import isis_report_lib.pdf_processing.attachments as metadata

    monkeypatch.setattr(metadata, "_MAX_ATTACHMENT_BYTES", 1)
    with pytest.raises(ValueError, match="exceed"):
        apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, attachments=[{"name": "a", "data": b"too large"}])


def test_font_is_embedded_branches():
    from pypdf.generic import DictionaryObject, NameObject

    from isis_report_lib.pdf_processing.fonts import _font_is_embedded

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


def test_list_and_extract_pdf_attachments():
    from isis_report_lib.pdf_metadata import extract_pdf_attachment, list_pdf_attachments

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "T"},
        attachments=[
            {"name": "data.csv", "data": b"a,b\n1,2\n", "mime_type": "text/csv", "description": "Source"},
            {"name": "other.bin", "data": b"\x00\x01"},
        ],
    )
    infos = list_pdf_attachments(pdf)
    assert [info.name for info in infos] == ["data.csv", "other.bin"]
    assert infos[0].mime_type == "text/csv"
    assert infos[0].description == "Source"
    assert infos[0].size == 8
    assert infos[1].mime_type == "application/octet-stream"
    assert extract_pdf_attachment(pdf, "data.csv") == b"a,b\n1,2\n"
    assert extract_pdf_attachment(pdf, "other.bin") == b"\x00\x01"


def test_list_and_extract_pdf_attachments_with_password():
    from isis_report_lib.pdf_metadata import extract_pdf_attachment, list_pdf_attachments

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"user_password": "secret", "owner_password": "owner"},
        attachments=[{"name": "data.csv", "data": b"a,b\n"}],
    )
    with pytest.raises(ValueError, match="encrypted; pass password"):
        list_pdf_attachments(pdf)
    assert list_pdf_attachments(pdf, password="owner")[0].name == "data.csv"  # noqa: S106
    assert extract_pdf_attachment(pdf, "data.csv", password="secret") == b"a,b\n"  # noqa: S106


def test_extract_pdf_attachment_missing_and_invalid_name():
    from isis_report_lib.pdf_metadata import extract_pdf_attachment

    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, attachments=[{"name": "a.txt", "data": b"x"}])
    with pytest.raises(ValueError, match="not found"):
        extract_pdf_attachment(pdf, "missing.txt")
    with pytest.raises(ValueError, match="non-empty"):
        extract_pdf_attachment(pdf, "")


def test_pdf_text_decodes_byte_strings():
    from isis_report_lib.pdf_processing.common import _pdf_text

    assert _pdf_text(b"\xfe\xff\x00c\x00a") == "ca"
    assert _pdf_text(b"\xff\xfe" + "café".encode("utf-16-le")) == "café"
    assert _pdf_text(b"plain") == "plain"
    assert _pdf_text("café") == "café"
    assert _pdf_text(42) == "42"


def test_attachment_limits_and_malformed_input(monkeypatch):
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

    import isis_report_lib.pdf_processing.attachments as metadata
    from isis_report_lib.pdf_metadata import list_pdf_attachments

    def write(names):
        writer = PdfWriter()
        writer.add_blank_page(width=10, height=10)
        writer.root_object[NameObject("/Names")] = DictionaryObject({NameObject("/EmbeddedFiles"): names})
        out = io.BytesIO()
        writer.write(out)
        return out.getvalue()

    with pytest.raises(ValueError, match="odd number"):
        list_pdf_attachments(write(DictionaryObject({NameObject("/Names"): ArrayObject([DictionaryObject({})])})))

    node = DictionaryObject({})
    for _ in range(40):
        node = DictionaryObject({NameObject("/Kids"): ArrayObject([node])})
    with pytest.raises(ValueError, match="too deep"):
        list_pdf_attachments(write(node))

    monkeypatch.setattr(metadata, "_PDF_ATTACHMENT_MAX_COUNT", 1)
    doubled = ArrayObject([NameObject("/a"), DictionaryObject({}), NameObject("/b"), DictionaryObject({})])
    with pytest.raises(ValueError, match="more than"):
        list_pdf_attachments(write(DictionaryObject({NameObject("/Names"): doubled})))
    monkeypatch.undo()

    with pytest.raises(ValueError, match="not a file specification"):
        list_pdf_attachments(write(DictionaryObject({NameObject("/Names"): ArrayObject([NameObject("/a"), NumberObject(1)])})))

    no_stream = DictionaryObject({NameObject("/Names"): ArrayObject([NameObject("/a"), DictionaryObject({})])})
    with pytest.raises(ValueError, match="no embedded file stream"):
        list_pdf_attachments(write(no_stream))


def test_attachment_size_limit(monkeypatch):
    import isis_report_lib.pdf_processing.attachments as metadata
    from isis_report_lib.pdf_metadata import extract_pdf_attachment, list_pdf_attachments

    pdf = apply_pdf_metadata(FIXTURE.read_bytes(), {"title": "T"}, attachments=[{"name": "a.txt", "data": b"too large"}])
    monkeypatch.setattr(metadata, "_MAX_ATTACHMENT_BYTES", 1)
    with pytest.raises(ValueError, match="exceeds"):
        list_pdf_attachments(pdf)
    with pytest.raises(ValueError, match="exceeds"):
        extract_pdf_attachment(pdf, "a.txt")


def test_decrypt_pdf_round_trip_with_user_and_owner_password():
    from isis_report_lib.pdf_metadata import decrypt_pdf

    encrypted = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"user_password": "secret", "owner_password": "owner"},
    )
    for password in ("secret", "owner"):
        reader = _reader(decrypt_pdf(encrypted, password))
        assert not reader.is_encrypted
        assert reader.metadata.title == _reader(FIXTURE.read_bytes()).metadata.title
        assert reader.pages


def test_decrypt_pdf_rejects_missing_and_wrong_password():
    from isis_report_lib.pdf_metadata import decrypt_pdf

    encrypted = apply_pdf_metadata(FIXTURE.read_bytes(), encryption={"user_password": "secret"})
    with pytest.raises(ValueError, match="Incorrect PDF password"):
        decrypt_pdf(encrypted)
    with pytest.raises(ValueError, match="Incorrect PDF password") as excinfo:
        decrypt_pdf(encrypted, "wrong-password")
    assert "wrong-password" not in str(excinfo.value)


def test_decrypt_pdf_opens_permission_only_documents_without_password():
    from isis_report_lib.pdf_metadata import decrypt_pdf

    encrypted = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"owner_password": "owner", "permissions": {"copy": False}},
    )
    assert not _reader(decrypt_pdf(encrypted)).is_encrypted


def test_decrypt_pdf_returns_unencrypted_input_unchanged():
    from isis_report_lib.pdf_metadata import decrypt_pdf

    pdf = FIXTURE.read_bytes()
    assert decrypt_pdf(pdf) == pdf


def test_decrypt_pdf_rejects_non_string_password():
    from isis_report_lib.pdf_metadata import decrypt_pdf

    encrypted = apply_pdf_metadata(FIXTURE.read_bytes(), encryption={"user_password": "secret"})
    with pytest.raises(ValueError, match="must be a string"):
        decrypt_pdf(encrypted, b"secret")  # type: ignore[arg-type]


def test_audit_pdf_fonts_reads_encrypted_pdfs_with_password():
    encrypted = apply_pdf_metadata(FIXTURE.read_bytes(), encryption={"user_password": "secret"})
    with pytest.raises(ValueError, match="encrypted; pass password"):
        audit_pdf_fonts(encrypted)
    assert audit_pdf_fonts(encrypted, password="secret") == audit_pdf_fonts(FIXTURE.read_bytes())  # noqa: S106


def test_audit_pdf_fonts_opens_permission_only_documents_without_password():
    encrypted = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"owner_password": "owner", "permissions": {"copy": False}},
    )
    assert audit_pdf_fonts(encrypted) == audit_pdf_fonts(FIXTURE.read_bytes())


def test_audit_pdf_fonts_rejects_wrong_password():
    encrypted = apply_pdf_metadata(FIXTURE.read_bytes(), encryption={"user_password": "secret"})
    with pytest.raises(ValueError, match="Incorrect PDF password"):
        audit_pdf_fonts(encrypted, password="wrong")  # noqa: S106


def test_inspect_pdf_security_unencrypted():
    from isis_report_lib.pdf_metadata import PdfSecurityInfo, inspect_pdf_security

    info = inspect_pdf_security(FIXTURE.read_bytes())
    assert info == PdfSecurityInfo()
    assert info.encryption is None


def test_inspect_pdf_security_encrypted():
    from isis_report_lib.pdf_metadata import inspect_pdf_security

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        encryption={"user_password": "secret", "owner_password": "owner", "permissions": {"copy": False, "print": True}},
    )
    with pytest.raises(ValueError, match="encrypted; pass password"):
        inspect_pdf_security(pdf)
    info = inspect_pdf_security(pdf, password="owner")  # noqa: S106
    assert info.encryption == "AES-256"
    assert info.version == 5
    assert info.revision == 6
    assert info.key_length == 256
    assert info.encrypt_metadata is True
    assert info.permissions["copy"] is False
    assert info.permissions["print"] is True


def test_encryption_algorithm_variants():
    from pypdf.generic import DictionaryObject, NameObject, NumberObject

    from isis_report_lib.pdf_processing.encryption import _encryption_algorithm

    assert _encryption_algorithm(DictionaryObject({NameObject("/V"): NumberObject(1)})) == "RC4-40"
    assert _encryption_algorithm(DictionaryObject({NameObject("/V"): NumberObject(2)})) == "RC4"
    filters = DictionaryObject({NameObject("/StdCF"): DictionaryObject({NameObject("/CFM"): NameObject("/AESV2")})})
    encrypt = DictionaryObject({NameObject("/V"): NumberObject(4), NameObject("/CF"): filters, NameObject("/StmF"): NameObject("/StdCF")})
    assert _encryption_algorithm(encrypt) == "AES-128"
    filters[NameObject("/StdCF")][NameObject("/CFM")] = NameObject("/V2")
    assert _encryption_algorithm(encrypt) == "RC4"
    filters[NameObject("/StdCF")][NameObject("/CFM")] = NameObject("/Other")
    assert _encryption_algorithm(encrypt) == "unknown"
    encrypt[NameObject("/StmF")] = NameObject("/Identity")
    assert _encryption_algorithm(encrypt) == "unknown"
    assert _encryption_algorithm(DictionaryObject({NameObject("/V"): NumberObject(9)})) == "unknown"


def test_inspect_pdf_security_rc4():
    from pypdf import PdfWriter

    from isis_report_lib.pdf_metadata import inspect_pdf_security

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("u", "o")
    buffer = io.BytesIO()
    writer.write(buffer)
    info = inspect_pdf_security(buffer.getvalue(), password="u")  # noqa: S106
    assert info.encryption == "RC4"
    assert info.version == 2
    assert info.permissions


def test_apply_pdf_metadata_reproducible():
    from isis_report_lib.pdf_processing.postprocess import _normalize_pdf_dates

    assert _normalize_pdf_dates(b"/CreationDate (D:20261216174042+00'00')") == b"/CreationDate (D:20000101000000Z)"
    assert _normalize_pdf_dates(b"/CreationDate (D\\07220261216174042\\05300\\04700\\047)") == b"/CreationDate (D:20000101000000Z)"
    assert (
        _normalize_pdf_dates(b"<xmp:CreateDate>2026-12-16T17:40:42Z</xmp:CreateDate>")
        == b"<xmp:CreateDate>2000-01-01T00:00:00Z</xmp:CreateDate>"
    )
    first = apply_pdf_metadata(FIXTURE.read_bytes(), pdf_a="2b", reproducible=True)
    second = apply_pdf_metadata(FIXTURE.read_bytes(), pdf_a="2b", reproducible=True)
    assert first == second
    assert _reader(first).trailer["/ID"] == _reader(second).trailer["/ID"]
    with pytest.raises(ValueError, match="not reproducible"):
        apply_pdf_metadata(FIXTURE.read_bytes(), reproducible=True, encryption={"user_password": "u"})


def test_attachment_relationship_round_trip():
    from isis_report_lib.pdf_metadata import list_pdf_attachments

    pdf = apply_pdf_metadata(
        FIXTURE.read_bytes(),
        {"title": "T"},
        attachments=[
            {"name": "source.xml", "data": b"<x/>", "relationship": "Source"},
            {"name": "schema.json", "data": b"{}", "relationship": "schema"},
        ],
    )
    infos = {info.name: info.relationship for info in list_pdf_attachments(pdf)}
    assert infos == {"source.xml": "Source", "schema.json": "Schema"}


@pytest.mark.parametrize("relationship", ["Banana", 1, None])
def test_attachment_invalid_relationship_rejected(relationship):
    with pytest.raises(ValueError, match="relationship must be one of"):
        apply_pdf_metadata(
            FIXTURE.read_bytes(),
            attachments=[{"name": "a.txt", "data": b"x", "relationship": relationship}],
        )


def test_pdfua2_wraps_link_inside_li():
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    root = writer.root_object
    struct_root = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/StructTreeRoot")}))

    def element(kind, parent):
        return writer._add_object(
            DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/StructElem"),
                    NameObject("/S"): NameObject(kind),
                    NameObject("/P"): parent,
                    NameObject("/K"): ArrayObject([]),
                }
            )
        )

    document = element("/Document", struct_root)
    list_ref = element("/L", document)
    item = element("/LI", list_ref)
    link = element("/Link", item)
    writer.get_object(list_ref)[NameObject("/K")] = ArrayObject([item])
    writer.get_object(item)[NameObject("/K")] = ArrayObject([link])
    writer.get_object(document)[NameObject("/K")] = ArrayObject([list_ref])
    writer.get_object(struct_root)[NameObject("/K")] = ArrayObject([document])
    root[NameObject("/StructTreeRoot")] = struct_root
    buffer = io.BytesIO()
    writer.write(buffer)

    pdf = apply_pdf_metadata(buffer.getvalue(), {"title": "T", "language": "en-US"}, pdf_ua2=True)
    struct_root_out = _reader(pdf).trailer["/Root"]["/StructTreeRoot"].get_object()
    document_out = _kids(struct_root_out)[0].get_object()
    list_out = _kids(document_out)[0].get_object()
    item_out = _kids(list_out)[0].get_object()
    kids = _kids(item_out)
    assert len(kids) == 1
    assert kids[0].get_object()["/S"] == "/LBody"


def _pdf_with_resources(entries):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    resources = DictionaryObject()
    for key, value in entries.items():
        resources[NameObject(key)] = value
    page[NameObject("/Resources")] = resources
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_pdfa1_rejects_transparency():
    from pypdf.generic import DictionaryObject, FloatObject, NameObject

    state = DictionaryObject({NameObject("/ca"): FloatObject(0.5)})
    pdf = _pdf_with_resources({"/ExtGState": DictionaryObject({NameObject("/GS1"): state})})
    with pytest.raises(ValueError, match="PDF/A-1 does not allow transparency"):
        apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b")


def test_pdfa1_rejects_soft_mask_and_blend_mode():
    from pypdf.generic import DictionaryObject, NameObject

    soft = DictionaryObject({NameObject("/SMask"): DictionaryObject()})
    pdf = _pdf_with_resources({"/ExtGState": DictionaryObject({NameObject("/GS1"): soft})})
    with pytest.raises(ValueError, match="soft masks"):
        apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b")
    blend = DictionaryObject({NameObject("/BM"): NameObject("/Multiply")})
    pdf = _pdf_with_resources({"/ExtGState": DictionaryObject({NameObject("/GS1"): blend})})
    with pytest.raises(ValueError, match="blend modes"):
        apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b")


def test_pdfa1_rejects_transparency_group():
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(width=10, height=10)
    page[NameObject("/Group")] = DictionaryObject({NameObject("/S"): NameObject("/Transparency")})
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(ValueError, match="transparency groups"):
        apply_pdf_metadata(buffer.getvalue(), pdf_a="1b")


def test_pdfa1_rejects_jpeg2000_and_soft_masked_images():
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    image = DecodedStreamObject()
    image.set_data(b"\x00\x00")
    image.update({NameObject("/Subtype"): NameObject("/Image"), NameObject("/Filter"): NameObject("/JPXDecode")})
    pdf = _pdf_with_resources({"/XObject": DictionaryObject({NameObject("/Im1"): image})})
    with pytest.raises(ValueError, match="JPEG 2000"):
        apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b")
    masked = DecodedStreamObject()
    masked.set_data(b"\x00\x00")
    masked.update({NameObject("/Subtype"): NameObject("/Image"), NameObject("/SMask"): DictionaryObject()})
    pdf = _pdf_with_resources({"/XObject": DictionaryObject({NameObject("/Im2"): masked})})
    with pytest.raises(ValueError, match="soft-masked images"):
        apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b")


def test_pdfa1_accepts_opaque_state():
    from pypdf.generic import DictionaryObject, FloatObject, NameObject

    state = DictionaryObject({NameObject("/ca"): FloatObject(1.0), NameObject("/BM"): NameObject("/Normal")})
    pdf = _pdf_with_resources({"/ExtGState": DictionaryObject({NameObject("/GS1"): state})})
    assert apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b").startswith(b"%PDF-1.4")


def test_pdfa1_filter_array_and_compatible_blend():
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject

    image = DecodedStreamObject()
    image.set_data(b"\x00\x00")
    image.update(
        {
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Filter"): ArrayObject([NameObject("/FlateDecode"), NameObject("/JPXDecode")]),
        }
    )
    pdf = _pdf_with_resources({"/XObject": DictionaryObject({NameObject("/Im1"): image})})
    with pytest.raises(ValueError, match="JPEG 2000"):
        apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b")
    state = DictionaryObject({NameObject("/BM"): NameObject("/Compatible"), NameObject("/ca"): FloatObject(1.0)})
    pdf = _pdf_with_resources({"/ExtGState": DictionaryObject({NameObject("/GS1"): state})})
    assert apply_pdf_metadata(pdf, {"title": "T"}, pdf_a="1b").startswith(b"%PDF-1.4")
