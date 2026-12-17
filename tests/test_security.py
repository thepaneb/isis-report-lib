"""Security regression tests: XSS escaping, SSRF stripping, formula guard, fail-closed verify."""

import asyncio
import io
import logging
from typing import Any

import pytest

from isis_report_lib import generate_csv, generate_xlsx, render_html
from isis_report_lib import pdf as pool
from isis_report_lib.service import TabularReportService, prepare_report


def test_html_escapes_untrusted_data():
    html = render_html({"meta": {"title": "T"}, "data": [{"a": "<script>alert(1)</script><img src=x onerror=alert(2)>"}]})
    assert "<script>alert(1)</script>" not in html
    assert "<img src=x" not in html
    assert "&lt;script&gt;" in html and "&lt;img" in html


def test_html_escapes_meta_and_marks():
    html = render_html(
        {
            "meta": {"title": "<b>T</b>", "accent_color": 'red" onmouseover="alert(1)'},
            "layout": {"a": {"label": "A<script>", "format_mask": "str"}},
            "data": [{"a": "x"}],
        }
    )
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_charts_and_sparklines_stay_raw_svg():
    html = render_html(
        {
            "meta": {"title": "T"},
            "sections": [
                {"type": "chart", "title": "C", "chart": {"kind": "bar", "labels": ["A"], "values": [1]}},
            ],
        }
    )
    assert "<svg" in html and "&lt;svg" not in html
    html2 = render_html(
        {
            "meta": {"title": "T"},
            "layout": {"t": {"label": "T", "format_mask": "sparkline"}},
            "data": [{"t": [3, 1, 2]}],
        }
    )
    assert "<polyline" in html2


def test_inline_css_strips_remote_stylesheets():
    from isis_report_lib.rendering import _inline_css

    doc = (
        "<html><head>"
        '<link rel="stylesheet" href="http://127.0.0.1:9/evil.css">'
        "<style>p{font-size:14px}</style></head><body><p>hi</p></body></html>"
    )
    out = _inline_css(doc)  # must not raise (no outbound fetch to unroutable port)
    assert "<link" not in out
    assert "font-size:14px" in out or "font-size: 14px" in out


def test_sandboxed_env_blocks_template_injection(tmp_path):
    import pytest

    from isis_report_lib import render_html

    tpl = tmp_path / "evil.jinja"
    tpl.write_text("{{ ().__class__.__bases__ }}|{{ [].__class__ }}|{{ meta.title }}", encoding="utf-8")
    with pytest.raises(ValueError, match="blocked constructs"):
        render_html({"meta": {"title": "T"}, "data": []}, template_dir=tmp_path, template_name="evil.jinja")


def test_csv_neutralizes_formulas_but_not_numbers():
    text = generate_csv(
        {
            "meta": {"title": "T"},
            "layout": {
                "a": {"label": "A"},
                "n": {"label": "N", "format_mask": "float"},
            },
            "data": [{"a": "=1+1", "n": -5}, {"a": "@SUM(A1)", "n": 3}],
        }
    )
    assert "'=1+1" in text and "'@SUM(A1)" in text
    assert "'-5" not in text  # numeric negatives stay numeric


def test_xlsx_stores_formulas_as_text():
    from openpyxl import load_workbook

    blob = generate_xlsx(
        {
            "meta": {"title": "T"},
            "layout": {"a": {"label": "A"}, "n": {"label": "N", "format_mask": "float"}},
            "data": [{"a": "=1+1", "n": -5}],
        }
    )
    ws = load_workbook(io.BytesIO(blob))["data"]
    assert ws["A3"].value == "'=1+1" and ws["A3"].data_type == "s"
    assert ws["B3"].value == -5.0 and ws["B3"].data_type == "n"


def test_verify_never_raises_on_malformed_input():
    from isis_report_lib.signing import generate_hmac_key, sign_pdf, verify_pdf

    secret = generate_hmac_key()
    pdf = b"%PDF-1.4\ntrailer\n%%EOF\n"
    signed = sign_pdf(pdf, secret)
    tampered = signed.replace(b'"sig":"', b'"sig":123,"x":"')
    assert verify_pdf(tampered, secret).valid is False
    info = verify_pdf(signed, "not-bytes")
    assert info.valid is False  # wrong key type must not raise


def test_deep_inputs_fail_closed(monkeypatch):
    import json as json_module

    from isis_report_lib.inputs import from_json

    def boom(*args, **kwargs):
        raise RecursionError("boom")

    monkeypatch.setattr(json_module, "load", boom)
    with pytest.raises(ValueError, match="nested too deeply"):
        from_json(io.StringIO("[1]"))
    from isis_report_lib.inputs import from_csv

    with pytest.raises(ValueError, match="single character"):
        from_csv(io.StringIO("a,b\n1,2"), delimiter=";;")
    node = cur = {}
    for _ in range(2000):
        cur["g"] = {}
        cur = cur["g"]
    cur["x"] = {"label": "X"}
    with pytest.raises(ValueError, match="nested too deeply"):
        render_html({"meta": {"title": "T"}, "layout": node, "data": []})


class FakePage:
    def __init__(self, name):
        self.name = name
        self.routes: list[tuple[str, Any]] = []

    async def route(self, pattern, handler):
        self.routes.append((pattern, handler))


class FakeContext:
    def __init__(self):
        self.closed = False
        self.pages = 0

    async def new_page(self):
        self.pages += 1
        return FakePage(f"page-{self.pages}")

    async def close(self):
        self.closed = True


class FakeBrowserWithContext:
    def __init__(self):
        self.connected = True
        self.closed = False
        self.context_kwargs = None
        self.context = FakeContext()

    def is_connected(self):
        return True

    async def new_context(self, **kwargs):
        self.context_kwargs = kwargs
        return self.context

    async def close(self):
        self.closed = True


def test_new_page_uses_js_disabled_context(monkeypatch):
    async def run():
        browser = FakeBrowserWithContext()
        monkeypatch.setattr(pool, "_browser", browser)
        monkeypatch.setattr(pool, "_owner_loop", asyncio.get_running_loop())
        monkeypatch.setattr(pool, "_context", browser.context)
        page = await pool.new_page()
        assert page.name == "page-1"
        return browser, page

    browser, page = asyncio.run(run())
    assert browser.context.pages == 1
    assert len(page.routes) == 1 and page.routes[0][0] == "**/*"


def test_reset_closes_context(monkeypatch):
    async def run():
        browser = FakeBrowserWithContext()
        monkeypatch.setattr(pool, "_browser", browser)
        monkeypatch.setattr(pool, "_context", browser.context)
        monkeypatch.setattr(pool, "_owner_loop", asyncio.get_running_loop())
        await pool._reset_unlocked()
        return browser

    browser = asyncio.run(run())
    assert browser.context.closed is True
    assert browser.closed is True
    assert pool._context is None


def test_key_file_world_readable_warns(tmp_path, capsys):
    import os

    if os.name != "posix":
        pytest.skip("POSIX-only permission check")
    from isis_report_lib.cli import _read_key_file

    secret = tmp_path / "secret.key"
    secret.write_bytes(b"x" * 32)
    secret.chmod(0o644)
    assert _read_key_file(secret) == b"x" * 32
    _, err = capsys.readouterr()
    assert "chmod 600" in err
    secret.chmod(0o600)
    assert _read_key_file(secret) == b"x" * 32
    _, err = capsys.readouterr()
    assert "chmod 600" not in err


def test_key_file_strict_permissions(tmp_path):
    import os

    if os.name != "posix":
        pytest.skip("POSIX-only permission check")
    from isis_report_lib.cli import _read_key_file

    secret = tmp_path / "secret.key"
    secret.write_bytes(b"x" * 32)
    secret.chmod(0o644)
    with pytest.raises(ValueError, match="readable by group/others"):
        _read_key_file(secret, require_permissions=True)
    secret.chmod(0o600)
    assert _read_key_file(secret, require_permissions=True) == b"x" * 32


SENTINEL = "REDACT-ME-4f6b2c9d"
PNG_1X1 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="

REDACTION_CASES = [
    ("source-note", {"meta": {"title": "T", "source_note": {"secret": SENTINEL}}, "data": []}),
    (
        "table-data",
        {"meta": {"title": "T"}, "sections": [{"type": "table", "data": SENTINEL, "layout": {"a": {"label": "A"}}}]},
    ),
    ("kpi-item", {"meta": {"title": "T"}, "sections": [{"type": "kpi", "items": [{"secret": SENTINEL}]}]}),
    (
        "image-alt",
        {"meta": {"title": "T"}, "sections": [{"type": "image", "src": PNG_1X1, "alt": {"secret": SENTINEL}}]},
    ),
    ("watermark", {"meta": {"title": "T", "watermark": {"text": {"secret": SENTINEL}}}, "data": []}),
    ("logo-base64", {"meta": {"title": "T", "logo": "data:image/png;base64," + SENTINEL}, "data": []}),
    (
        "chart-values",
        {
            "meta": {"title": "T"},
            "sections": [{"type": "chart", "chart": {"kind": "bar", "labels": ["A"], "values": [SENTINEL]}}],
        },
    ),
    (
        "crosstab-empty",
        {
            "meta": {"title": "T"},
            "sections": [
                {
                    "type": "crosstab",
                    "rows": "r",
                    "columns": "c",
                    "measure": "v",
                    "function": "sum",
                    "empty_text": {"secret": SENTINEL},
                    "data": [{"r": "x", "c": "y", "v": 1}],
                }
            ],
        },
    ),
    (
        "footnote",
        {
            "meta": {"title": "T"},
            "layout": {"a": {"label": "A", "format_mask": "str", "footnote": {"text": {"secret": SENTINEL}}}},
            "data": [{"a": "x"}],
        },
    ),
    (
        "group-value",
        {
            "meta": {"title": "T"},
            "layout": {
                "group": {
                    "field": {"label": "F", "format_mask": "str"},
                    "details": {"sub": {"label": "S", "format_mask": "str"}},
                }
            },
            "data": [{"group": {"secret": SENTINEL}}],
        },
    ),
]


@pytest.mark.parametrize(("label", "payload"), REDACTION_CASES)
def test_errors_do_not_include_payload_values(label: str, payload: dict[str, Any]) -> None:
    """Malformed payloads must name the field/contract, not echo the value."""
    with pytest.raises(ValueError) as exc:
        prepare_report(payload)
    message = str(exc.value)
    assert SENTINEL not in message, label
    assert SENTINEL not in repr(exc.value), label
    assert exc.value.__cause__ is None, label


def test_layout_record_error_does_not_include_value() -> None:
    from isis_report_lib.layout import build_report

    with pytest.raises(ValueError) as exc:
        build_report([SENTINEL], {"a": {"label": "A", "format_mask": "str"}})
    assert SENTINEL not in str(exc.value)


def test_service_logs_do_not_include_payload_values(caplog: pytest.LogCaptureFixture) -> None:
    service = TabularReportService()
    payload = {"meta": {"title": "T"}, "data": SENTINEL}
    with caplog.at_level(logging.ERROR, logger="isis_report_lib"):
        with pytest.raises(ValueError):
            asyncio.run(service.execute(payload))
    assert SENTINEL not in caplog.text


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("<p>Hello <b>world</b></p>", "<p>Hello <b>world</b></p>"),
        ("<script>alert(1)</script>ok", "ok"),
        ("<img src=x onerror=alert(1)>", ""),
        ('<a href="javascript:alert(1)">x</a>', "<a>x</a>"),
        ('<a href="https://example.com" onclick="x">y</a>', '<a href="https://example.com">y</a>'),
        ("<style>p{}</style>text", "text"),
        ("<p>a & b</p>", "<p>a &amp; b</p>"),
        ("<p><b>unclosed", "<p><b>unclosed</b></p>"),
        ("<svg><script>x</script></svg>keep", "keep"),
        ("<td colspan=2 title='t'>c</td>", '<td colspan="2" title="t">c</td>'),
        ("<iframe>hidden</iframe>after", "after"),
    ],
)
def test_sanitize_html(content, expected):
    from isis_report_lib.sanitize import sanitize_html

    assert str(sanitize_html(content)) == expected


def test_html_to_text():
    from isis_report_lib.sanitize import html_to_text

    assert html_to_text("<p>Hello <b>world</b></p>") == "Hello world"
    assert html_to_text("<script>x</script>ok") == "ok"
    with pytest.raises(ValueError):
        html_to_text(1)
