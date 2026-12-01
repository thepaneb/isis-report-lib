"""The PDF extra is optional: package import and non-PDF paths stay browser-free."""

import builtins
import subprocess
import sys
import types

import pytest

from isis_report_lib import pdf


def test_package_import_does_not_import_playwright():
    code = "import sys; import isis_report_lib; assert 'playwright' not in sys.modules"
    result = subprocess.run(  # noqa: S603 - fixed argv, local interpreter
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_import_async_playwright_returns_entrypoint(monkeypatch):
    fake_api = types.ModuleType("playwright.async_api")
    entrypoint = object()
    fake_api.async_playwright = entrypoint
    fake_parent = types.ModuleType("playwright")
    fake_parent.async_api = fake_api
    monkeypatch.setitem(sys.modules, "playwright", fake_parent)
    monkeypatch.setitem(sys.modules, "playwright.async_api", fake_api)
    assert pdf._import_async_playwright() is entrypoint


def test_missing_playwright_has_install_hint(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "playwright.async_api":
            raise ModuleNotFoundError("No module named 'playwright'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(ImportError, match=r"isis-report-lib\[pdf\]"):
        pdf._import_async_playwright()
