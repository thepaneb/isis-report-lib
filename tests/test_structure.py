"""PDF structure tree inspection tests (roles, alt text and MCIDs)."""

import io
import json

import pytest

from isis_report_lib import inspect_pdf_structure, structure_text
from isis_report_lib.cli import main
from isis_report_lib.pdf_metadata import apply_pdf_metadata


def _structure_pdf() -> bytes:
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, TextStringObject

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    root = writer.root_object
    struct_root_ref = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/StructTreeRoot")}))

    def element(kind: str, parent, kids, extra=None):
        payload = {
            NameObject("/Type"): NameObject("/StructElem"),
            NameObject("/S"): NameObject(kind),
            NameObject("/P"): parent,
            NameObject("/K"): kids,
        }
        if extra:
            payload.update(extra)
        return writer._add_object(DictionaryObject(payload))

    document = element("/Document", struct_root_ref, ArrayObject([]))
    section = element("/Sect", document, ArrayObject([]))
    figure = element(
        "/Figure",
        section,
        NumberObject(1),
        {
            NameObject("/T"): TextStringObject("Figure 1"),
            NameObject("/Alt"): TextStringObject("A logo"),
            NameObject("/ActualText"): TextStringObject("Logo"),
        },
    )
    paragraph = element("/P", document, NumberObject(2))
    writer.get_object(section)[NameObject("/K")] = ArrayObject([NumberObject(0), figure])
    # The same indirect element twice exercises the visited-set cycle guard.
    writer.get_object(document)[NameObject("/K")] = ArrayObject([section, section, paragraph])
    writer.get_object(struct_root_ref)[NameObject("/K")] = ArrayObject([document])
    root[NameObject("/StructTreeRoot")] = struct_root_ref
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _untagged_pdf() -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_inspect_pdf_structure_roles_alt_and_mcids():
    tree = inspect_pdf_structure(_structure_pdf())
    assert len(tree) == 1
    document = tree[0]
    assert document["role"] == "Document"
    assert len(document["object"].split()) == 2 and document["object"].split()[0].isdigit()
    assert [child["role"] for child in document["children"]] == ["Sect", "P"]
    section, paragraph = document["children"]
    assert section["children"][0] == {"mcid": 0}
    figure = section["children"][1]
    assert figure["role"] == "Figure"
    assert figure["title"] == "Figure 1"
    assert figure["alt"] == "A logo"
    assert figure["actual_text"] == "Logo"
    assert figure["children"] == [{"mcid": 1}]
    assert paragraph["children"] == [{"mcid": 2}]
    assert structure_text(tree) == ('Document\n  Sect\n    MCID 0\n    Figure "Figure 1" alt="A logo"\n      MCID 1\n  P\n    MCID 2\n')
    assert structure_text(figure) == 'Figure "Figure 1" alt="A logo"\n  MCID 1\n'


def test_inspect_pdf_structure_untagged_and_encrypted():
    assert inspect_pdf_structure(_untagged_pdf()) == []
    assert structure_text([]) == ""
    secret = "secret"  # noqa: S105 - test fixture password
    wrong = "wrong"
    encrypted = apply_pdf_metadata(_structure_pdf(), {"title": "T"}, encryption={"user_password": secret})
    with pytest.raises(ValueError, match="encrypted"):
        inspect_pdf_structure(encrypted)
    with pytest.raises(ValueError, match="Incorrect PDF password"):
        inspect_pdf_structure(encrypted, password=wrong)
    assert inspect_pdf_structure(encrypted, password=secret)[0]["role"] == "Document"


def test_inspect_pdf_structure_depth_limit(monkeypatch):
    import isis_report_lib.pdf_processing.structure as structures

    monkeypatch.setattr(structures, "_MAX_STRUCTURE_DEPTH", 1)
    with pytest.raises(ValueError, match="nested too deeply"):
        inspect_pdf_structure(_structure_pdf())


def test_structure_command_text_json_and_errors(tmp_path, capsys, monkeypatch):
    path = tmp_path / "tagged.pdf"
    path.write_bytes(_structure_pdf())
    assert main(["structure", str(path)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Document\n  Sect\n") and 'Figure "Figure 1" alt="A logo"' in out
    assert main(["structure", str(path), "--json"]) == 0
    tree = json.loads(capsys.readouterr().out)
    assert tree[0]["role"] == "Document"
    assert tree[0]["children"][0]["children"][1]["alt"] == "A logo"

    empty = tmp_path / "empty.pdf"
    empty.write_bytes(_untagged_pdf())
    assert main(["structure", str(empty)]) == 0
    assert capsys.readouterr().out == ""
    assert main(["structure", str(empty), "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []

    assert main(["structure", str(tmp_path / "missing.pdf")]) == 2
    assert "not found" in capsys.readouterr().err
    assert main(["structure", str(tmp_path)]) == 2
    assert "Cannot read" in capsys.readouterr().err

    encrypted = tmp_path / "encrypted.pdf"
    encrypted.write_bytes(apply_pdf_metadata(_structure_pdf(), {"title": "T"}, encryption={"user_password": "secret"}))
    assert main(["structure", str(encrypted)]) == 2
    assert "encrypted" in capsys.readouterr().err
    assert main(["structure", str(encrypted), "--password-env", "UNSET_PDF_PASSWORD"]) == 2
    assert "is not set" in capsys.readouterr().err
    monkeypatch.setenv("PDF_PASSWORD", "secret")
    assert main(["structure", str(encrypted), "--password-env", "PDF_PASSWORD"]) == 0
    assert "Document" in capsys.readouterr().out

    import isis_report_lib.pdf_processing.structure as structures

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(structures, "inspect_pdf_structure", boom)
    assert main(["structure", str(path)]) == 1
    assert "failed to inspect the PDF structure: boom" in capsys.readouterr().err
