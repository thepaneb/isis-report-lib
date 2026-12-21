"""Tests for the PDF migration comparison helper script (no browser)."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "compare_migration_pdfs.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("compare_migration_pdfs", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _blank_pdf(path: Path, pages: int = 1) -> None:
    from pypdf import PdfWriter

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=120, height=80)
    with path.open("wb") as handle:
        writer.write(handle)


def test_text_similarity_helpers():
    module = _load_script()
    assert module._text_similarity("same text", "same text") == 1.0
    assert module._text_similarity("", "") == 1.0
    assert module._text_similarity("old", "") == 0.0
    assert module._text_similarity("old report", "new report") < 1.0


def test_compare_migration_pdfs_without_visual_extras(tmp_path: Path, capsys, monkeypatch):
    pytest.importorskip("pypdf")
    module = _load_script()
    old = tmp_path / "old.pdf"
    new = tmp_path / "new.pdf"
    _blank_pdf(old, pages=1)
    _blank_pdf(new, pages=2)
    out = tmp_path / "out"
    report = tmp_path / "custom" / "report.md"
    monkeypatch.setattr(module, "_render_pages", lambda pdf, zoom: None)
    assert module.main([str(old), str(new), "--out", str(out), "--report", str(report)]) == 0
    stdout = capsys.readouterr().out
    assert "# PDF migration comparison" in stdout
    assert "Text similarity:** 1.000" in stdout
    assert "Visual comparison:** skipped" in stdout
    assert "| 2 | n/a | n/a |" in stdout
    assert (out / "migration-report.md").read_text(encoding="utf-8") == report.read_text(encoding="utf-8")
    assert "Mean pixel similarity:** n/a" in report.read_text(encoding="utf-8")


def test_compare_migration_pdfs_visual_images(tmp_path: Path, capsys, monkeypatch):
    pytest.importorskip("pypdf")
    Image = pytest.importorskip("PIL.Image")
    module = _load_script()
    old = tmp_path / "old.pdf"
    new = tmp_path / "new.pdf"
    _blank_pdf(old)
    _blank_pdf(new)
    first = Image.new("RGB", (20, 10), "white")
    second = Image.new("RGB", (20, 10), "white")
    monkeypatch.setattr(module, "_render_pages", lambda pdf, zoom: [first, second])
    out = tmp_path / "visual"
    assert module.main([str(old), str(new), "--out", str(out), "--zoom", "2"]) == 0
    report = (out / "migration-report.md").read_text(encoding="utf-8")
    assert "Mean pixel similarity:** 1.000" in report
    assert (out / "page-1-side-by-side.png").is_file()
    assert (out / "page-1-diff.png").is_file()
    assert "images and report:" in capsys.readouterr().out


def test_pixel_helpers_and_errors(tmp_path: Path, capsys):
    pytest.importorskip("pypdf")
    Image = pytest.importorskip("PIL.Image")
    module = _load_script()
    white = Image.new("RGB", (10, 10), "white")
    black = Image.new("RGB", (10, 10), "black")
    assert module._pixel_similarity(white, white) == 1.0
    assert module._pixel_similarity(white, black) == 0.0
    module._save_pair(1, white, black, tmp_path)
    assert (tmp_path / "page-1-side-by-side.png").is_file()
    assert (tmp_path / "page-1-diff.png").is_file()
    assert module.main([str(tmp_path / "missing.pdf"), str(tmp_path / "missing2.pdf")]) == 2
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    assert module.main([str(bad), str(bad)]) == 2
    valid = tmp_path / "valid.pdf"
    _blank_pdf(valid)
    assert module.main([str(valid), str(valid), "--zoom", "0"]) == 2
    assert "error:" in capsys.readouterr().err
