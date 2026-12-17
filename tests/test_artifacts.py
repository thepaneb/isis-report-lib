"""Tests for the artifact-marking pass (PDF/UA-2 8.2.2)."""

from isis_report_lib.pdf_processing.artifacts import mark_artifacts

TAGGED = b"/P <</MCID 0>> BDC\nBT (hi) Tj ET\nEMC"


def test_wraps_untagged_graphics():
    marked = mark_artifacts(b"q 0 0 10 10 re f Q\n" + TAGGED + b"\n0 0 m 5 5 l S")
    assert marked.startswith(b"\n/Artifact BMC\nq 0 0 10 10 re f Q\n")
    assert marked.count(b"/Artifact BMC") == 2
    assert marked.endswith(b"0 0 m 5 5 l S\nEMC\n")
    assert TAGGED in marked


def test_nothing_tagged_is_left_alone():
    data = b"q 0 0 10 10 re f Q"
    assert mark_artifacts(data) == data


def test_untagged_text_is_never_an_artifact():
    data = b"BT (hello) Tj ET\n" + TAGGED
    assert mark_artifacts(data) == data


def test_inline_image_is_preserved():
    image = b"BI /W 2 /H 2 /BPC 8 /CS /G ID \x00\x01\x02\x03 EI"
    marked = mark_artifacts(image + b"\n" + TAGGED)
    assert image in marked


def test_idempotent():
    data = b"q Q\n" + TAGGED + b"\nq Q"
    once = mark_artifacts(data)
    assert mark_artifacts(once) == once


def test_fixture_page_content_is_repaired():
    from pathlib import Path

    from isis_report_lib.pdf_metadata import apply_pdf_metadata

    fixture = Path(__file__).resolve().parents[1] / "docs" / "assets" / "gallery" / "board-pack.pdf"
    pdf = apply_pdf_metadata(fixture.read_bytes(), {"title": "T", "language": "en-US"}, pdf_ua2=True)
    import io

    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(pdf))
    assert b"/Artifact" in reader.pages[0].get_contents().get_data()


def test_scanner_handles_malformed_input():
    tagged = b"/P <</MCID 0>> BDC EMC"
    # A comment without a trailing newline is consumed to the end.
    assert mark_artifacts(b"q Q % trailing comment\n" + tagged)
    assert mark_artifacts(b"q Q % trailing comment")
    # An inline image without EI is treated as running to the end.
    assert mark_artifacts(b"BI ID \x00\x01\n" + tagged)
    # A false EI inside the image data does not end the image early.
    assert mark_artifacts(b"BI ID xEI\ny EI\n" + tagged)
    # A dictionary string containing >> does not close it early.
    marked = mark_artifacts(b"q Q\n/P << /X (a (b) \\c >> d) >> BDC EMC")
    assert marked.count(b"/Artifact BMC") == 1


def test_repair_skips_streams_without_tagged_content():
    import io

    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import DecodedStreamObject, NameObject

    from isis_report_lib.pdf_processing.artifacts import repair_untagged_content

    writer = PdfWriter()
    page = writer.add_blank_page(width=100, height=100)
    stream = DecodedStreamObject()
    stream.set_data(b"q 0 0 10 10 re f Q")
    page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = io.BytesIO()
    writer.write(buffer)

    reader = PdfReader(io.BytesIO(buffer.getvalue()))
    repair_untagged_content(reader)
    assert reader.pages[0].get_contents().get_data() == b"q 0 0 10 10 re f Q"
