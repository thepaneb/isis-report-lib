"""CLI tests (real rendering; PDF generation mocked except one browser e2e)."""

import json
from pathlib import Path

import pytest

from isis_report_lib.cli import main

PAYLOAD = {
    "meta": {"title": "Order", "mode": "exact"},
    "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
    "data": [{"product": "Pen"}],
}

TOON = "meta:\n  title: Order\n  mode: exact\ndata[1]:\n  - product: Pen\n"


def _write(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return path


def test_version(capsys):
    from isis_report_lib import __version__

    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0
    out, _ = capsys.readouterr()
    assert out == f"isis-report {__version__}\n"


def test_render_toon_to_stdout(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    assert main(["render", str(src)]) == 0
    out, _ = capsys.readouterr()
    assert "Pen" in out and "<html" in out


def test_render_json_to_file(tmp_path):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.html"
    assert main(["render", str(src), "-o", str(dst)]) == 0
    assert "Pen" in dst.read_text(encoding="utf-8")


def test_generate_csv_input(tmp_path, capsys):
    src = _write(tmp_path, "in.csv", "product,total\nPen,10\n")
    dst = tmp_path / "out.csv"
    assert main(["generate", str(src), "-o", str(dst)]) == 0
    assert "Pen" in dst.read_text(encoding="utf-8")
    assert main(["render", str(src), "--input-format", "csv"]) == 0
    out, _ = capsys.readouterr()
    assert "Pen" in out


@pytest.mark.parametrize("command", ["generate", "render"])
@pytest.mark.parametrize(
    ("filename", "options"),
    [("in.md", []), ("in.markdown", []), ("in.txt", ["--input-format", "markdown"])],
)
def test_cli_markdown_input(tmp_path, command, filename, options):
    src = _write(
        tmp_path,
        filename,
        "# Sales\n\n| Product | Qty |\n| --- | ---: |\n| Pen | 2 |\n| Book | 1 |\n\n| Other | Value |\n| --- | --- |\n| Ignored | 9 |\n",
    )
    dst = tmp_path / "out.html"
    assert main([command, str(src), "-o", str(dst), *options]) == 0
    html = dst.read_text(encoding="utf-8")
    assert "<html" in html and "Pen" in html and "Book" in html
    assert "Ignored" not in html


def test_cli_markdown_missing_and_invalid(tmp_path, capsys):
    assert main(["render", str(tmp_path / "missing.md")]) == 2
    assert "not found" in capsys.readouterr().err
    plain = _write(tmp_path, "plain.md", "# Notes\n\nNo table here.\n")
    assert main(["render", str(plain)]) == 2
    assert "No Markdown table found" in capsys.readouterr().err


def test_cli_diff_and_batch_markdown_input(tmp_path, capsys):
    left = _write(tmp_path, "left.md", "| Name | Qty |\n| --- | ---: |\n| Pen | 1 |\n")
    right = _write(tmp_path, "right.md", "| Name | Qty |\n| --- | ---: |\n| Pen | 2 |\n")
    assert main(["diff", str(left), str(left), "--format", "csv"]) == 0
    assert capsys.readouterr().out.strip() == "identical"
    assert main(["diff", str(left), str(right), "--format", "csv"]) == 1
    assert "-Name,Qty" not in capsys.readouterr().out
    txt = _write(tmp_path, "data.txt", left.read_text(encoding="utf-8"))
    assert main(["diff", str(txt), str(right), "--format", "csv", "--input-format", "markdown"]) == 1
    capsys.readouterr()

    batch = tmp_path / "reports"
    batch.mkdir()
    (batch / "a.md").write_text(left.read_text(encoding="utf-8"), encoding="utf-8")
    (batch / "b.markdown").write_text(right.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "out"
    assert main(["generate", str(batch), "-o", str(out), "--format", "csv"]) == 0
    assert "Pen,1" in (out / "a.csv").read_text(encoding="utf-8")
    assert "Pen,2" in (out / "b.csv").read_text(encoding="utf-8")


def test_cmd_serve_accepts_markdown(tmp_path, monkeypatch):
    from isis_report_lib import cli

    src = _write(tmp_path, "table.md", "| Name | Qty |\n| --- | ---: |\n| Pen | 2 |\n")
    captured = {}

    class Server:
        server_address = ("127.0.0.1", 9999)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def factory(host, port, render, version=None):
        captured["render"] = render
        return Server()

    monkeypatch.setattr(cli, "_make_preview_server", factory)
    args = cli.build_parser().parse_args(["serve", str(src)])
    assert cli._cmd_serve(args) == 0
    assert b"Pen" in captured["render"]()


def test_validate_markdown_and_delimiter_options(tmp_path, capsys):
    project = tmp_path / "docs"
    project.mkdir()
    (project / "README.md").write_text("# Notes\n\nNo table here.\n", encoding="utf-8")
    table = project / "table.md"
    table.write_text("| Name | Qty |\n| --- | ---: |\n| Pen | 2 |\n", encoding="utf-8")
    assert main(["validate", str(project), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["checked"] == 1 and report["problems"] == []
    assert [entry["path"] for entry in report["summaries"]] == [str(table)]
    assert report["summaries"][0]["summary"]["tables"][0]["rows"] == 1
    plain = _write(tmp_path, "plain.md", "# Notes\n\nNo table here.\n")
    assert main(["validate", str(plain)]) == 1
    assert "No Markdown table found" in capsys.readouterr().err
    renamed = _write(tmp_path, "table.txt", table.read_text(encoding="utf-8"))
    assert main(["validate", str(renamed), "--input-format", "markdown", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["summaries"][0]["summary"]["title"] is None
    semicolon = _write(tmp_path, "semi.csv", "name;qty\nPen;2\n")
    assert main(["validate", str(semicolon), "--delimiter", ";", "--json"]) == 0
    errors = json.loads(capsys.readouterr().out)
    assert errors["summaries"][0]["summary"]["tables"][0]["columns"] == ["name", "qty"]


@pytest.mark.parametrize("command", ["generate", "render"])
@pytest.mark.parametrize(
    ("filename", "options"),
    [("in.jsonl", []), ("in.txt", ["--input-format", "jsonl"])],
)
def test_cli_jsonl_input(tmp_path, command, filename, options):
    src = _write(tmp_path, filename, '{"product": "Pencil"}\n\n{"product": "Notebook"}\n')
    dst = tmp_path / "out.html"
    assert main([command, str(src), "-o", str(dst), *options]) == 0
    html = dst.read_text(encoding="utf-8")
    assert "<html" in html
    assert "Pencil" in html and "Notebook" in html


@pytest.mark.parametrize("command", ["generate", "render"])
@pytest.mark.parametrize(
    ("invalid", "error"),
    [("{broken", "Malformed JSON on line 3"), ("[]", "JSON value on line 3 is not an object")],
)
def test_cli_jsonl_reports_invalid_line(tmp_path, capsys, command, invalid, error):
    src = _write(tmp_path, "in.jsonl", '{"product": "Pencil"}\n\n' + invalid + "\n")
    dst = tmp_path / "out.html"
    assert main([command, str(src), "-o", str(dst)]) == 2
    _, stderr = capsys.readouterr()
    assert error in stderr
    assert not dst.exists()


def test_schema_subcommand(tmp_path, capsys):
    assert main(["schema"]) == 0
    out, _ = capsys.readouterr()
    assert '"ReportPayload"' in out
    dst = tmp_path / "schema.json"
    assert main(["schema", "-o", str(dst)]) == 0
    assert "ReportPayload" in dst.read_text(encoding="utf-8")


def test_render_explicit_format_overrides_extension(tmp_path, capsys):
    src = _write(tmp_path, "in.txt", TOON)
    assert main(["render", str(src), "--input-format", "toon"]) == 0
    out, _ = capsys.readouterr()
    assert "Pen" in out


def test_render_unknown_extension_fails(tmp_path, capsys):
    src = _write(tmp_path, "in.txt", TOON)
    assert main(["render", str(src)]) == 2
    _, err = capsys.readouterr()
    assert "Cannot guess" in err


def test_render_missing_file_fails(capsys):
    assert main(["render", "nope.toon"]) == 2
    _, err = capsys.readouterr()
    assert "not found" in err


def test_render_invalid_json_fails(tmp_path, capsys):
    src = _write(tmp_path, "in.json", "{broken")
    assert main(["render", str(src)]) == 2
    _, err = capsys.readouterr()
    assert "Invalid JSON" in err


def test_generate_toon_mocked(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.toon", TOON)
    dst = tmp_path / "out.pdf"
    seen = {}

    def fake_generate(payload, *args, **kwargs):
        seen["payload"] = payload
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "-o", str(dst)]) == 0
    assert dst.read_bytes() == b"%PDF-mock"
    assert seen["payload"]["data"] == [{"product": "Pen"}]
    out, _ = capsys.readouterr()
    assert str(dst) in out


def test_generate_json_default_output_mocked(tmp_path, monkeypatch):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    seen = {}

    def fake_generate(payload, opts, *args, **kwargs):
        seen["payload"] = payload
        seen["opts"] = opts
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "--page-format", "Letter"]) == 0
    assert src.with_suffix(".pdf").read_bytes() == b"%PDF-mock"
    assert seen["payload"]["meta"]["title"] == "Order"
    assert seen["opts"] == {"format": "Letter"}


def test_generate_invalid_json_fails(tmp_path, capsys):
    src = _write(tmp_path, "in.json", "{broken")
    assert main(["generate", str(src)]) == 2
    _, err = capsys.readouterr()
    assert "Invalid JSON" in err


def test_render_propagates_failure_as_exit_1(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.toon", TOON)

    def boom(*args, **kwargs):
        raise RuntimeError("jinja exploded")

    monkeypatch.setattr(cli, "render_html", boom)
    assert main(["render", str(src)]) == 1
    _, err = capsys.readouterr()
    assert "jinja exploded" in err


def test_generate_propagates_failure_as_exit_1(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.toon", TOON)

    def boom(*args, **kwargs):
        raise RuntimeError("browser exploded")

    monkeypatch.setattr(cli, "generate_pdf", boom)
    assert main(["generate", str(src)]) == 1
    _, err = capsys.readouterr()
    assert "browser exploded" in err


def test_generate_pdf_without_extra_exits_2(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.pdf"

    def missing(*args, **kwargs):
        raise ImportError(
            'PDF generation requires Playwright. Install it with `pip install "isis-report-lib[pdf]"` '
            "and run `playwright install chromium`."
        )

    monkeypatch.setattr(cli, "generate_pdf", missing)
    assert main(["generate", str(src), "-o", str(dst)]) == 2
    _, err = capsys.readouterr()
    assert "isis-report-lib[pdf]" in err


def test_generate_debug_dir_requires_pdf(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    debug = tmp_path / "debug"
    assert main(["generate", str(src), "--format", "csv", "--debug-dir", str(debug)]) == 2
    _, err = capsys.readouterr()
    assert "--debug-dir" in err
    assert not debug.exists()


def test_generate_debug_dir_passed_to_pdf(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    debug = tmp_path / "debug"

    def fake_generate(payload, *args, **kwargs):
        assert kwargs["debug_dir"] == debug
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "-o", str(tmp_path / "out.pdf"), "--debug-dir", str(debug)]) == 0
    _, err = capsys.readouterr()
    assert "may contain report data" in err


def test_render_with_template_flags(tmp_path, capsys):
    tpl = tmp_path / "custom.jinja"
    tpl.write_text("<html><body>CUSTOM:{{ meta.title }}</body></html>", encoding="utf-8")
    src = _write(tmp_path, "in.toon", TOON)
    assert main(["render", str(src), "--template-dir", str(tmp_path), "--template-name", "custom.jinja"]) == 0
    out, _ = capsys.readouterr()
    assert "CUSTOM:Order" in out


def test_render_locale_override(tmp_path, capsys):
    # Without layout the value is still formatted via the inferred layout.
    src = _write(tmp_path, "in.toon", "meta:\n  title: T\n  mode: exact\ndata[1]:\n  - total: 4000\n")
    assert main(["render", str(src), "--locale", "en-US"]) == 0
    out, _ = capsys.readouterr()
    assert "4,000" in out
    # With layout the locale drives number grouping.
    float_payload = {
        "meta": {"title": "Order", "mode": "exact"},
        "layout": {"total": {"label": "Total", "format_mask": "float", "alignment": "right"}},
        "data": [{"total": 4000}],
    }
    src_json = _write(tmp_path, "in.json", json.dumps(float_payload))
    assert main(["render", str(src_json), "--locale", "en-US"]) == 0
    out, _ = capsys.readouterr()
    assert "4,000.00" in out


def test_generate_header_footer_flags_mocked(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    header = _write(tmp_path, "header.html", "<div>HEADER</div>")
    footer = _write(tmp_path, "footer.html", "<div>FOOTER</div>")
    src = _write(tmp_path, "in.toon", TOON)
    seen = {}

    def fake_generate(payload, opts, *args, **kwargs):
        seen["opts"] = opts
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "--header-template", str(header), "--footer-template", str(footer)]) == 0
    assert seen["opts"]["header_template"] == "<div>HEADER</div>"
    assert seen["opts"]["footer_template"] == "<div>FOOTER</div>"
    assert seen["opts"]["format"] == "A4"
    capsys.readouterr()


def test_generate_missing_header_file_fails(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    assert main(["generate", str(src), "--header-template", str(tmp_path / "nope.html")]) == 2
    _, err = capsys.readouterr()
    assert "Header template file not found" in err


def test_generate_missing_csv_input_fails(tmp_path, capsys):
    assert main(["generate", "nope.csv"]) == 2
    _, err = capsys.readouterr()
    assert "Input file not found" in err


def test_generate_text_format(tmp_path):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.txt"
    assert main(["generate", str(src), "-o", str(dst), "--format", "text"]) == 0
    text = dst.read_text(encoding="utf-8")
    assert "REPORT DATA" in text
    assert "Pen" in text
    assert "<html" not in text

    auto = tmp_path / "auto.txt"
    assert main(["generate", str(src), "-o", str(auto)]) == 0
    assert "Pen" in auto.read_text(encoding="utf-8")


def test_render_text_output(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    dst = tmp_path / "out.txt"
    assert main(["render", str(src), "-o", str(dst)]) == 0
    text = dst.read_text(encoding="utf-8")
    assert "REPORT DATA" in text
    assert "Pen" in text
    assert "<html" not in text

    assert main(["render", str(src), "--format", "text"]) == 0
    out, _ = capsys.readouterr()
    assert "REPORT DATA" in out
    assert "Pen" in out


def test_generate_explicit_format_flags(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    dst = tmp_path / "custom.out"
    assert main(["generate", str(src), "-o", str(dst), "--format", "xlsx"]) == 0
    assert dst.read_bytes()[:4] == b"PK\x03\x04"
    assert main(["generate", str(src), "--format", "csv"]) == 0
    assert src.with_suffix(".csv").read_text(encoding="utf-8").splitlines()[0] == "# Order"
    assert main(["generate", str(src), "--format", "html"]) == 0
    assert "<html" in src.with_suffix(".html").read_text(encoding="utf-8")
    assert main(["generate", str(src), "--format", "text"]) == 0
    assert "REPORT DATA" in src.with_suffix(".txt").read_text(encoding="utf-8")
    capsys.readouterr()


def test_generate_unknown_extension_fails(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    assert main(["generate", str(src), "-o", str(tmp_path / "out.zzz")]) == 2
    _, err = capsys.readouterr()
    assert "Cannot guess output format" in err


def test_read_text_file_oserror_becomes_value_error(tmp_path, monkeypatch, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    monkeypatch.setattr(Path, "read_text", lambda *a, **k: (_ for _ in ()).throw(OSError("disk gone")))
    assert main(["render", str(src)]) == 2
    _, err = capsys.readouterr()
    assert "Cannot read" in err


def test_render_cli_inline_css_flag(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    assert main(["render", str(src), "--inline-css"]) == 0
    out, _ = capsys.readouterr()
    assert 'style="' in out
    assert "<style" not in out


def test_generate_csv_bom_flag(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    dst = tmp_path / "out.csv"
    assert main(["generate", str(src), "-o", str(dst), "--format", "csv", "--bom"]) == 0
    assert dst.read_bytes().startswith(b"\xef\xbb\xbf# Order")
    capsys.readouterr()


def test_verify_warns_on_legacy_short_key(tmp_path, capsys):
    import hashlib
    import json

    from isis_report_lib.signing import MARKER, SIGNATURE_VERSION, _canonical, _sign_bytes

    pdf = b"%PDF-1.4\n%%EOF\n"
    short = b"legacy"
    body = {
        "v": SIGNATURE_VERSION,
        "alg": "hmac-sha256",
        "sha256": hashlib.sha256(pdf).hexdigest(),
        "issued_at": "2026-01-01T00:00:00+00:00",
    }
    body["sig"] = _sign_bytes(_canonical(body), short, "hmac-sha256")
    signed = tmp_path / "signed.pdf"
    signed.write_bytes(pdf + b"\n" + MARKER + json.dumps(body, separators=(",", ":")).encode() + b"\n")
    key = tmp_path / "legacy.key"
    key.write_bytes(short)

    assert main(["verify", str(signed), "--key-file", str(key)]) == 0
    out, err = capsys.readouterr()
    assert "VALID" in out
    assert "shorter than 32" in err


def test_limits_from_args_defaults_and_unlimited():
    import argparse

    from isis_report_lib.cli import _limits_from_args
    from isis_report_lib.service import DEFAULT_LIMITS

    args = argparse.Namespace(unlimited=False, max_rows=None, max_bytes=None)
    assert _limits_from_args(args) == dict(DEFAULT_LIMITS)
    args = argparse.Namespace(unlimited=False, max_rows=10, max_bytes=None)
    limits = _limits_from_args(args)
    assert limits["max_rows"] == 10
    assert limits["max_bytes"] == DEFAULT_LIMITS["max_bytes"]
    args = argparse.Namespace(unlimited=True, max_rows=None, max_bytes=None)
    assert _limits_from_args(args) == {}
    args = argparse.Namespace(unlimited=True, max_rows=10, max_bytes=None)
    with pytest.raises(ValueError, match="cannot be combined"):
        _limits_from_args(args)


def test_generate_enforces_max_rows_flag(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    assert main(["generate", str(src), "--max-rows", "0"]) == 2
    _, err = capsys.readouterr()
    assert "max_rows" in err
    assert main(["generate", str(src), "--max-rows", "1", "--format", "csv"]) == 0
    capsys.readouterr()


def test_generate_max_bytes_flag(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    assert main(["generate", str(src), "--max-bytes", "1", "--format", "csv"]) == 2
    _, err = capsys.readouterr()
    assert "max_bytes" in err


def test_generate_allowed_hosts_flag_mocked(tmp_path, monkeypatch):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.toon", TOON)
    seen = {}

    def fake_generate(payload, *args, **kwargs):
        seen.update(kwargs)
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "--allowed-hosts", "a.example", "--allowed-hosts", "b.example"]) == 0
    assert seen["allowed_hosts"] == ["a.example", "b.example"]


@pytest.mark.browser
def test_generate_e2e_real_pdf(tmp_path):
    from isis_report_lib.pdf import close_browser

    src = _write(tmp_path, "in.toon", TOON)
    dst = tmp_path / "out.pdf"
    try:
        assert main(["generate", str(src), "-o", str(dst)]) == 0
        assert dst.read_bytes().startswith(b"%PDF")
    finally:
        import asyncio

        asyncio.run(close_browser())


def _attached_pdf(tmp_path, encryption=None):
    from isis_report_lib.pdf_metadata import apply_pdf_metadata

    fixture = Path(__file__).resolve().parents[1] / "docs" / "assets" / "gallery" / "board-pack.pdf"
    pdf = apply_pdf_metadata(
        fixture.read_bytes(),
        {"title": "Attached"},
        attachments=[{"name": "data.csv", "data": b"a,b\n", "mime_type": "text/csv", "description": "Source"}],
        encryption=encryption,
    )
    path = tmp_path / "attached.pdf"
    path.write_bytes(pdf)
    return path


def test_cli_inspect_lists_and_json(tmp_path, capsys):
    path = _attached_pdf(tmp_path)
    assert main(["inspect", str(path)]) == 0
    out, _ = capsys.readouterr()
    assert "Attachments (1)" in out
    assert "data.csv" in out and "text/csv" in out

    assert main(["inspect", str(path), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["encrypted"] is False
    assert report["attachments"][0]["name"] == "data.csv"
    assert report["attachments"][0]["size"] == 4


def test_cli_inspect_extracts_attachment(tmp_path, capsys):
    path = _attached_pdf(tmp_path)
    output = tmp_path / "data.csv"
    assert main(["inspect", str(path), "--extract", "data.csv", "-o", str(output)]) == 0
    assert output.read_bytes() == b"a,b\n"
    assert str(output) in capsys.readouterr().out


def test_cli_inspect_password_from_env(tmp_path, monkeypatch, capsys):
    path = _attached_pdf(tmp_path, encryption={"user_password": "secret"})
    assert main(["inspect", str(path)]) == 2
    assert "encrypted" in capsys.readouterr().err
    monkeypatch.setenv("PDF_PASSWORD", "secret")
    assert main(["inspect", str(path), "--password-env", "PDF_PASSWORD"]) == 0
    assert "data.csv" in capsys.readouterr().out


def test_cli_inspect_errors(tmp_path, capsys):
    assert main(["inspect", str(tmp_path / "missing.pdf")]) == 2
    path = _attached_pdf(tmp_path)
    assert main(["inspect", str(path), "--extract", "data.csv"]) == 2
    assert "requires -o" in capsys.readouterr().err
    assert main(["inspect", str(path), "--password-env", "UNSET_PDF_PASSWORD"]) == 2
    assert "is not set" in capsys.readouterr().err


def test_human_size():
    from isis_report_lib.cli import _human_size

    assert _human_size(10) == "10 B"
    assert _human_size(2048) == "2.0 KiB"
    assert _human_size(3 * 1024 * 1024) == "3.0 MiB"


def test_cli_inspect_handles_read_and_unexpected_errors(tmp_path, monkeypatch, capsys):
    import isis_report_lib.pdf_processing.common as metadata

    assert main(["inspect", str(tmp_path)]) == 2
    assert "Cannot read" in capsys.readouterr().err
    path = _attached_pdf(tmp_path)

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(metadata, "_open_pdf_reader", boom)
    assert main(["inspect", str(path)]) == 1
    assert "failed to inspect" in capsys.readouterr().err


def test_cli_inspect_reports_security(tmp_path, monkeypatch, capsys):
    path = _attached_pdf(tmp_path, encryption={"user_password": "secret", "permissions": {"copy": False}})
    monkeypatch.setenv("PDF_PASSWORD", "secret")
    assert main(["inspect", str(path), "--password-env", "PDF_PASSWORD"]) == 0
    out = capsys.readouterr().out
    assert "Encryption: AES-256" in out
    assert "copy" in out
    assert main(["inspect", str(path), "--password-env", "PDF_PASSWORD", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["security"]["encryption"] == "AES-256"
    assert report["security"]["permissions"]["copy"] is False


def test_generate_markdown_output(tmp_path):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.md"
    assert main(["generate", str(src), "-o", str(dst)]) == 0
    text = dst.read_text(encoding="utf-8")
    assert text.startswith("# Order")
    assert "| Product |" in text


def test_generate_markdown_from_toon(tmp_path):
    from isis_report_lib import generate_markdown_from_toon

    assert generate_markdown_from_toon(TOON).startswith("# Order")


def test_generate_json_output(tmp_path):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.json"
    assert main(["generate", str(src), "-o", str(dst)]) == 0
    document = json.loads(dst.read_text(encoding="utf-8"))
    assert document["tables"]
    assert document["tables"][0]["columns"][0]["label"] == "Product"


def test_generate_parquet_output(tmp_path):
    pytest.importorskip("pyarrow")
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.parquet"
    assert main(["generate", str(src), "-o", str(dst)]) == 0
    assert dst.read_bytes().startswith(b"PAR1")


def test_generate_refuses_to_overwrite_the_input(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    assert main(["generate", str(src), "--format", "json"]) == 2
    assert "overwrite the input" in capsys.readouterr().err


def test_render_interactive_html(tmp_path, capsys):
    src = _write(tmp_path, "in.toon", TOON)
    dst = tmp_path / "out.html"
    assert main(["render", str(src), "-o", str(dst), "--interactive"]) == 0
    assert "Filter table rows" in dst.read_text(encoding="utf-8")


def test_generate_json_report(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.csv"
    assert main(["generate", str(src), "-o", str(dst), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result == {"output": str(dst), "format": "csv"}
    assert dst.exists()


def test_generate_json_error(tmp_path, capsys):
    assert main(["generate", str(tmp_path / "missing.json"), "--json"]) == 2
    error = json.loads(capsys.readouterr().err)
    assert "error" in error


def test_generate_json_unexpected_error(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "generate_pdf", boom)
    assert main(["generate", str(src), "-o", str(tmp_path / "out.pdf"), "--json"]) == 1
    assert json.loads(capsys.readouterr().err) == {"error": "boom"}


def test_generate_jsonl_output(tmp_path):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    dst = tmp_path / "out.jsonl"
    assert main(["generate", str(src), "-o", str(dst)]) == 0
    lines = [json.loads(line) for line in dst.read_text(encoding="utf-8").splitlines()]
    assert any("table" in line for line in lines)


def test_serve_preview_server():
    import http.client
    import threading

    from isis_report_lib.cli import _make_preview_server

    calls = []

    def render():
        calls.append(1)
        return b"<html>preview</html>"

    server = _make_preview_server("127.0.0.1", 0, render)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        connection.request("GET", "/")
        response = connection.getresponse()
        assert response.status == 200
        assert response.read() == b"<html>preview</html>"
        connection.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    assert calls


def test_cmd_serve_bind_error_and_stop(monkeypatch, capsys):
    from isis_report_lib import cli

    args = cli.build_parser().parse_args(["serve", "missing.toon"])

    def boom(*arguments, **keywords):
        raise OSError("address in use")

    monkeypatch.setattr(cli, "_make_preview_server", boom)
    assert cli._cmd_serve(args) == 2
    assert "cannot listen" in capsys.readouterr().err

    class Server:
        server_address = ("127.0.0.1", 9999)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    monkeypatch.setattr(cli, "_make_preview_server", lambda *arguments: Server())
    assert cli._cmd_serve(args) == 0
    assert "stopped" in capsys.readouterr().out


def test_cmd_serve_render_error(monkeypatch, tmp_path):
    from isis_report_lib import cli

    captured = {}

    class Server:
        server_address = ("127.0.0.1", 9999)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def factory(host, port, render, version=None):
        captured["render"] = render
        return Server()

    monkeypatch.setattr(cli, "_make_preview_server", factory)
    args = cli.build_parser().parse_args(["serve", str(tmp_path / "missing.toon")])
    assert cli._cmd_serve(args) == 0
    assert b"isis-report: error:" in captured["render"]()


def test_serve_version_endpoint():
    import http.client
    import threading

    from isis_report_lib.cli import _make_preview_server

    server = _make_preview_server("127.0.0.1", 0, lambda: b"<html>page</html>", lambda: 3)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        connection.request("GET", "/__version")
        assert connection.getresponse().read() == b"3"
        connection.request("GET", "/")
        assert connection.getresponse().read() == b"<html>page</html>"
        connection.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_version_counter_tracks_changes(tmp_path):
    import os

    from isis_report_lib.cli import _version_counter

    path = tmp_path / "input.json"
    path.write_text("{}", encoding="utf-8")
    counter = _version_counter(lambda: [path])
    assert counter() == 0
    assert counter() == 0
    stat = path.stat()
    os.utime(path, (stat.st_atime, stat.st_mtime + 5))
    assert counter() == 1
    assert counter() == 1


def test_cmd_serve_watch_injects_reload(monkeypatch, tmp_path):
    from isis_report_lib import cli

    captured = {}

    class Server:
        server_address = ("127.0.0.1", 9999)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def factory(host, port, render, version=None):
        captured["render"] = render
        captured["version"] = version
        return Server()

    monkeypatch.setattr(cli, "_make_preview_server", factory)
    source = tmp_path / "in.json"
    source.write_text(json.dumps({"meta": {"title": "T"}, "data": [{"v": 1}]}), encoding="utf-8")
    args = cli.build_parser().parse_args(["serve", str(source), "--watch"])
    assert cli._cmd_serve(args) == 0
    body = captured["render"]()
    assert b"/__version" in body
    assert captured["version"]() == 0


def test_init_scaffolds_a_project(tmp_path):
    import json

    from isis_report_lib import render_html

    target = tmp_path / "project"
    assert main(["init", str(target)]) == 0
    payload = json.loads((target / "payload.json").read_text(encoding="utf-8"))
    html = render_html(payload, template_dir=target / "templates", template_name="report.jinja")
    assert "Sales report" in html
    assert "Prepared by" in html
    assert (target / "README.md").exists()
    assert main(["init", str(target)]) == 2  # refuses to overwrite
    assert main(["init", str(target), "--force"]) == 0


def test_init_from_csv_infers_payload_and_samples(tmp_path, capsys):
    source = tmp_path / "sales_data.csv"
    source.write_text(
        "product,qty,total,active\nPen,2,12.5,true\nPencil,4,3.0,false\nNotebook,1,9.75,true\n",
        encoding="utf-8",
    )
    target = tmp_path / "project"
    assert main(["init", str(target), "--from", str(source), "--sample-rows", "2"]) == 0
    assert str(target / "payload.json") in capsys.readouterr().out
    payload = json.loads((target / "payload.json").read_text(encoding="utf-8"))
    assert payload["meta"] == {"title": "Sales Data", "locale": "pt-BR"}
    assert payload["layout"] == {
        "product": {"label": "Product", "format_mask": "str", "alignment": "left"},
        "qty": {"label": "Qty", "format_mask": "int", "alignment": "right"},
        "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
        "active": {"label": "Active", "format_mask": "bool", "alignment": "left"},
    }
    assert payload["data"] == [
        {"product": "Pen", "qty": 2, "total": 12.5, "active": True},
        {"product": "Pencil", "qty": 4, "total": 3.0, "active": False},
    ]
    readme = (target / "README.md").read_text(encoding="utf-8")
    assert "sales_data.csv" in readme and "2 of 3 rows included as a preview" in readme
    assert (target / "templates" / "report.jinja").exists()
    assert main(["validate", str(target / "payload.json"), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["summaries"][0]["summary"]["valid"] is True

    assert main(["init", str(target), "--from", str(source)]) == 2
    assert "already exists" in capsys.readouterr().err
    assert main(["init", str(target), "--from", str(source), "--force"]) == 0
    capsys.readouterr()

    semicolon = tmp_path / "semi.csv"
    semicolon.write_text("a;b\n1;2\n", encoding="utf-8")
    zero = tmp_path / "zero"
    assert main(["init", str(zero), "--from", str(semicolon), "--delimiter", ";", "--sample-rows", "0"]) == 0
    zero_payload = json.loads((zero / "payload.json").read_text(encoding="utf-8"))
    assert zero_payload["data"] == []
    assert zero_payload["layout"]["a"]["format_mask"] == "int"
    assert "layout inferred; no sample rows included" in (zero / "README.md").read_text(encoding="utf-8")

    bad = tmp_path / "data.txt"
    bad.write_text("a\n1\n", encoding="utf-8")
    assert main(["init", str(tmp_path / "unsupported"), "--from", str(bad)]) == 2
    assert "Unsupported --from extension" in capsys.readouterr().err
    assert main(["init", str(tmp_path / "missing"), "--from", str(tmp_path / "missing.csv")]) == 2
    assert "Data file not found" in capsys.readouterr().err
    empty = tmp_path / "empty.csv"
    empty.write_text("a,b\n", encoding="utf-8")
    assert main(["init", str(tmp_path / "empty"), "--from", str(empty)]) == 2
    assert "No data rows found" in capsys.readouterr().err
    assert main(["init", str(tmp_path / "negative"), "--from", str(semicolon), "--delimiter", ";", "--sample-rows", "-1"]) == 2
    assert "sample_rows" in capsys.readouterr().err


def test_init_from_excel_infers_payload_and_sheet(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from datetime import date

    workbook = openpyxl.Workbook()
    notes = workbook.active
    notes.title = "Notes"
    notes.append(["ignored"])
    sheet = workbook.create_sheet("Orders")
    sheet.append(["product", "qty", "total", "active", "when"])
    sheet.append(["Pen", 2, 12.5, True, date(2026, 1, 2)])
    sheet.append(["Pencil", 4, 3.0, False, date(2026, 2, 3)])
    source = tmp_path / "ledger.xlsx"
    workbook.save(source)
    target = tmp_path / "project"
    assert main(["init", str(target), "--from", str(source), "--sheet", "Orders", "--sample-rows", "1"]) == 0
    payload = json.loads((target / "payload.json").read_text(encoding="utf-8"))
    assert payload["meta"]["title"] == "Ledger"
    assert payload["layout"]["product"]["format_mask"] == "str"
    assert payload["layout"]["qty"]["format_mask"] == "int"
    assert payload["layout"]["total"]["format_mask"] == "float"
    assert payload["layout"]["active"]["format_mask"] == "bool"
    assert payload["layout"]["when"]["format_mask"] == "date"
    assert payload["layout"]["when"]["alignment"] == "left"
    assert len(payload["data"]) == 1
    assert payload["data"][0]["product"] == "Pen"
    assert payload["data"][0]["when"].startswith("2026-01-02")
    assert "1 of 2 rows included as a preview" in (target / "README.md").read_text(encoding="utf-8")


def test_init_from_parquet_infers_payload(tmp_path):
    pytest.importorskip("pyarrow")
    import pyarrow as pa
    import pyarrow.parquet as pq

    rows = [{"customer": "ACME", "qty": 2, "active": True}, {"customer": "Beta", "qty": 4, "active": False}]
    source = tmp_path / "orders.parquet"
    pq.write_table(pa.Table.from_pylist(rows), source)
    target = tmp_path / "project"
    assert main(["init", str(target), "--from", str(source)]) == 0
    payload = json.loads((target / "payload.json").read_text(encoding="utf-8"))
    assert payload["meta"]["title"] == "Orders"
    assert payload["layout"]["customer"]["format_mask"] == "str"
    assert payload["layout"]["qty"]["format_mask"] == "int"
    assert payload["layout"]["active"]["format_mask"] == "bool"
    assert len(payload["data"]) == 2


def test_init_from_json_and_jsonl_infers_payload(tmp_path, capsys):
    rows = [
        {"customer": "ACME", "qty": 2, "active": True},
        {"customer": "Beta", "qty": 4, "active": False},
    ]
    json_source = tmp_path / "orders.json"
    json_source.write_text(json.dumps(rows), encoding="utf-8")
    target = tmp_path / "json-project"
    assert main(["init", str(target), "--from", str(json_source), "--sample-rows", "1"]) == 0
    payload = json.loads((target / "payload.json").read_text(encoding="utf-8"))
    assert payload["meta"]["title"] == "Orders"
    assert payload["layout"]["customer"]["format_mask"] == "str"
    assert payload["layout"]["qty"]["format_mask"] == "int"
    assert payload["layout"]["active"]["format_mask"] == "bool"
    assert payload["data"] == [{"customer": "ACME", "qty": 2, "active": True}]
    assert "1 of 2 rows included as a preview" in (target / "README.md").read_text(encoding="utf-8")

    single = tmp_path / "one.json"
    single.write_text(json.dumps({"customer": "Solo", "qty": 1}), encoding="utf-8")
    single_target = tmp_path / "single"
    assert main(["init", str(single_target), "--from", str(single)]) == 0
    assert json.loads((single_target / "payload.json").read_text(encoding="utf-8"))["data"] == [{"customer": "Solo", "qty": 1}]

    jsonl_source = tmp_path / "events.jsonl"
    jsonl_source.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    jsonl_target = tmp_path / "jsonl"
    assert main(["init", str(jsonl_target), "--from", str(jsonl_source)]) == 0
    jsonl_payload = json.loads((jsonl_target / "payload.json").read_text(encoding="utf-8"))
    assert jsonl_payload["meta"]["title"] == "Events"
    assert jsonl_payload["data"] == rows

    full = tmp_path / "payload.json"
    full.write_text(json.dumps({"meta": {"title": "T"}, "layout": {"qty": {"label": "Qty"}}, "data": rows}), encoding="utf-8")
    assert main(["init", str(tmp_path / "full"), "--from", str(full)]) == 2
    err = capsys.readouterr().err
    assert "full report payload" in err and "generate" in err

    scalar = tmp_path / "scalar.json"
    scalar.write_text(json.dumps([1, 2]), encoding="utf-8")
    assert main(["init", str(tmp_path / "scalar"), "--from", str(scalar)]) == 2
    assert "row object" in capsys.readouterr().err

    malformed = tmp_path / "bad.json"
    malformed.write_text("{broken", encoding="utf-8")
    assert main(["init", str(tmp_path / "bad"), "--from", str(malformed)]) == 2
    assert "Invalid JSON" in capsys.readouterr().err


def test_init_from_markdown_and_xml_infers_payload(tmp_path, capsys):
    markdown = tmp_path / "sales.md"
    markdown.write_text(
        "# Sales\n\n| product | qty | total |\n| --- | ---: | ---: |\n| Pen | 2 | 12.5 |\n| Pencil | 4 | 3.0 |\n",
        encoding="utf-8",
    )
    markdown_target = tmp_path / "markdown"
    assert main(["init", str(markdown_target), "--from", str(markdown)]) == 0
    markdown_payload = json.loads((markdown_target / "payload.json").read_text(encoding="utf-8"))
    assert markdown_payload["meta"]["title"] == "Sales"
    assert markdown_payload["layout"]["product"]["format_mask"] == "str"
    assert markdown_payload["layout"]["qty"]["format_mask"] == "int"
    assert markdown_payload["layout"]["total"]["format_mask"] == "float"
    assert markdown_payload["data"][0]["product"] == "Pen"

    xml = tmp_path / "orders.xml"
    xml.write_text(
        '<orders><order id="1"><product>Pen</product><qty>2</qty></order>'
        '<order id="2"><product>Pencil</product><qty>4</qty></order></orders>',
        encoding="utf-8",
    )
    xml_target = tmp_path / "xml"
    assert main(["init", str(xml_target), "--from", str(xml)]) == 0
    xml_payload = json.loads((xml_target / "payload.json").read_text(encoding="utf-8"))
    assert xml_payload["meta"]["title"] == "Orders"
    assert xml_payload["layout"]["product"]["format_mask"] == "str"
    assert xml_payload["layout"]["qty"]["format_mask"] == "int"
    assert xml_payload["layout"]["@id"]["format_mask"] == "int"
    assert xml_payload["data"][1] == {"@id": 2, "product": "Pencil", "qty": 4}

    bad_xml = tmp_path / "bad.xml"
    bad_xml.write_text('<!DOCTYPE x [<!ENTITY a "b">]><x><y>&a;</y></x>', encoding="utf-8")
    assert main(["init", str(tmp_path / "bad-xml"), "--from", str(bad_xml)]) == 2
    assert "DOCTYPE" in capsys.readouterr().err


def test_init_from_missing_extras(tmp_path, capsys, monkeypatch):
    import sys

    parquet = tmp_path / "data.parquet"
    parquet.write_bytes(b"not parquet")
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)
    assert main(["init", str(tmp_path / "p1"), "--from", str(parquet)]) == 2
    assert "[arrow]" in capsys.readouterr().err

    excel = tmp_path / "data.xlsx"
    excel.write_bytes(b"not xlsx")
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    assert main(["init", str(tmp_path / "p2"), "--from", str(excel)]) == 2
    assert "[xlsx]" in capsys.readouterr().err


def test_skill_command(tmp_path, capsys):
    assert main(["skill"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("---\nname: isis-report")
    assert "## Security rules" in out
    target = tmp_path / "SKILL.md"
    assert main(["skill", "-o", str(target)]) == 0
    assert target.read_text(encoding="utf-8").startswith("---")


def test_agent_skill_is_bundled():
    from isis_report_lib import agent_skill

    text = agent_skill()
    assert "description:" in text
    assert "PdfProfile" in text or "pdf_options" in text


def test_validate_command(tmp_path, capsys):
    assert main(["init", str(tmp_path / "project")]) == 0
    capsys.readouterr()
    assert main(["validate", str(tmp_path / "project")]) == 0
    assert "validated" in capsys.readouterr().out
    payload = tmp_path / "project" / "payload.json"
    payload.write_text("{not json", encoding="utf-8")
    assert main(["validate", str(tmp_path / "project")]) == 1
    assert "payload.json" in capsys.readouterr().err
    template = tmp_path / "project" / "templates" / "report.jinja"
    template.write_text("{% extends 'missing.jinja' %}", encoding="utf-8")
    payload.write_text('{"meta": {"title": "T"}, "data": [{"v": 1}]}', encoding="utf-8")
    assert main(["validate", str(tmp_path / "project")]) == 1
    assert main(["validate", str(tmp_path / "project"), "--json"]) == 1
    output = json.loads(capsys.readouterr().out)
    assert output["checked"] == 2
    assert output["problems"] and "report.jinja" in output["problems"][0]
    assert [entry["path"] for entry in output["summaries"]] == [str(payload)]
    assert output["summaries"][0]["summary"]["valid"] is True
    assert main(["validate", str(tmp_path / "missing")]) == 2


def test_validate_multiple_formats(tmp_path, capsys):
    toon = tmp_path / "data.toon"
    toon.write_text("meta:\n  title: T\ndata[1]:\n  - v: 1\n", encoding="utf-8")
    jsonl = tmp_path / "data.jsonl"
    jsonl.write_text('{"v": 1}\n{"v": 2}\n', encoding="utf-8")
    csv = tmp_path / "data.csv"
    csv.write_text("v\n1\n2\n", encoding="utf-8")
    assert main(["validate", str(toon), str(jsonl), str(csv), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["checked"] == 3 and report["problems"] == []
    assert [entry["path"] for entry in report["summaries"]] == [str(toon), str(jsonl), str(csv)]
    summary = report["summaries"][0]["summary"]
    assert summary["valid"] is True
    assert summary["title"] == "T" and summary["locale"] == "pt-BR"
    assert summary["tables"] == [{"key": "data", "rows": 1, "columns": ["v"]}]
    assert summary["summary"] == 0 and summary["sections"] == 0
    assert summary["template"]["name"] == "tabular.jinja" and summary["template"]["valid"] is True
    assert summary["errors"] == []
    assert summary["limits"] == {"max_rows": 1_000_000, "max_bytes": 64 * 1024 * 1024}
    assert [entry["summary"]["tables"][0]["rows"] for entry in report["summaries"]] == [1, 2, 2]


def test_validate_command_consolidated_templates_and_limits(tmp_path, capsys):
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "good.jinja").write_text("{{ dataset.groups | length }}", encoding="utf-8")
    (templates / "bad.jinja").write_text("{{ mystery }}{{ dataset.groups }}", encoding="utf-8")
    (templates / "broken.jinja").write_text("{% if %}", encoding="utf-8")
    payload = tmp_path / "payload.json"
    payload.write_text(
        json.dumps({"meta": {"title": "Hi"}, "layout": {"a": {"label": "A"}}, "data": [{"a": 1}, {"a": 2}]}),
        encoding="utf-8",
    )
    assert (
        main(
            [
                "validate",
                str(payload),
                "--template-dir",
                str(templates),
                "--template-name",
                "good.jinja",
                "--max-rows",
                "10",
                "--max-bytes",
                "4096",
                "--json",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert report["checked"] == 1 and report["problems"] == []
    summary = report["summaries"][0]["summary"]
    assert summary["valid"] is True and summary["title"] == "Hi"
    assert summary["template"]["name"] == "good.jinja" and summary["template"]["valid"] is True
    assert summary["limits"] == {"max_rows": 10, "max_bytes": 4096}
    assert summary["errors"] == []

    assert main(["validate", str(payload), "--template-dir", str(templates), "--template-name", "bad.jinja", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    summary = report["summaries"][0]["summary"]
    assert summary["valid"] is False and report["problems"]
    assert "mystery" in report["problems"][0]
    assert summary["template"]["unknown_variables"] == ["mystery"]
    assert summary["errors"][0]["kind"] == "template"

    assert main(["validate", str(payload), "--template-dir", str(templates), "--template-name", "broken.jinja"]) == 1
    assert "broken.jinja" in capsys.readouterr().err
    assert main(["validate", str(payload), "--template-dir", str(templates), "--template-name", "broken.jinja", "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["summaries"][0]["summary"]["errors"][0]["field"] == "broken.jinja"

    sections = tmp_path / "sections.json"
    sections.write_text(
        json.dumps({"meta": {"title": "S"}, "sections": [{"type": "text", "paragraphs": ["Hi"]}]}),
        encoding="utf-8",
    )
    assert main(["validate", str(sections), "--json"]) == 0
    sections_report = json.loads(capsys.readouterr().out)
    assert sections_report["summaries"][0]["summary"]["template"]["name"] == "sections.jinja"

    assert main(["validate", str(payload), "--max-rows", "1", "--json"]) == 1
    quota_report = json.loads(capsys.readouterr().out)
    quota_summary = quota_report["summaries"][0]["summary"]
    assert quota_summary["valid"] is False and quota_summary["limits"]["max_rows"] == 1
    assert quota_summary["errors"][0]["kind"] == "quota"
    assert quota_summary["errors"][0]["field"] == "meta.limits.max_rows"

    assert main(["validate", str(payload), "--max-rows", "0"]) == 2
    assert "max_rows" in capsys.readouterr().err
    assert main(["validate", str(payload), "--unlimited", "--max-rows", "1"]) == 2
    assert "--unlimited" in capsys.readouterr().err
    assert main(["validate", str(payload), "--unlimited", "--json"]) == 0
    unlimited = json.loads(capsys.readouterr().out)
    assert unlimited["summaries"][0]["summary"]["limits"] == {}


def test_generate_batch_directory(tmp_path, capsys):
    source = tmp_path / "reports"
    source.mkdir()
    payload = {"meta": {"title": "T"}, "layout": {"v": {"label": "V"}}, "data": [{"v": 1}]}
    (source / "a.json").write_text(json.dumps(payload), encoding="utf-8")
    (source / "b.json").write_text(json.dumps(payload), encoding="utf-8")
    target = tmp_path / "out"
    assert main(["generate", str(source), "-o", str(target), "--format", "csv"]) == 0
    assert (target / "a.csv").exists()
    assert (target / "b.csv").exists()
    assert "a.csv" in capsys.readouterr().out


def test_generate_batch_errors(tmp_path, capsys):
    source = tmp_path / "reports"
    source.mkdir()
    payload = {"meta": {"title": "T"}, "data": [{"v": 1}]}
    (source / "ok.json").write_text(json.dumps(payload), encoding="utf-8")
    (source / "bad.json").write_text("{nope", encoding="utf-8")
    target = tmp_path / "out"
    assert main(["generate", str(source), "-o", str(target), "--format", "csv"]) == 1
    assert (target / "ok.csv").exists()
    assert "bad.json" in capsys.readouterr().err
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["generate", str(empty)]) == 2
    assert main(["generate", str(source), "-o", str(tmp_path / "out.csv")]) == 2
    same = tmp_path / "same"
    same.mkdir()
    (same / "x.json").write_text(json.dumps(payload), encoding="utf-8")
    assert main(["generate", str(same), "-o", str(same), "--format", "json"]) == 1
    assert "overwrite" in capsys.readouterr().err


def test_generate_quiet_verbose_and_conflict(tmp_path, capsys):
    from isis_report_lib.cli import build_parser

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    quiet_dst = tmp_path / "quiet.csv"
    assert main(["generate", str(src), "-o", str(quiet_dst), "--quiet"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert quiet_dst.exists()
    json_dst = tmp_path / "json.csv"
    assert main(["generate", str(src), "-o", str(json_dst), "--json", "--quiet"]) == 0
    assert json.loads(capsys.readouterr().out) == {"output": str(json_dst), "format": "csv"}
    verbose_dst = tmp_path / "verbose.csv"
    assert main(["generate", str(src), "-o", str(verbose_dst), "-v"]) == 0
    captured = capsys.readouterr()
    assert str(verbose_dst) in captured.out
    assert "loading" in captured.err and "generating csv" in captured.err
    assert "wrote" in captured.err and "s)" in captured.err
    with pytest.raises(SystemExit):
        build_parser().parse_args(["generate", str(src), "--quiet", "--verbose"])


def test_generate_batch_quiet_verbose_and_json(tmp_path, capsys):
    source = tmp_path / "reports"
    source.mkdir()
    payload = {"meta": {"title": "T"}, "data": [{"v": 1}]}
    (source / "a.json").write_text(json.dumps(payload), encoding="utf-8")
    (source / "b.json").write_text(json.dumps(payload), encoding="utf-8")
    target = tmp_path / "quiet"
    assert main(["generate", str(source), "-o", str(target), "--format", "csv", "--quiet"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert (target / "a.csv").exists()
    verbose_target = tmp_path / "verbose"
    assert main(["generate", str(source), "-o", str(verbose_target), "--format", "csv", "--verbose"]) == 0
    captured = capsys.readouterr()
    assert "[1/2]" in captured.err and "[2/2]" in captured.err
    assert "batch: 2 file(s)" in captured.err and "wrote" in captured.err
    events_target = tmp_path / "events"
    assert main(["generate", str(source), "-o", str(events_target), "--format", "csv", "--json"]) == 0
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [event["status"] for event in events] == ["ok", "ok"]
    assert {event["input"] for event in events} == {str(source / "a.json"), str(source / "b.json")}
    assert all(event["format"] == "csv" and event["size"] > 0 and event["duration_ms"] >= 0 for event in events)
    mixed = tmp_path / "mixed"
    mixed.mkdir()
    (mixed / "ok.json").write_text(json.dumps(payload), encoding="utf-8")
    (mixed / "bad.json").write_text("{nope", encoding="utf-8")
    assert main(["generate", str(mixed), "-o", str(tmp_path / "mixed-out"), "--format", "csv", "--json"]) == 1
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    by_input = {Path(event["input"]).name: event for event in events}
    assert by_input["ok.json"]["status"] == "ok"
    assert by_input["bad.json"]["status"] == "error" and "error" in by_input["bad.json"]


def test_render_quiet_and_verbose(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    quiet_dst = tmp_path / "quiet.html"
    assert main(["render", str(src), "-o", str(quiet_dst), "--quiet"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert quiet_dst.exists()
    verbose_dst = tmp_path / "verbose.html"
    assert main(["render", str(src), "-o", str(verbose_dst), "--verbose"]) == 0
    captured = capsys.readouterr()
    assert str(verbose_dst) in captured.out
    assert "loading" in captured.err and "rendering html" in captured.err and "wrote" in captured.err
    assert main(["render", str(src), "--quiet"]) == 0
    captured = capsys.readouterr()
    assert "Pen" in captured.out  # stdout content is the requested output, not status


def test_validate_quiet_and_verbose(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    assert main(["validate", str(src), "--quiet"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""
    assert main(["validate", str(src), "--verbose"]) == 0
    captured = capsys.readouterr()
    assert "checking" in captured.err and "OK: 1 file(s) validated" in captured.out
    bad = _write(tmp_path, "bad.json", "{nope")
    assert main(["validate", str(bad), "--quiet"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "bad.json" in captured.err


def test_chart_command_file_stdin_and_errors(tmp_path, capsys, monkeypatch):
    import io

    spec = tmp_path / "chart.json"
    spec.write_text(json.dumps({"kind": "bar", "labels": ["A", "B"], "values": [1, 2]}), encoding="utf-8")
    out = tmp_path / "chart.svg"
    assert main(["chart", str(spec), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("<svg")
    assert str(out) in capsys.readouterr().out
    assert main(["chart", str(spec)]) == 0
    captured = capsys.readouterr()
    assert captured.out.startswith("<svg") and "<rect" in captured.out
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps({"kind": "line", "labels": ["A"], "values": [3]})))
    assert main(["chart", "-"]) == 0
    assert "<polyline" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text("{nope", encoding="utf-8")
    assert main(["chart", str(bad)]) == 2
    assert "Invalid chart spec JSON" in capsys.readouterr().err
    assert main(["chart", str(tmp_path / "missing.json")]) == 2
    assert "not found" in capsys.readouterr().err
    scalar = tmp_path / "list.json"
    scalar.write_text("[]", encoding="utf-8")
    assert main(["chart", str(scalar)]) == 2
    assert "must be an object" in capsys.readouterr().err
    unknown = tmp_path / "unknown.json"
    unknown.write_text(json.dumps({"kind": "nope"}), encoding="utf-8")
    assert main(["chart", str(unknown)]) == 2
    assert "Unknown chart kind" in capsys.readouterr().err
    assert main(["chart", str(tmp_path)]) == 2
    assert "Cannot read chart spec file" in capsys.readouterr().err
    from isis_report_lib import charts

    def boom(spec):
        raise RuntimeError("boom")

    monkeypatch.setattr(charts, "render_chart", boom)
    assert main(["chart", str(spec)]) == 1
    assert "failed to render chart: boom" in capsys.readouterr().err


def test_qr_command_file_stdin_and_errors(tmp_path, capsys, monkeypatch):
    import io
    import sys

    pytest.importorskip("segno")
    out = tmp_path / "qr.svg"
    assert (
        main(
            [
                "qr",
                "hello",
                "--scale",
                "2",
                "--border",
                "1",
                "--dark",
                "#123456",
                "--light",
                "#ffffff",
                "--error",
                "h",
                "-o",
                str(out),
            ]
        )
        == 0
    )
    svg = out.read_text(encoding="utf-8")
    assert svg.startswith("<svg") and "#123456" in svg
    assert str(out) in capsys.readouterr().out
    assert main(["barcode", "hello"]) == 0
    assert capsys.readouterr().out.startswith("<svg")
    monkeypatch.setattr(sys, "stdin", io.StringIO("hello\r\n"))
    assert main(["qr", "-"]) == 0
    assert capsys.readouterr().out.startswith("<svg")
    for arguments, message in [
        (["qr", "hello", "--scale", "0"], "scale"),
        (["qr", "hello", "--border", "-1"], "border"),
        (["qr", "hello", "--error", "x"], "error level"),
        (["qr", "hello", "--dark", "bad color;"], "dark color"),
        (["qr", "hello", "--light", "bad color;"], "light color"),
    ]:
        assert main(arguments) == 2
        assert message in capsys.readouterr().err
    assert main(["qr", "hello", "-o", str(tmp_path)]) == 2
    assert "cannot write" in capsys.readouterr().err
    import isis_report_lib.codes as codes

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(codes, "qr_code", boom)
    assert main(["qr", "hello"]) == 1
    assert "failed to generate QR code: boom" in capsys.readouterr().err


def test_qr_command_missing_barcode_extra(capsys, monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "segno", None)
    assert main(["qr", "hello"]) == 2
    assert "barcode" in capsys.readouterr().err


def test_diff_command_formats_and_errors(tmp_path, capsys, monkeypatch):
    payload = {"meta": {"title": "T"}, "layout": {"a": {"label": "A"}}, "data": [{"a": 1}, {"a": 2}]}
    changed = {"meta": {"title": "T"}, "layout": {"a": {"label": "A"}}, "data": [{"a": 1}, {"a": 3}]}
    left = _write(tmp_path, "left.json", json.dumps(payload))
    right = _write(tmp_path, "right.json", json.dumps(changed))
    for output_format in ("html", "csv", "text", "markdown", "json", "jsonl"):
        assert main(["diff", str(left), str(left), "--format", output_format]) == 0
        assert capsys.readouterr().out.strip() == "identical"
    assert main(["diff", str(left), str(right), "--format", "csv", "--context", "0"]) == 1
    diff = capsys.readouterr().out
    assert diff.startswith(f"--- {left}\n+++ {right}\n@@")
    assert "\n-2\n" in diff and "\n+3\n" in diff
    assert main(["diff", str(left), str(right)]) == 1
    assert "--- " in capsys.readouterr().out
    assert main(["diff", str(left), str(left), "--delimiter", ";"]) == 0
    assert capsys.readouterr().out.strip() == "identical"
    assert main(["diff", str(left), str(left), "--locale", "pt-BR"]) == 0
    assert capsys.readouterr().out.strip() == "identical"
    txt_left = _write(tmp_path, "left.txt", json.dumps(payload))
    txt_right = _write(tmp_path, "right.txt", json.dumps(changed))
    assert main(["diff", str(txt_left), str(txt_right), "--input-format", "json"]) == 1
    assert capsys.readouterr().out.startswith("--- ")
    assert main(["diff", str(tmp_path / "missing.json"), str(right)]) == 2
    assert "not found" in capsys.readouterr().err
    bad = _write(tmp_path, "bad.json", "{nope")
    assert main(["diff", str(bad), str(right)]) == 2
    assert "Invalid JSON" in capsys.readouterr().err
    assert main(["diff", str(left), str(right), "--context", "-1"]) == 2
    assert "--context" in capsys.readouterr().err
    assert main(["diff", str(left), str(right), "--max-rows", "0"]) == 2
    assert "max_rows" in capsys.readouterr().err
    from isis_report_lib import cli

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "render_html", boom)
    assert main(["diff", str(left), str(right)]) == 1
    assert "failed to diff reports: boom" in capsys.readouterr().err


def test_generate_json_error_includes_field(tmp_path, capsys):
    src = tmp_path / "bad.json"
    src.write_text(json.dumps({"meta": {"title": "T", "summary_side": "middle"}, "data": []}), encoding="utf-8")
    assert main(["generate", str(src), "-o", str(tmp_path / "out.csv"), "--format", "csv", "--json"]) == 2
    error = json.loads(capsys.readouterr().err)
    assert error["field"] == "meta.summary_side"
    assert "summary_side" in error["error"]


def test_generate_batch_json_error_includes_field(tmp_path, capsys):
    source = tmp_path / "reports"
    source.mkdir()
    (source / "bad.json").write_text(
        json.dumps({"meta": {"title": "T", "summary_side": "middle"}, "data": []}),
        encoding="utf-8",
    )
    assert main(["generate", str(source), "-o", str(tmp_path / "out"), "--format", "csv", "--json"]) == 1
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    event = next(item for item in events if item["input"].endswith("bad.json"))
    assert event["status"] == "error" and event["field"] == "meta.summary_side"


def test_generate_xlsx_flags_are_forwarded(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli
    from isis_report_lib.cli import main

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    seen = []

    def fake_generate_xlsx(payload, limits=None, xlsx_options=None):
        seen.append(xlsx_options)
        return b"xlsx-bytes"

    monkeypatch.setattr(cli, "generate_xlsx", fake_generate_xlsx)
    dst = tmp_path / "out.xlsx"
    assert (
        main(
            [
                "generate",
                str(src),
                "-o",
                str(dst),
                "--excel-table",
                "--totals-formula",
                "--merge-title",
                "--native-sparklines",
            ]
        )
        == 0
    )
    assert seen == [{"excel_table": True, "totals_formula": True, "merge_title": True, "native_sparklines": True}]
    assert dst.read_bytes() == b"xlsx-bytes"

    source = tmp_path / "batch"
    source.mkdir()
    (source / "a.json").write_text(json.dumps(PAYLOAD), encoding="utf-8")
    assert main(["generate", str(source), "-o", str(tmp_path / "out"), "--format", "xlsx", "--excel-table"]) == 0
    assert seen[-1] == {"excel_table": True}
    assert (tmp_path / "out" / "a.xlsx").read_bytes() == b"xlsx-bytes"

    capsys.readouterr()
    assert main(["generate", str(src), "-o", str(tmp_path / "out.csv"), "--format", "csv", "--excel-table"]) == 2
    assert "--excel-table" in capsys.readouterr().err


def test_generate_pdf_options_are_forwarded(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    attachment = tmp_path / "data.csv"
    attachment.write_bytes(b"a,b\n1,2\n")
    seen = {}

    def fake_generate(payload, opts, *args, **kwargs):
        seen.update(opts)
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    out = tmp_path / "out.pdf"
    assert (
        main(
            [
                "generate",
                str(src),
                "-o",
                str(out),
                "--pdf-a",
                "3b",
                "--author",
                "Ada",
                "--subject",
                "Q1",
                "--keywords",
                "orders,q1",
                "--attach",
                str(attachment),
                "--reproducible",
            ]
        )
        == 0
    )
    assert out.read_bytes() == b"%PDF-mock"
    assert seen["pdf_a"] == "3b"
    assert seen["metadata"] == {"author": "Ada", "subject": "Q1", "keywords": "orders,q1"}
    assert seen["attachments"] == [{"name": "data.csv", "data": b"a,b\n1,2\n", "mime_type": "text/csv"}]
    assert seen["reproducible"] is True
    assert seen["format"] == "A4"
    capsys.readouterr()


def test_generate_pdf_attachment_mime_fallback(tmp_path, monkeypatch):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    attachment = tmp_path / "blob.unknown"
    attachment.write_bytes(b"\x00\x01")
    seen = {}

    def fake_generate(payload, opts, *args, **kwargs):
        seen.update(opts)
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    assert main(["generate", str(src), "-o", str(tmp_path / "out.pdf"), "--attach", str(attachment)]) == 0
    assert seen["attachments"][0]["mime_type"] == "application/octet-stream"


def test_generate_pdf_batch_forwards_options(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    source = tmp_path / "reports"
    source.mkdir()
    (source / "a.json").write_text(json.dumps(PAYLOAD), encoding="utf-8")
    attachment = tmp_path / "data.csv"
    attachment.write_text("a,b\n", encoding="utf-8")
    calls = []

    def fake_generate(payload, opts, *args, **kwargs):
        calls.append(dict(opts))
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    out = tmp_path / "out"
    assert (
        main(
            [
                "generate",
                str(source),
                "-o",
                str(out),
                "--format",
                "pdf",
                "--pdf-a",
                "3b",
                "--author",
                "Ada",
                "--attach",
                str(attachment),
                "--reproducible",
            ]
        )
        == 0
    )
    assert len(calls) == 1
    assert calls[0]["pdf_a"] == "3b"
    assert calls[0]["metadata"] == {"author": "Ada"}
    assert calls[0]["attachments"][0]["name"] == "data.csv"
    assert calls[0]["reproducible"] is True
    assert (out / "a.pdf").read_bytes() == b"%PDF-mock"
    capsys.readouterr()


def test_generate_pdf_ua_flags_forwarded(tmp_path, monkeypatch):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    seen = []

    def fake_generate(payload, opts, *args, **kwargs):
        seen.append(dict(opts))
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    out = tmp_path / "out.pdf"
    assert main(["generate", str(src), "-o", str(out), "--pdf-ua"]) == 0
    assert seen[-1]["pdf_ua"] is True and "pdf_ua2" not in seen[-1]
    assert main(["generate", str(src), "-o", str(out), "--pdf-ua-2"]) == 0
    assert seen[-1]["pdf_ua2"] is True and "pdf_ua" not in seen[-1]


def test_generate_cli_encryption_from_env(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    monkeypatch.setenv("PDF_USER", "user-secret")
    monkeypatch.setenv("PDF_OWNER", "owner-secret")
    seen = []

    def fake_generate(payload, opts, *args, **kwargs):
        seen.append(dict(opts))
        return b"%PDF-mock"

    monkeypatch.setattr(cli, "generate_pdf", fake_generate)
    out = tmp_path / "out.pdf"
    assert (
        main(
            [
                "generate",
                str(src),
                "-o",
                str(out),
                "--user-password-env",
                "PDF_USER",
                "--owner-password-env",
                "PDF_OWNER",
                "--permissions",
                "print, copy, fill-forms, high-quality-print",
            ]
        )
        == 0
    )
    assert seen[-1]["encryption"] == {
        "user_password": "user-secret",
        "owner_password": "owner-secret",
        "permissions": {
            "print": True,
            "print_high_quality": True,
            "modify": False,
            "copy": True,
            "annotate": False,
            "fill_forms": True,
            "extract_text": False,
            "assemble": False,
        },
    }
    capsys.readouterr()
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "PDF_USER", "--permissions", "none"]) == 0
    assert seen[-1]["encryption"]["user_password"] == "user-secret"  # noqa: S105 - test fixture password
    assert "owner_password" not in seen[-1]["encryption"]
    assert all(value is False for value in seen[-1]["encryption"]["permissions"].values())
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "PDF_USER", "--permissions", "all"]) == 0
    assert all(value is True for value in seen[-1]["encryption"]["permissions"].values())
    assert "user-secret" not in capsys.readouterr().err


def test_generate_cli_encryption_errors(tmp_path, monkeypatch, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    out = tmp_path / "out.pdf"
    assert main(["generate", str(src), "-o", str(out), "--permissions", "print"]) == 2
    assert "--permissions requires" in capsys.readouterr().err

    monkeypatch.delenv("MISSING_PDF_PW", raising=False)
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "MISSING_PDF_PW"]) == 2
    err = capsys.readouterr().err
    assert "MISSING_PDF_PW" in err and "not set" in err

    monkeypatch.setenv("EMPTY_PDF_PW", "")
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "EMPTY_PDF_PW"]) == 2
    assert "empty" in capsys.readouterr().err

    monkeypatch.setenv("PDF_PW", "super-secret")
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "PDF_PW", "--permissions", "print,nope"]) == 2
    err = capsys.readouterr().err
    assert "Unsupported --permissions" in err and "super-secret" not in err
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "PDF_PW", "--permissions", "all,print"]) == 2
    assert "cannot be combined" in capsys.readouterr().err
    assert main(["generate", str(src), "-o", str(out), "--user-password-env", "PDF_PW", "--permissions", ","]) == 2
    assert "Invalid --permissions" in capsys.readouterr().err


def test_generate_pdf_only_flags_rejected_for_non_pdf(tmp_path, capsys):
    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    attachment = tmp_path / "data.csv"
    attachment.write_text("a,b\n", encoding="utf-8")
    out = tmp_path / "out.csv"
    cases = [
        ["--pdf-a", "2b"],
        ["--pdf-ua"],
        ["--pdf-ua-2"],
        ["--author", "Ada"],
        ["--subject", "Q1"],
        ["--keywords", "orders"],
        ["--attach", str(attachment)],
        ["--user-password-env", "PDF_PW"],
        ["--owner-password-env", "PDF_PW"],
        ["--permissions", "print"],
    ]
    for extra in cases:
        assert main(["generate", str(src), "-o", str(out), "--format", "csv", *extra]) == 2
        err = capsys.readouterr().err
        assert "only apply to PDF output" in err and extra[0] in err
    assert main(["generate", str(src), "-o", str(out), "--format", "csv", "--reproducible"]) == 2
    err = capsys.readouterr().err
    assert "--reproducible" in err and "PDF, XLSX or DOCX" in err


def test_generate_reproducible_xlsx_and_docx(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    seen = []

    def fake_xlsx(payload, limits=None, xlsx_options=None):
        seen.append(xlsx_options)
        return b"PK-mock"

    monkeypatch.setattr(cli, "generate_xlsx", fake_xlsx)
    assert main(["generate", str(src), "-o", str(tmp_path / "out.xlsx"), "--reproducible"]) == 0
    assert seen == [{"reproducible": True}]
    capsys.readouterr()

    pytest.importorskip("docx")
    import zipfile

    first = tmp_path / "first.docx"
    second = tmp_path / "second.docx"
    assert main(["generate", str(src), "-o", str(first), "--format", "docx", "--reproducible"]) == 0
    assert main(["generate", str(src), "-o", str(second), "--format", "docx", "--reproducible"]) == 0
    assert first.read_bytes() == second.read_bytes()
    with zipfile.ZipFile(first) as archive:
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())
        assert b"1970-01-01T00:00:00Z" in archive.read("docProps/core.xml")
    capsys.readouterr()


def test_generate_pdf_conflicts_fail_early(tmp_path, monkeypatch, capsys):
    from isis_report_lib import cli

    src = _write(tmp_path, "in.json", json.dumps(PAYLOAD))
    attachment = tmp_path / "data.csv"
    attachment.write_text("a,b\n", encoding="utf-8")
    xml = _write(tmp_path, "invoice.xml", "<Invoice/>")
    monkeypatch.setenv("PDF_USER", "secret")
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        raise AssertionError("generate_pdf must not be called for conflicting options")

    monkeypatch.setattr(cli, "generate_pdf", fail)
    cases = [
        (["--pdf-ua", "--pdf-ua-2"], "PDF/UA-1 and PDF/UA-2"),
        (["--pdf-a", "4", "--pdf-ua"], "cannot be combined with PDF/UA-1"),
        (["--pdf-a", "2b", "--pdf-ua-2"], "PDF/UA-2 requires PDF 2.0"),
        (["--pdf-a", "4f"], "requires at least one embedded file"),
        (["--pdf-a", "2b", "--attach", str(attachment)], "does not allow embedded files"),
        (["--user-password-env", "PDF_USER", "--pdf-a", "3b"], "cannot be combined with PDF/A or PDF/UA"),
        (["--user-password-env", "PDF_USER", "--reproducible"], "not reproducible"),
        (["--factur-x", str(xml), "--pdf-a", "2b"], "Factur-X requires PDF/A-3b"),
        (["--factur-x", str(xml), "--user-password-env", "PDF_USER"], "does not allow encryption"),
        (["--attach", str(tmp_path / "missing.csv")], "Attachment file not found"),
    ]
    out = tmp_path / "out.pdf"
    for extra, message in cases:
        assert main(["generate", str(src), "-o", str(out), *extra]) == 2
        assert message in capsys.readouterr().err
    assert calls == []

    batch = tmp_path / "batch"
    batch.mkdir()
    (batch / "a.json").write_text(json.dumps(PAYLOAD), encoding="utf-8")
    assert main(["generate", str(batch), "-o", str(tmp_path / "out"), "--format", "pdf", "--pdf-ua", "--pdf-ua-2"]) == 2
    assert "PDF/UA-1 and PDF/UA-2" in capsys.readouterr().err
    assert calls == []


def test_completions_and_man_include_pdf_flags():
    from isis_report_lib.cli import build_parser
    from isis_report_lib.completions import render_completions, render_man_page

    parser = build_parser()
    bash = render_completions("bash", parser)
    for flag in (
        "--pdf-a",
        "--pdf-ua",
        "--pdf-ua-2",
        "--author",
        "--subject",
        "--keywords",
        "--attach",
        "--user-password-env",
        "--owner-password-env",
        "--permissions",
        "--reproducible",
    ):
        assert flag in bash, flag
    man = render_man_page(parser, format="text")
    for flag in ("--pdf-a", "--attach", "--user-password-env", "--permissions", "--reproducible"):
        assert flag in man, flag


XML_ORDERS = """<orders>
  <order id="1"><product>Pen</product><qty>2</qty></order>
  <order id="2"><product>Pencil</product><qty>4</qty></order>
</orders>
"""


def _write_excel_orders(tmp_path: Path) -> Path:
    openpyxl = pytest.importorskip("openpyxl")
    workbook = openpyxl.Workbook()
    ignored = workbook.active
    ignored.title = "Notes"
    ignored.append(["Ignored"])
    sheet = workbook.create_sheet("Orders")
    sheet.append(["product", "qty"])
    sheet.append(["Pen", 2])
    sheet.append(["Pencil", 4])
    path = tmp_path / "orders.xlsx"
    workbook.save(path)
    return path


def _write_parquet_orders(tmp_path: Path) -> Path:
    pytest.importorskip("pyarrow")
    import pyarrow as pa
    import pyarrow.parquet as pq

    path = tmp_path / "orders.parquet"
    rows = [{"product": "Pen", "qty": 2}, {"product": "Pencil", "qty": 4}]
    pq.write_table(pa.Table.from_pylist(rows), path)
    return path


def test_cli_excel_input_with_sheet(tmp_path, capsys):
    source = _write_excel_orders(tmp_path)
    for command in ("generate", "render"):
        out = tmp_path / f"{command}.html"
        assert main([command, str(source), "-o", str(out), "--sheet", "Orders"]) == 0
        html = out.read_text(encoding="utf-8")
        assert "Pen" in html and "Pencil" in html
        assert "Ignored" not in html
    capsys.readouterr()
    assert main(["render", str(source), "--sheet", "Missing"]) == 2
    assert "Sheet not found" in capsys.readouterr().err
    renamed = tmp_path / "ledger.dat"
    renamed.write_bytes(source.read_bytes())
    assert main(["render", str(renamed), "--input-format", "xlsx", "--sheet", "Orders"]) == 0
    assert "Pencil" in capsys.readouterr().out


def test_cli_parquet_input(tmp_path, capsys):
    source = _write_parquet_orders(tmp_path)
    for command in ("generate", "render"):
        out = tmp_path / f"{command}.html"
        assert main([command, str(source), "-o", str(out)]) == 0
        html = out.read_text(encoding="utf-8")
        assert "Pen" in html and "Pencil" in html
    capsys.readouterr()
    renamed = tmp_path / "orders.dat"
    renamed.write_bytes(source.read_bytes())
    assert main(["render", str(renamed), "--input-format", "parquet"]) == 0
    assert "Pencil" in capsys.readouterr().out


def test_cli_xml_input_render_generate_diff_and_doctype(tmp_path, capsys):
    source = _write(tmp_path, "orders.xml", XML_ORDERS)
    out = tmp_path / "out.html"
    assert main(["render", str(source), "-o", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    assert "Pen" in html and "Pencil" in html
    renamed = _write(tmp_path, "orders.dat", XML_ORDERS)
    csv_out = tmp_path / "renamed.csv"
    assert main(["generate", str(renamed), "--input-format", "xml", "-o", str(csv_out)]) == 0
    assert "Pencil" in csv_out.read_text(encoding="utf-8")
    capsys.readouterr()
    assert main(["diff", str(source), str(source), "--format", "csv"]) == 0
    assert capsys.readouterr().out.strip() == "identical"
    other = _write(tmp_path, "other.xml", XML_ORDERS.replace("4", "9"))
    assert main(["diff", str(source), str(other), "--format", "csv"]) == 1
    assert "Pencil" in capsys.readouterr().out
    bad = _write(tmp_path, "bad.xml", '<!DOCTYPE x [<!ENTITY a "b">]><x><y>&a;</y></x>')
    assert main(["generate", str(bad), "-o", str(tmp_path / "bad.html")]) == 2
    assert "DOCTYPE" in capsys.readouterr().err
    assert main(["render", str(tmp_path / "missing.xml")]) == 2
    assert "not found" in capsys.readouterr().err


def test_cli_validate_excel_parquet_xml(tmp_path, capsys):
    project = tmp_path / "project"
    project.mkdir()
    _write_excel_orders(project)
    _write_parquet_orders(project)
    (project / "orders.xml").write_text(XML_ORDERS, encoding="utf-8")
    assert main(["validate", str(project), "--sheet", "Orders", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["checked"] == 3 and report["problems"] == []
    rows = {Path(entry["path"]).suffix: entry["summary"]["tables"][0]["rows"] for entry in report["summaries"]}
    assert rows == {".xlsx": 2, ".parquet": 2, ".xml": 2}
    renamed = tmp_path / "ledger.dat"
    renamed.write_bytes((project / "orders.xlsx").read_bytes())
    assert main(["validate", str(renamed), "--input-format", "xlsx", "--sheet", "Orders", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["summaries"][0]["summary"]["tables"][0]["rows"] == 2


def test_generate_batch_discovers_xml_and_new_input_formats(tmp_path, capsys):
    source = tmp_path / "reports"
    source.mkdir()
    (source / "a.xml").write_text(XML_ORDERS, encoding="utf-8")
    (source / "b.xml").write_text(XML_ORDERS, encoding="utf-8")
    target = tmp_path / "out"
    assert main(["generate", str(source), "-o", str(target), "--format", "csv"]) == 0
    assert "Pencil" in (target / "a.csv").read_text(encoding="utf-8")
    assert "Pencil" in (target / "b.csv").read_text(encoding="utf-8")
    capsys.readouterr()

    openpyxl = pytest.importorskip("openpyxl")
    pytest.importorskip("pyarrow")
    import pyarrow as pa
    import pyarrow.parquet as pq

    mixed = tmp_path / "mixed"
    mixed.mkdir()
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Orders"
    sheet.append(["product", "qty"])
    sheet.append(["Pen", 2])
    workbook.save(mixed / "sheet.xlsx")
    pq.write_table(pa.Table.from_pylist([{"product": "Pencil", "qty": 4}]), mixed / "table.parquet")
    mixed_out = tmp_path / "mixed-out"
    assert main(["generate", str(mixed), "-o", str(mixed_out), "--format", "csv"]) == 0
    assert sorted(path.name for path in mixed_out.iterdir()) == ["sheet.csv", "table.csv"]
    assert "Pen" in (mixed_out / "sheet.csv").read_text(encoding="utf-8")
    assert "Pencil" in (mixed_out / "table.csv").read_text(encoding="utf-8")


def test_cmd_serve_accepts_excel_with_sheet(tmp_path, monkeypatch):
    from isis_report_lib import cli

    source = _write_excel_orders(tmp_path)
    captured = {}

    class Server:
        server_address = ("127.0.0.1", 9999)

        def serve_forever(self):
            raise KeyboardInterrupt

        def server_close(self):
            pass

    def factory(host, port, render, version=None):
        captured["render"] = render
        return Server()

    monkeypatch.setattr(cli, "_make_preview_server", factory)
    args = cli.build_parser().parse_args(["serve", str(source), "--sheet", "Orders"])
    assert cli._cmd_serve(args) == 0
    body = captured["render"]()
    assert b"Pencil" in body and b"Ignored" not in body


def test_cli_missing_optional_input_extras(tmp_path, monkeypatch, capsys):
    import sys

    xlsx = tmp_path / "data.xlsx"
    xlsx.write_bytes(b"not xlsx")
    parquet = tmp_path / "data.parquet"
    parquet.write_bytes(b"not parquet")
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    for argv in (
        ["generate", str(xlsx), "-o", str(tmp_path / "out.html")],
        ["render", str(xlsx)],
        ["diff", str(xlsx), str(xlsx)],
        ["validate", str(xlsx)],
    ):
        assert main(argv) == 2
        assert "[xlsx]" in capsys.readouterr().err
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)
    for argv in (
        ["generate", str(parquet), "-o", str(tmp_path / "out.html")],
        ["render", str(parquet)],
        ["diff", str(parquet), str(parquet)],
        ["validate", str(parquet)],
    ):
        assert main(argv) == 2
        assert "[arrow]" in capsys.readouterr().err
