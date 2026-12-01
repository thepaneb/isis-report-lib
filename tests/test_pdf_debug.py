"""Opt-in PDF debug dump: directory validation, size caps and fake-browser artifacts."""

from pathlib import Path

import pytest

from isis_report_lib import api, pdf
from isis_report_lib.service import TabularReportService


def test_validate_debug_dir_creates_the_directory(tmp_path):
    target = tmp_path / "debug"
    assert pdf.validate_debug_dir(target) == target
    assert target.is_dir()


def test_validate_debug_dir_rejects_a_file(tmp_path):
    target = tmp_path / "artifact"
    target.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="not a directory"):
        pdf.validate_debug_dir(target)


def test_validate_debug_dir_rejects_empty():
    with pytest.raises(ValueError, match="non-empty"):
        pdf.validate_debug_dir("")


def test_validate_debug_dir_reports_mkdir_errors(tmp_path, monkeypatch):
    def fail_mkdir(*args, **kwargs):
        raise OSError("denied")

    monkeypatch.setattr(Path, "mkdir", fail_mkdir)
    with pytest.raises(ValueError, match="Cannot create"):
        pdf.validate_debug_dir(tmp_path / "debug")


def test_debug_size_limit(tmp_path, monkeypatch):
    target = tmp_path / "artifact"
    target.write_bytes(b"x" * 10)
    monkeypatch.setattr(pdf, "DEBUG_MAX_BYTES", 5)
    with pytest.raises(ValueError, match="exceeds"):
        pdf._check_debug_size(target, "PNG")


class _FakeTracing:
    def __init__(self, fail_stop_no_path: bool = False):
        self.fail_stop_no_path = fail_stop_no_path
        self.stopped = False

    async def start(self, **kwargs):
        pass

    async def stop(self, path=None):
        self.stopped = True
        if path is None and self.fail_stop_no_path:
            raise RuntimeError("trace stop failed")
        if path is not None:
            Path(path).write_bytes(b"PK\x03\x04debug-trace")


class _FakePage:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.html = ""

    def on(self, *args):
        pass

    async def route(self, *args):
        pass

    async def set_content(self, html, timeout=None):
        self.html = html

    async def screenshot(self, path, full_page=False):
        Path(path).write_bytes(b"\x89PNG\r\n\x1a\n")

    async def pdf(self, **kwargs):
        if self.fail:
            raise RuntimeError("pdf failed")
        return b"%PDF-debug"


class _FakeContext:
    def __init__(self, fail: bool = False, fail_close: bool = False, fail_trace_stop: bool = False):
        self.tracing = _FakeTracing(fail_trace_stop)
        self.page = _FakePage(fail)
        self.fail_close = fail_close
        self.closed = False

    async def new_page(self):
        return self.page

    async def close(self):
        if self.fail_close:
            raise RuntimeError("close failed")
        self.closed = True


class _FakeBrowser:
    def __init__(self, fail: bool = False, fail_close: bool = False, fail_trace_stop: bool = False):
        self.fail = fail
        self.fail_close = fail_close
        self.fail_trace_stop = fail_trace_stop
        self.contexts = []
        self.context_kwargs = None

    async def new_context(self, **kwargs):
        self.context_kwargs = kwargs
        context = _FakeContext(self.fail, self.fail_close, self.fail_trace_stop)
        self.contexts.append(context)
        return context


async def _noop_ensure_browser(headless: bool = True) -> None:
    pass


async def test_debug_dump_writes_artifacts_without_a_browser(tmp_path, monkeypatch):
    browser = _FakeBrowser()
    monkeypatch.setattr(pdf, "ensure_browser", _noop_ensure_browser)
    monkeypatch.setattr(pdf, "_browser", browser)
    debug = tmp_path / "debug"

    result = await pdf.get_pdf_from_html("<html><body>Pen</body></html>", debug_dir=debug)

    assert result == b"%PDF-debug"
    assert (debug / "report.html").read_text(encoding="utf-8") == "<html><body>Pen</body></html>"
    assert (debug / "report.png").read_bytes().startswith(b"\x89PNG")
    assert (debug / "trace.zip").read_bytes().startswith(b"PK")
    assert browser.context_kwargs == {"java_script_enabled": False, "service_workers": "block"}
    assert browser.contexts[0].closed is True
    assert not list(debug.glob(".isis-report-*"))


async def test_debug_dump_rejects_large_html(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf, "DEBUG_MAX_BYTES", 1)
    with pytest.raises(ValueError, match="HTML artifact exceeds"):
        await pdf.get_pdf_from_html("<html>", debug_dir=tmp_path / "debug")


async def test_debug_dump_requires_an_initialized_browser(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf, "ensure_browser", _noop_ensure_browser)
    monkeypatch.setattr(pdf, "_browser", None)
    with pytest.raises(RuntimeError, match="not initialized"):
        await pdf.get_pdf_from_html("<html>", debug_dir=tmp_path / "debug")


async def test_debug_dump_returns_pdf_if_context_close_fails(tmp_path, monkeypatch):
    browser = _FakeBrowser(fail_close=True)
    monkeypatch.setattr(pdf, "ensure_browser", _noop_ensure_browser)
    monkeypatch.setattr(pdf, "_browser", browser)
    debug = tmp_path / "debug"

    result = await pdf.get_pdf_from_html("<html><body>Pen</body></html>", debug_dir=debug)

    assert result == b"%PDF-debug"
    assert (debug / "report.html").exists()
    assert (debug / "report.png").exists()
    assert (debug / "trace.zip").exists()
    assert not list(debug.glob(".isis-report-*"))


async def test_debug_dump_cleans_up_on_failure(tmp_path, monkeypatch):
    browser = _FakeBrowser(fail=True)
    monkeypatch.setattr(pdf, "ensure_browser", _noop_ensure_browser)
    monkeypatch.setattr(pdf, "_browser", browser)
    debug = tmp_path / "debug"

    with pytest.raises(RuntimeError, match="pdf failed"):
        await pdf.get_pdf_from_html("<html><body>Pen</body></html>", debug_dir=debug)

    assert browser.contexts[0].closed is True
    assert not (debug / "report.html").exists()
    assert not (debug / "report.png").exists()
    assert not (debug / "trace.zip").exists()
    assert not list(debug.glob(".isis-report-*"))


async def test_debug_dump_cleans_up_if_trace_stop_fails(tmp_path, monkeypatch):
    browser = _FakeBrowser(fail=True, fail_trace_stop=True)
    monkeypatch.setattr(pdf, "ensure_browser", _noop_ensure_browser)
    monkeypatch.setattr(pdf, "_browser", browser)
    debug = tmp_path / "debug"

    with pytest.raises(RuntimeError, match="pdf failed"):
        await pdf.get_pdf_from_html("<html><body>Pen</body></html>", debug_dir=debug)

    assert browser.contexts[0].closed is True
    assert not (debug / "report.html").exists()
    assert not (debug / "report.png").exists()
    assert not (debug / "trace.zip").exists()
    assert not list(debug.glob(".isis-report-*"))


async def test_service_passes_debug_dir(monkeypatch):
    service = TabularReportService(debug_dir="out/debug")
    seen = {}

    async def fake_get_pdf(html, allowed_hosts=None, debug_dir=None, **kwargs):
        seen["debug_dir"] = debug_dir
        return b"%PDF-service"

    monkeypatch.setattr(service._pdf_module, "get_pdf_from_html", fake_get_pdf)
    assert await service._generate_pdf("<html></html>") == b"%PDF-service"
    assert seen["debug_dir"] == "out/debug"


async def test_api_passes_debug_dir(monkeypatch, tmp_path):
    seen = {}

    class FakeService:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        async def execute(self, payload):
            return b"%PDF-api"

    monkeypatch.setattr(api, "TabularReportService", FakeService)
    debug = tmp_path / "debug"
    assert await api.agenerate_pdf({"meta": {}, "data": []}, debug_dir=debug) == b"%PDF-api"
    assert seen["debug_dir"] == debug
