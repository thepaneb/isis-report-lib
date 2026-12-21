"""Command-line interface: ``isis-report generate`` and ``isis-report render``."""

import argparse
import datetime
import difflib
import http.server
import json
import math
import os
import sys
import time
import webbrowser
from decimal import Decimal
from html import escape
from pathlib import Path
from typing import Any, cast, overload

from isis_report_lib import __version__
from isis_report_lib.api import (
    generate_csv,
    generate_docx,
    generate_json,
    generate_jsonl,
    generate_markdown,
    generate_pdf,
    generate_xlsx,
    render_html,
    render_text,
    write_parquet,
)
from isis_report_lib.completions import SHELLS
from isis_report_lib.errors import PdfOptionError
from isis_report_lib.inputs import from_csv, from_jsonl, from_markdown
from isis_report_lib.pdf_options import FacturX
from isis_report_lib.service import DEFAULT_LIMITS
from isis_report_lib.toon import parse_toon


def _json_error(error: Exception) -> dict[str, Any]:
    """JSON error object for ``--json`` output, including ``field`` when known."""
    payload: dict[str, Any] = {"error": str(error)}
    field = getattr(error, "field", None)
    if field is not None:
        payload["field"] = field
    return payload


def _add_verbosity_args(parser: argparse.ArgumentParser) -> None:
    """Quiet/verbose output controls shared by the file-processing commands."""
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="Suppress status output (output paths and progress); errors still go to stderr.",
    )
    group.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print progress and timing to stderr.",
    )


def _progress(args: argparse.Namespace, message: str) -> None:
    """Print a verbose progress line to stderr."""
    if getattr(args, "verbose", False):
        print(message, file=sys.stderr)


def _add_quota_args(parser: argparse.ArgumentParser) -> None:
    """Operator quota controls shared by the generate/render commands."""
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Operator cap on data records (payload meta.limits may only tighten).",
    )
    parser.add_argument(
        "--max-bytes",
        type=int,
        default=None,
        help="Operator cap on payload bytes (payload meta.limits may only tighten).",
    )
    parser.add_argument(
        "--unlimited",
        action="store_true",
        help="Disable the operator quota caps (payload meta.limits still apply).",
    )


_INPUT_FORMAT_CHOICES = ("auto", "json", "jsonl", "toon", "csv", "markdown", "xlsx", "parquet", "xml")
_BATCH_INPUT_SUFFIXES = (".json", ".jsonl", ".toon", ".csv", ".md", ".markdown", ".xlsx", ".xlsm", ".parquet", ".xml")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="isis-report",
        description="Generate tabular reports from JSON, JSONL, TOON or CSV files.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="Generate a report (PDF, XLSX, CSV, HTML or text).")
    gen.add_argument(
        "input",
        type=Path,
        help="Input file (.json, .jsonl, .toon, .csv, .md, .xlsx/.xlsm, .parquet or .xml).",
    )
    gen.add_argument("-o", "--output", type=Path, default=None, help="Output path (default: <input>.<format>).")
    gen.add_argument(
        "--input-format",
        choices=list(_INPUT_FORMAT_CHOICES),
        default="auto",
        help="Input format (default: guessed from the file extension).",
    )
    gen.add_argument(
        "--format",
        choices=["auto", "pdf", "xlsx", "csv", "html", "text", "markdown", "json", "jsonl", "parquet", "docx"],
        default="auto",
        help="Output format (default: guessed from -o, else pdf).",
    )
    gen.add_argument("--page-format", default="A4", help="PDF page format (default: A4).")
    gen.add_argument("--locale", default=None, help="Override meta locale (e.g. en-US, pt-BR).")
    gen.add_argument("--bom", action="store_true", help="Prepend a UTF-8 BOM to CSV output (for Excel).")
    gen.add_argument("--excel-table", action="store_true", help="XLSX: wrap each data table in an Excel table (ListObject).")
    gen.add_argument("--totals-formula", action="store_true", help="XLSX: write live SUBTOTAL formulas in total rows.")
    gen.add_argument("--merge-title", action="store_true", help="XLSX: merge the title and subtitle across table columns.")
    gen.add_argument("--native-sparklines", action="store_true", help="XLSX: write sparkline columns as native Excel sparklines.")
    gen.add_argument(
        "--reproducible",
        action="store_true",
        help="Make PDF, XLSX or DOCX output byte-stable (fixed timestamps and document dates).",
    )
    gen.add_argument(
        "--pdf-a",
        choices=["1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u", "4", "4e", "4f"],
        default=None,
        metavar="LEVEL",
        help="PDF/A conformance level (PDF only).",
    )
    gen.add_argument("--pdf-ua", action="store_true", help="Write PDF/UA-1 markers (PDF only).")
    gen.add_argument("--pdf-ua-2", action="store_true", help="Write PDF/UA-2 markers for PDF 2.0 (PDF only).")
    gen.add_argument("--author", default=None, help="Override the PDF author (PDF only).")
    gen.add_argument("--subject", default=None, help="Override the PDF subject (PDF only).")
    gen.add_argument("--keywords", default=None, help="Override the PDF keywords (PDF only).")
    gen.add_argument(
        "--attach",
        action="append",
        type=Path,
        default=None,
        metavar="PATH",
        help="Attach a file to the PDF (repeatable; PDF only).",
    )
    gen.add_argument(
        "--user-password-env",
        default=None,
        metavar="VAR",
        help="Read the AES-256 user password from this environment variable (PDF only).",
    )
    gen.add_argument(
        "--owner-password-env",
        default=None,
        metavar="VAR",
        help="Read the AES-256 owner password from this environment variable (PDF only).",
    )
    gen.add_argument(
        "--permissions",
        default=None,
        metavar="LIST",
        help="Allowed operations for encrypted PDFs: all, none or comma-separated print, print_high_quality, modify, copy, annotate, fill_forms, extract_text, assemble.",
    )
    gen.add_argument("--json", action="store_true", help="Print the result (or error) as JSON.")
    gen.add_argument("--inline-css", action="store_true", help="Inline CSS into style attributes (email-friendly HTML).")
    gen.add_argument("--delimiter", default=",", help="CSV delimiter for input and output (default: ',').")
    gen.add_argument("--sheet", default=None, help="Excel sheet name for .xlsx/.xlsm input (default: active sheet).")
    gen.add_argument("--template-dir", type=Path, default=None, help="Directory with custom .jinja templates.")
    gen.add_argument("--template-name", default="tabular.jinja", help="Template file to render (default: tabular.jinja).")
    _add_verbosity_args(gen)
    _add_quota_args(gen)
    gen.add_argument(
        "--allowed-hosts",
        action="append",
        default=None,
        help="Allow outbound http(s) to a host (repeatable; PDF only, default denies all network).",
    )
    gen.add_argument("--header-template", type=Path, default=None, help="HTML file for the PDF header.")
    gen.add_argument("--footer-template", type=Path, default=None, help="HTML file for the PDF footer.")
    gen.add_argument(
        "--debug-dir",
        type=Path,
        default=None,
        help="Write the rendered HTML, a PNG screenshot and a Playwright trace to this directory (PDF only).",
    )
    gen.add_argument(
        "--factur-x",
        type=Path,
        default=None,
        metavar="XML",
        help="Embed a Factur-X/ZUGFeRD invoice XML and select PDF/A-3b (PDF only).",
    )
    gen.add_argument(
        "--factur-x-level",
        choices=["minimum", "basic-wl", "basic", "en16931", "extended"],
        default=None,
        help="Factur-X conformance level declared in the metadata (default: en16931; requires --factur-x).",
    )
    gen.set_defaults(func=_cmd_generate)

    ren = sub.add_parser("render", help="Render HTML or plain text (no browser needed).")
    ren.add_argument(
        "input",
        type=Path,
        help="Input file (.json, .jsonl, .toon, .csv, .md, .xlsx/.xlsm, .parquet or .xml).",
    )
    ren.add_argument("-o", "--output", type=Path, default=None, help="Output path (default: stdout).")
    ren.add_argument(
        "--input-format",
        choices=list(_INPUT_FORMAT_CHOICES),
        default="auto",
        help="Input format (default: guessed from the file extension).",
    )
    ren.add_argument(
        "--format",
        choices=["auto", "html", "text"],
        default="auto",
        help="Output format (default: guessed from -o, else html).",
    )
    ren.add_argument("--template-dir", type=Path, default=None, help="Directory with custom .jinja templates.")
    ren.add_argument("--template-name", default="tabular.jinja", help="Template file to render (default: tabular.jinja).")
    ren.add_argument("--locale", default=None, help="Override meta locale (e.g. en-US, pt-BR).")
    ren.add_argument("--inline-css", action="store_true", help="Inline CSS into style attributes (email-friendly HTML).")
    ren.add_argument("--interactive", action="store_true", help="Add the sort/filter script to HTML output.")
    ren.add_argument("--delimiter", default=",", help="CSV delimiter for input (default: ',').")
    ren.add_argument("--sheet", default=None, help="Excel sheet name for .xlsx/.xlsm input (default: active sheet).")
    _add_verbosity_args(ren)
    _add_quota_args(ren)
    ren.set_defaults(func=_cmd_render)

    sch = sub.add_parser("schema", help="Print the report payload JSON Schema.")
    sch.add_argument("-o", "--output", type=Path, default=None, help="Output file (default: stdout).")
    sch.set_defaults(func=_cmd_schema)

    chart = sub.add_parser("chart", help="Render a chart spec (JSON) to standalone SVG.")
    chart.add_argument("input", type=Path, help="Chart spec JSON file (- reads stdin).")
    chart.add_argument("-o", "--output", type=Path, default=None, help="Write the SVG here instead of stdout.")
    chart.set_defaults(func=_cmd_chart)

    qr = sub.add_parser("qr", aliases=["barcode"], help="Generate a QR code as SVG.")
    qr.add_argument("value", help="Value to encode (- reads it from stdin).")
    qr.add_argument("--scale", type=int, default=4, help="Pixel size of each module (default: 4).")
    qr.add_argument("--border", type=int, default=2, help="Quiet zone in modules (default: 2).")
    qr.add_argument("--dark", default="#0A2F46", help="Foreground color (#rgb/#rrggbb or CSS name).")
    qr.add_argument("--light", default="#ffffff", help="Background color (#rgb/#rrggbb or CSS name).")
    qr.add_argument("--error", default="m", metavar="LEVEL", help="Error-correction level: l, m, q or h (default: m).")
    qr.add_argument("-o", "--output", type=Path, default=None, help="Write the SVG here instead of stdout.")
    qr.set_defaults(func=_cmd_qr)

    diff = sub.add_parser("diff", help="Compare rendered outputs of two payloads (exit 0 identical, 1 different).")
    diff.add_argument(
        "left",
        type=Path,
        help="First input file (.json, .jsonl, .toon, .csv, .md, .xlsx/.xlsm, .parquet or .xml).",
    )
    diff.add_argument(
        "right",
        type=Path,
        help="Second input file (.json, .jsonl, .toon, .csv, .md, .xlsx/.xlsm, .parquet or .xml).",
    )
    diff.add_argument(
        "--format",
        choices=["auto", "html", "csv", "text", "markdown", "json", "jsonl"],
        default="auto",
        help="Output to compare (default: html).",
    )
    diff.add_argument(
        "--input-format",
        choices=list(_INPUT_FORMAT_CHOICES),
        default="auto",
        help="Input format for both files (default: guessed from each extension).",
    )
    diff.add_argument("--locale", default=None, help="Override meta locale (e.g. en-US, pt-BR).")
    diff.add_argument("--delimiter", default=",", help="CSV delimiter for input and output (default: ',').")
    diff.add_argument("--sheet", default=None, help="Excel sheet name for .xlsx/.xlsm input (default: active sheet).")
    diff.add_argument("--context", type=int, default=3, help="Lines of context around each change (default: 3).")
    _add_quota_args(diff)
    diff.set_defaults(func=_cmd_diff)

    serve = sub.add_parser("serve", help="Serve a live HTML preview of a report on localhost.")
    serve.add_argument(
        "input",
        type=Path,
        help="Input file (.json, .jsonl, .toon, .csv, .md, .xlsx/.xlsm, .parquet or .xml).",
    )
    serve.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1, local only).")
    serve.add_argument("-p", "--port", type=int, default=8000, help="Port (default: 8000; 0 picks a free one).")
    serve.add_argument("--open", action="store_true", help="Open the preview in the default browser.")
    serve.add_argument("--watch", action="store_true", help="Reload the preview when the input or templates change.")
    serve.add_argument("--input-format", choices=list(_INPUT_FORMAT_CHOICES), default="auto")
    serve.add_argument("--locale", default=None, help="Override meta locale (e.g. en-US, pt-BR).")
    serve.add_argument("--inline-css", action="store_true", help="Inline CSS into style attributes.")
    serve.add_argument("--delimiter", default=",", help="CSV delimiter for input (default: ',').")
    serve.add_argument("--sheet", default=None, help="Excel sheet name for .xlsx/.xlsm input (default: active sheet).")
    serve.add_argument("--template-dir", type=Path, default=None, help="Directory with custom .jinja templates.")
    serve.add_argument("--template-name", default="tabular.jinja", help="Template file to render (default: tabular.jinja).")
    _add_quota_args(serve)
    serve.set_defaults(func=_cmd_serve)

    init = sub.add_parser("init", help="Scaffold a starter report project.")
    init.add_argument("directory", type=Path, nargs="?", default=Path("."), help="Target directory (default: .).")
    init.add_argument("--force", action="store_true", help="Overwrite existing files.")
    init.add_argument(
        "--from",
        dest="from_file",
        type=Path,
        default=None,
        metavar="FILE",
        help="Infer payload.json from a data file (CSV, Parquet, Excel, JSON, JSONL, Markdown or XML).",
    )
    init.add_argument("--sheet", default=None, help="Excel sheet name used with --from (default: active sheet).")
    init.add_argument("--delimiter", default=",", help="CSV delimiter used with --from (default: ',').")
    init.add_argument(
        "--sample-rows",
        type=int,
        default=5,
        help="Maximum number of sample rows written into the inferred payload (default: 5).",
    )
    init.set_defaults(func=_cmd_init)

    validate = sub.add_parser("validate", help="Validate payload and template files of a project.")
    validate.add_argument("paths", nargs="*", type=Path, help="Files or directories (default: the current directory).")
    validate.add_argument("--json", action="store_true", help="Print the report as JSON.")
    validate.add_argument(
        "--input-format",
        choices=list(_INPUT_FORMAT_CHOICES),
        default="auto",
        help="Input format for payload files (default: guessed from each extension).",
    )
    validate.add_argument("--delimiter", default=",", help="CSV delimiter for input CSV files (default: ',').")
    validate.add_argument("--sheet", default=None, help="Excel sheet name for .xlsx/.xlsm input (default: active sheet).")
    validate.add_argument(
        "--template-dir",
        type=Path,
        default=None,
        help="Trusted local template directory layered over the bundled templates.",
    )
    validate.add_argument(
        "--template-name",
        default="tabular.jinja",
        help="Template file to validate against payloads (default: tabular.jinja; sections payloads use sections.jinja).",
    )
    _add_verbosity_args(validate)
    _add_quota_args(validate)
    validate.set_defaults(func=_cmd_validate)

    mcp = sub.add_parser("mcp", help="Run a stdio Model Context Protocol server (JSON-RPC over stdin/stdout).")
    mcp.set_defaults(func=_cmd_mcp)

    migrate = sub.add_parser("migrate", help="Generate a starter payload and inventory from another report tool.")
    migrate.add_argument("tool", choices=["jrxml"], help="Source tool/format to scan (currently jrxml).")
    migrate.add_argument("input", type=Path, help="Input file (.jrxml).")
    migrate.add_argument("--json", action="store_true", help="Print the migration report {payload, inventory} as JSON.")
    migrate.add_argument("-o", "--output", type=Path, default=None, help="Write the starter payload JSON to this file.")
    migrate.set_defaults(func=_cmd_migrate)

    lint = sub.add_parser("lint", help="Lint a template against the rendering context.")
    lint.add_argument("template", help="Template file or bundled template name (e.g. tabular.jinja).")
    lint.add_argument("-i", "--input", type=Path, default=None, help="Payload file used to bind the metadata.")
    lint.add_argument("--template-dir", type=Path, default=None, help="Custom template directory layered over the bundled ones.")
    lint.add_argument("--json", action="store_true", help="Print the lint report as JSON.")
    lint.set_defaults(func=_cmd_lint)

    skill = sub.add_parser("skill", help="Print the bundled agent skill (SKILL.md).")
    skill.add_argument("-o", "--output", type=Path, default=None, help="Output file (default: stdout).")
    skill.set_defaults(func=_cmd_skill)

    keygen = sub.add_parser("keygen", help="Generate a signing key.")
    keygen.add_argument("--kind", choices=["hmac", "ed25519"], default="hmac", help="Key kind (default: hmac).")
    keygen.add_argument("-o", "--output", type=Path, required=True, help="Private key/secret output file.")
    keygen.add_argument("--public-out", type=Path, default=None, help="Public key output file (ed25519 only).")
    keygen.set_defaults(func=_cmd_keygen)

    sign = sub.add_parser("sign", help="Append a tamper-evident signature block to a PDF.")
    sign.add_argument("input", type=Path, help="Input PDF file.")
    sign.add_argument("--key-file", type=Path, required=True, help="Secret (hmac) or private PEM (ed25519) file.")
    sign.add_argument("--alg", choices=["hmac-sha256", "ed25519"], default="hmac-sha256")
    sign.add_argument("--key-id", default=None, help="Key identifier recorded in the envelope.")
    sign.add_argument(
        "--require-key-permissions",
        action="store_true",
        help="Refuse key files readable by group/others (POSIX; otherwise warn).",
    )
    sign.add_argument("-o", "--output", type=Path, default=None, help="Signed PDF output (default: <input>.signed.pdf).")
    sign.set_defaults(func=_cmd_sign)

    verify = sub.add_parser("verify", help="Verify a signed PDF (exit 0 = valid).")
    verify.add_argument("input", type=Path, help="Signed PDF file.")
    verify.add_argument(
        "--key-file",
        type=Path,
        required=True,
        action="append",
        help="Secret (hmac) or public PEM (ed25519) file; repeat for keyring rotation (tried in order).",
    )
    verify.add_argument("--alg", choices=["hmac-sha256", "ed25519"], default="hmac-sha256")
    verify.add_argument("--json", action="store_true", help="Print the full verification report as JSON.")
    verify.add_argument(
        "--require-key-permissions",
        action="store_true",
        help="Refuse key files readable by group/others (POSIX; otherwise warn).",
    )
    verify.set_defaults(func=_cmd_verify)

    inspect = sub.add_parser("inspect", help="Inspect a PDF: pages, encryption and embedded files.")
    inspect.add_argument("input", type=Path, help="Input PDF file.")
    inspect.add_argument(
        "--password-env",
        default=None,
        metavar="VAR",
        help="Environment variable holding the PDF password (never passed in argv).",
    )
    inspect.add_argument("--extract", default=None, metavar="NAME", help="Extract this embedded file.")
    inspect.add_argument("-o", "--output", type=Path, default=None, help="Output path for --extract.")
    inspect.add_argument("--json", action="store_true", help="Print the report as JSON.")
    inspect.set_defaults(func=_cmd_inspect)

    structure = sub.add_parser("structure", help="Dump a PDF structure tree (roles, alt text and MCIDs).")
    structure.add_argument("input", type=Path, help="PDF file.")
    structure.add_argument(
        "--password-env",
        default=None,
        metavar="VAR",
        help="Environment variable holding the PDF password (never passed in argv).",
    )
    structure.add_argument("--json", action="store_true", help="Print the tree as JSON.")
    structure.set_defaults(func=_cmd_structure)

    completions = sub.add_parser("completions", help="Print shell completion code for isis-report.")
    completions.add_argument("shell", choices=list(SHELLS), help="Target shell.")
    completions.add_argument("-o", "--output", type=Path, default=None, help="Output file (default: stdout).")
    completions.set_defaults(func=_cmd_completions)

    man = sub.add_parser("man", help="Print the isis-report manual page (roff or plain text).")
    man.add_argument("--format", choices=["roff", "text"], default="roff", help="Man page format (default: roff).")
    man.add_argument("-o", "--output", type=Path, default=None, help="Output file (default: stdout).")
    man.set_defaults(func=_cmd_man)

    return parser


def _detect_format(path: Path, explicit: str) -> str:
    if explicit != "auto":
        return explicit
    suffix = path.suffix.lower()
    if suffix == ".json":
        return "json"
    if suffix == ".jsonl":
        return "jsonl"
    if suffix == ".toon":
        return "toon"
    if suffix == ".csv":
        return "csv"
    if suffix in (".md", ".markdown"):
        return "markdown"
    if suffix in (".xlsx", ".xlsm"):
        return "xlsx"
    if suffix == ".parquet":
        return "parquet"
    if suffix == ".xml":
        return "xml"
    raise ValueError(f"Cannot guess input format from extension {path.suffix!r}; use --input-format.")


@overload
def _read_text_file(path: Path, label: str) -> str: ...


@overload
def _read_text_file(path: None, label: str) -> None: ...


def _read_text_file(path: Path | None, label: str) -> str | None:
    if path is None:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise FileNotFoundError(f"{label} file not found: {path!r}") from None
    except OSError as e:
        raise ValueError(f"Cannot read {label} file {path!r}: {e}") from None


def _apply_locale(payload: dict[str, Any], locale: str | None) -> dict[str, Any]:
    """Override ``meta.locale`` when ``--locale`` is given."""
    if locale is None:
        return payload
    meta = dict(payload.get("meta") or {})
    meta["locale"] = locale
    return {**payload, "meta": meta}


def _limits_from_args(args: argparse.Namespace) -> dict[str, int]:
    """Build the operator quota caps from the CLI flags (``{}`` disables them)."""
    if args.unlimited:
        if args.max_rows is not None or args.max_bytes is not None:
            raise ValueError("--unlimited cannot be combined with --max-rows/--max-bytes")
        return {}
    limits = dict(DEFAULT_LIMITS)
    if args.max_rows is not None:
        limits["max_rows"] = args.max_rows
    if args.max_bytes is not None:
        limits["max_bytes"] = args.max_bytes
    return limits


def _load_payload(
    path: Path,
    fmt: str,
    delimiter: str = ",",
    sheet: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Return (payload dict, True). Raises FileNotFoundError / ValueError with friendly messages."""
    from isis_report_lib.inputs import from_excel, from_parquet, from_xml

    if fmt in ("csv", "jsonl", "markdown"):
        try:
            if fmt == "jsonl":
                return from_jsonl(path), True
            if fmt == "markdown":
                return from_markdown(path), True
            return from_csv(path, delimiter=delimiter), True
        except FileNotFoundError:
            raise FileNotFoundError(f"Input file not found: {path!r}") from None
    if fmt in ("xlsx", "parquet", "xml"):
        if not path.is_file():
            raise FileNotFoundError(f"Input file not found: {path!r}")
        if fmt == "xlsx":
            return from_excel(path, sheet=sheet), True
        if fmt == "parquet":
            return from_parquet(path), True
        return from_xml(path), True
    text = _read_text_file(path, "Input")
    if fmt == "json":
        try:
            loaded = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {path!r}: {e}") from None
        return (loaded if isinstance(loaded, dict) else {"data": loaded}), True
    return parse_toon(text), True


def _xlsx_options_from_args(args: argparse.Namespace) -> dict[str, Any]:
    """Build XLSX writer options from the CLI flags (only truthy flags)."""
    options: dict[str, Any] = {}
    for name in ("excel_table", "totals_formula", "merge_title", "native_sparklines"):
        if getattr(args, name, False):
            options[name] = True
    return options


def _factur_x_from_args(args: argparse.Namespace) -> FacturX | None:
    """Load the Factur-X invoice XML from ``--factur-x`` when given."""
    if getattr(args, "factur_x", None) is None:
        return None
    xml = cast(str, _read_text_file(args.factur_x, "Factur-X XML"))
    return FacturX(xml, level=getattr(args, "factur_x_level", None) or "en16931")


_PDF_ONLY_OPTIONS = (
    ("pdf_a", "--pdf-a"),
    ("pdf_ua", "--pdf-ua"),
    ("pdf_ua_2", "--pdf-ua-2"),
    ("author", "--author"),
    ("subject", "--subject"),
    ("keywords", "--keywords"),
    ("attach", "--attach"),
    ("user_password_env", "--user-password-env"),
    ("owner_password_env", "--owner-password-env"),
    ("permissions", "--permissions"),
)
_PDF_PERMISSION_NAMES = (
    "print",
    "print_high_quality",
    "modify",
    "copy",
    "annotate",
    "fill_forms",
    "extract_text",
    "assemble",
)
_PDF_PERMISSION_ALIASES = {"high_quality_print": "print_high_quality"}
_ATTACHMENT_MIME_TYPES = {
    "pdf": "application/pdf",
    "txt": "text/plain",
    "md": "text/markdown",
    "csv": "text/csv",
    "json": "application/json",
    "jsonl": "application/x-ndjson",
    "xml": "application/xml",
    "html": "text/html",
    "htm": "text/html",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "gif": "image/gif",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "zip": "application/zip",
    "parquet": "application/vnd.apache.parquet",
}


def _pdf_option_flags(args: argparse.Namespace) -> list[str]:
    """PDF-only flags present on the parsed ``generate`` arguments."""
    requested: list[str] = []
    for attribute, flag in _PDF_ONLY_OPTIONS:
        value = getattr(args, attribute, None)
        active = bool(value) if attribute in ("pdf_ua", "pdf_ua_2", "attach") else value is not None
        if active:
            requested.append(flag)
    return requested


def _read_env_password(variable: str, label: str) -> str:
    value = os.environ.get(variable)
    if value is None:
        raise ValueError(f"{label} password environment variable {variable!r} is not set")
    if not value:
        raise ValueError(f"{label} password environment variable {variable!r} is empty")
    return value


def _permissions_from_args(raw: str | None) -> dict[str, bool] | None:
    if raw is None:
        return None
    tokens: list[str] = []
    for part in raw.split(","):
        token = part.strip().lower().replace("-", "_")
        if not token:
            continue
        token = _PDF_PERMISSION_ALIASES.get(token, token)
        if token not in tokens:
            tokens.append(token)
    if not tokens:
        raise ValueError("Invalid --permissions list (expected all, none or comma-separated: " + ", ".join(_PDF_PERMISSION_NAMES) + ")")
    known = set(_PDF_PERMISSION_NAMES)
    unknown = sorted({token for token in tokens if token not in known and token not in ("all", "none")})
    if unknown:
        raise ValueError(f"Unsupported --permissions value(s): {', '.join(unknown)}")
    if "all" in tokens and "none" in tokens:
        raise ValueError("--permissions cannot combine 'all' and 'none'")
    if ("all" in tokens or "none" in tokens) and len(tokens) > 1:
        raise ValueError("--permissions 'all'/'none' cannot be combined with other operations")
    if "all" in tokens:
        return {name: True for name in _PDF_PERMISSION_NAMES}
    if "none" in tokens:
        return {name: False for name in _PDF_PERMISSION_NAMES}
    allowed = set(tokens)
    return {name: name in allowed for name in _PDF_PERMISSION_NAMES}


def _attachments_from_args(paths: list[Path] | None) -> list[dict[str, Any]] | None:
    if not paths:
        return None
    attachments: list[dict[str, Any]] = []
    for path in paths:
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            raise FileNotFoundError(f"Attachment file not found: {path!r}") from None
        except OSError as error:
            raise ValueError(f"Cannot read attachment file {path!r}: {error}") from None
        mime_type = _ATTACHMENT_MIME_TYPES.get(path.suffix.lower().lstrip("."), "application/octet-stream")
        attachments.append({"name": path.name, "data": data, "mime_type": mime_type})
    return attachments


def _metadata_from_args(args: argparse.Namespace) -> dict[str, str] | None:
    metadata: dict[str, str] = {}
    for name in ("author", "subject", "keywords"):
        value = getattr(args, name, None)
        if value is not None:
            metadata[name] = value
    return metadata or None


def _encryption_from_args(args: argparse.Namespace) -> dict[str, Any] | None:
    user_env = getattr(args, "user_password_env", None)
    owner_env = getattr(args, "owner_password_env", None)
    permissions_raw = getattr(args, "permissions", None)
    if user_env is None and owner_env is None:
        if permissions_raw is not None:
            raise ValueError("--permissions requires --user-password-env or --owner-password-env")
        return None
    spec: dict[str, Any] = {"user_password": ""}
    if user_env is not None:
        spec["user_password"] = _read_env_password(user_env, "user")
    if owner_env is not None:
        spec["owner_password"] = _read_env_password(owner_env, "owner")
    permissions = _permissions_from_args(permissions_raw)
    if permissions is not None:
        spec["permissions"] = permissions
    return spec


def _validate_pdf_option_conflicts(options: dict[str, Any]) -> None:
    """Validate PDF option combinations early (before batch generation)."""
    from isis_report_lib.pdf_processing.attachments import _normalize_attachments
    from isis_report_lib.pdf_processing.encryption import _normalize_encryption
    from isis_report_lib.pdf_processing.metadata import _normalize_metadata

    pdf_ua = bool(options.get("pdf_ua"))
    pdf_ua2 = bool(options.get("pdf_ua2"))
    pdf_a = options.get("pdf_a")
    encryption = _normalize_encryption(options.get("encryption"))
    _normalize_metadata(options.get("metadata"))
    attachments = _normalize_attachments(options.get("attachments"))
    reproducible = bool(options.get("reproducible"))
    factur_x = options.get("factur_x")
    if pdf_ua and pdf_ua2:
        raise PdfOptionError("PDF/UA-1 and PDF/UA-2 cannot be combined", field="pdf_ua2")
    if factur_x is not None:
        if pdf_a not in (None, "3b"):
            raise PdfOptionError("Factur-X requires PDF/A-3b; omit pdf_a or use pdf_a='3b'", field="pdf_a")
        if encryption:
            raise PdfOptionError("Factur-X requires PDF/A-3b, which does not allow encryption", field="encryption")
        file_name = factur_x.to_dict()["file_name"] if isinstance(factur_x, FacturX) else "factur-x.xml"
        if any(spec["name"] == file_name for spec in attachments):
            raise PdfOptionError(f"Factur-X is already attached as {file_name!r}", field="attachments")
        effective_pdf_a = "3b" if pdf_a is None else pdf_a
    else:
        effective_pdf_a = pdf_a
    if effective_pdf_a in ("4", "4e", "4f") and pdf_ua:
        raise PdfOptionError(f"PDF/A-{effective_pdf_a.upper()} cannot be combined with PDF/UA-1; use PDF/UA-2", field="pdf_a")
    if effective_pdf_a in ("1a", "1b") and pdf_ua:
        raise PdfOptionError("PDF/A-1 (PDF 1.4) cannot be combined with PDF/UA-1", field="pdf_a")
    if effective_pdf_a and effective_pdf_a not in ("4", "4e", "4f") and pdf_ua2:
        raise PdfOptionError("PDF/UA-2 requires PDF 2.0; combine it with PDF/A-4 or no PDF/A profile", field="pdf_ua2")
    if effective_pdf_a in ("1a", "1b", "2a", "2b", "2u") and attachments:
        raise PdfOptionError(f"PDF/A-{effective_pdf_a.upper()} does not allow embedded files; use PDF/A-3", field="attachments")
    if effective_pdf_a == "4" and attachments:
        raise PdfOptionError(
            "PDF/A-4 only allows PDF/A-compliant embedded files; use PDF/A-4e or PDF/A-4f",
            field="attachments",
        )
    if effective_pdf_a == "4f" and not attachments:
        raise PdfOptionError("PDF/A-4f requires at least one embedded file", field="attachments")
    if encryption and (effective_pdf_a or pdf_ua or pdf_ua2):
        raise PdfOptionError("PDF encryption cannot be combined with PDF/A or PDF/UA", field="encryption")
    if encryption and reproducible:
        raise PdfOptionError("PDF encryption is not reproducible (random keys); drop reproducible=True", field="reproducible")


def _pdf_options_from_args(args: argparse.Namespace) -> dict[str, Any]:
    options: dict[str, Any] = {"format": args.page_format}
    if getattr(args, "pdf_a", None) is not None:
        options["pdf_a"] = args.pdf_a
    if getattr(args, "pdf_ua", False):
        options["pdf_ua"] = True
    if getattr(args, "pdf_ua_2", False):
        options["pdf_ua2"] = True
    metadata = _metadata_from_args(args)
    if metadata is not None:
        options["metadata"] = metadata
    attachments = _attachments_from_args(getattr(args, "attach", None))
    if attachments is not None:
        options["attachments"] = attachments
    encryption = _encryption_from_args(args)
    if encryption is not None:
        options["encryption"] = encryption
    if getattr(args, "reproducible", False):
        options["reproducible"] = True
    factur_x = _factur_x_from_args(args)
    if factur_x is not None:
        options["factur_x"] = factur_x
    header = _read_text_file(getattr(args, "header_template", None), "Header template")
    if header is not None:
        options["header_template"] = header
    footer = _read_text_file(getattr(args, "footer_template", None), "Footer template")
    if footer is not None:
        options["footer_template"] = footer
    _validate_pdf_option_conflicts(options)
    return options


def _write_report(
    args: argparse.Namespace,
    payload: dict[str, Any],
    output_format: str,
    output: Path,
    pdf_options: dict[str, Any],
    limits: dict[str, int],
) -> None:
    """Render one report to ``output`` (shared by the single and batch paths)."""
    started = time.perf_counter()
    if output_format == "pdf":
        result = generate_pdf(
            payload,
            pdf_options,
            args.template_dir,
            args.template_name,
            allowed_hosts=args.allowed_hosts,
            limits=limits,
            debug_dir=args.debug_dir,
        )
        output.write_bytes(result)
    elif output_format == "xlsx":
        xlsx_options = _xlsx_options_from_args(args)
        if getattr(args, "reproducible", False):
            xlsx_options["reproducible"] = True
        output.write_bytes(generate_xlsx(payload, limits=limits, xlsx_options=xlsx_options))
    elif output_format == "csv":
        output.write_text(generate_csv(payload, delimiter=args.delimiter, bom=args.bom, limits=limits), encoding="utf-8")
    elif output_format == "text":
        output.write_text(render_text(payload, limits=limits), encoding="utf-8")
    elif output_format == "markdown":
        output.write_text(generate_markdown(payload, limits=limits), encoding="utf-8")
    elif output_format == "json":
        output.write_text(generate_json(payload, limits=limits), encoding="utf-8")
    elif output_format == "jsonl":
        output.write_text(generate_jsonl(payload, limits=limits), encoding="utf-8")
    elif output_format == "parquet":
        with open(output, "wb") as handle:
            write_parquet(payload, handle, limits=limits)
    elif output_format == "docx":
        docx_options = {"reproducible": True} if getattr(args, "reproducible", False) else None
        output.write_bytes(generate_docx(payload, limits=limits, docx_options=docx_options))
    else:  # html
        output.write_text(
            render_html(payload, args.template_dir, args.template_name, args.inline_css, limits=limits),
            encoding="utf-8",
        )
    if getattr(args, "verbose", False):
        size = output.stat().st_size if output.exists() else 0
        print(f"wrote {output} ({_human_size(size)}, {time.perf_counter() - started:.2f}s)", file=sys.stderr)


def _generate_batch(
    args: argparse.Namespace,
    output_format: str,
    pdf_options: dict[str, Any],
    limits: dict[str, int],
) -> int:
    """Generate one report per payload file in an input directory."""
    if args.output is None:
        output_dir = args.input / "out"
    elif args.output.suffix:
        print("isis-report: error: --output must be a directory when the input is a directory", file=sys.stderr)
        return 2
    else:
        output_dir = args.output
    sources = sorted(path for path in args.input.iterdir() if path.is_file() and path.suffix.lower() in _BATCH_INPUT_SUFFIXES)
    if not sources:
        print(f"isis-report: error: no supported input files in {args.input}", file=sys.stderr)
        return 2
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = {"text": "txt", "markdown": "md"}.get(output_format, output_format)
    total = len(sources)
    _progress(args, f"batch: {total} file(s) -> {output_dir} ({output_format})")
    failures = 0
    for index, source in enumerate(sources, 1):
        output = output_dir / f"{source.stem}.{suffix}"
        started = time.perf_counter()
        _progress(args, f"[{index}/{total}] {source.name} -> {output}")
        try:
            if output.resolve() == source.resolve():
                raise ValueError("output would overwrite the input file")
            fmt = _detect_format(source, args.input_format)
            payload, _is_json = _load_payload(
                source,
                fmt,
                args.delimiter,
                sheet=getattr(args, "sheet", None),
            )
            payload = _apply_locale(payload, args.locale)
            _write_report(args, payload, output_format, output, pdf_options, limits)
        except (FileNotFoundError, ValueError, ImportError) as error:
            failures += 1
            if args.json:
                print(json.dumps({"status": "error", "input": str(source), **_json_error(error)}, ensure_ascii=False))
            else:
                print(f"isis-report: error: {source.name}: {error}", file=sys.stderr)
        except Exception as error:  # noqa: BLE001 - keep going with the other files
            failures += 1
            if args.json:
                print(json.dumps({"status": "error", "input": str(source), **_json_error(error)}, ensure_ascii=False))
            else:
                print(f"isis-report: failed to generate {source.name}: {error}", file=sys.stderr)
        else:
            if args.json:
                size = output.stat().st_size if output.exists() else 0
                print(
                    json.dumps(
                        {
                            "status": "ok",
                            "input": str(source),
                            "output": str(output),
                            "format": output_format,
                            "size": size,
                            "duration_ms": round((time.perf_counter() - started) * 1000),
                        },
                        ensure_ascii=False,
                    )
                )
            elif not args.quiet:
                print(str(output))
    return 1 if failures else 0


def _cmd_generate(args: argparse.Namespace) -> int:
    try:
        limits = _limits_from_args(args)
        output_format = _detect_output_format(args)
        if args.factur_x_level is not None and args.factur_x is None:
            print("isis-report: error: --factur-x-level requires --factur-x", file=sys.stderr)
            return 2
        if (args.factur_x is not None or args.factur_x_level is not None) and output_format != "pdf":
            print(
                "isis-report: error: Factur-X options (--factur-x/--factur-x-level) only apply to PDF output",
                file=sys.stderr,
            )
            return 2
        if output_format != "xlsx" and _xlsx_options_from_args(args):
            print(
                "isis-report: error: XLSX options (--excel-table/--totals-formula/--merge-title/--native-sparklines) only apply to XLSX output",
                file=sys.stderr,
            )
            return 2
        if getattr(args, "reproducible", False) and output_format not in ("pdf", "xlsx", "docx"):
            print(
                "isis-report: error: --reproducible only applies to PDF, XLSX or DOCX output",
                file=sys.stderr,
            )
            return 2
        pdf_flags = _pdf_option_flags(args)
        if output_format != "pdf" and pdf_flags:
            print(
                f"isis-report: error: PDF options ({'/'.join(pdf_flags)}) only apply to PDF output",
                file=sys.stderr,
            )
            return 2
        if args.debug_dir is not None and output_format != "pdf":
            print("isis-report: error: --debug-dir only applies to PDF output", file=sys.stderr)
            return 2
        if args.debug_dir is not None:
            print(
                "warning: the PDF debug dump may contain report data; protect or delete it.",
                file=sys.stderr,
            )
        pdf_options = _pdf_options_from_args(args)
        if args.input.is_dir():
            return _generate_batch(args, output_format, pdf_options, limits)
        fmt = _detect_format(args.input, args.input_format)
        _progress(args, f"loading {args.input} ({fmt})")
        payload, _is_json = _load_payload(args.input, fmt, args.delimiter, sheet=args.sheet)
        payload = _apply_locale(payload, args.locale)
        suffix = {"text": "txt", "markdown": "md"}.get(output_format, output_format)
        output = args.output or args.input.with_suffix(f".{suffix}")
        if output.resolve() == args.input.resolve():
            print("isis-report: error: output would overwrite the input file", file=sys.stderr)
            return 2
        _progress(args, f"generating {output_format} -> {output}")
        _write_report(args, payload, output_format, output, pdf_options, limits)
    except (FileNotFoundError, ValueError, ImportError) as e:
        # Missing optional deps (Playwright/openpyxl) are user-fixable, not crashes.
        if args.json:
            print(json.dumps(_json_error(e), ensure_ascii=False), file=sys.stderr)
        else:
            print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - report any generation failure as exit 1
        if args.json:
            print(json.dumps(_json_error(e), ensure_ascii=False), file=sys.stderr)
        else:
            print(f"isis-report: failed to generate report: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"output": str(output), "format": output_format}, ensure_ascii=False))
    elif not args.quiet:
        print(str(output))
    return 0


def _detect_output_format(args: argparse.Namespace) -> str:
    """Resolve the output format: explicit --format wins, else the -o extension."""
    if args.format != "auto":
        return args.format
    if args.output:
        suffix = args.output.suffix.lower().lstrip(".")
        if suffix == "txt":
            return "text"
        if suffix in ("md", "markdown"):
            return "markdown"
        if suffix in ("json", "jsonl", "parquet", "docx"):
            return suffix
        if suffix in ("pdf", "xlsx", "csv", "html"):
            return suffix
        raise ValueError(f"Cannot guess output format from extension {args.output.suffix!r}; use --format.")
    return "pdf"


def _detect_render_format(args: argparse.Namespace) -> str:
    """Resolve the render output: explicit --format wins, else a .txt output, else HTML."""
    if args.format != "auto":
        return args.format
    if args.output and args.output.suffix.lower() == ".txt":
        return "text"
    return "html"


def _cmd_render(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    try:
        fmt = _detect_format(args.input, args.input_format)
        _progress(args, f"loading {args.input} ({fmt})")
        payload, _is_json = _load_payload(args.input, fmt, args.delimiter, sheet=args.sheet)
        payload = _apply_locale(payload, args.locale)
        limits = _limits_from_args(args)
        output_format = _detect_render_format(args)
        _progress(args, f"rendering {output_format}")
        if output_format == "text":
            result = render_text(payload, limits=limits)
        else:
            result = render_html(
                payload,
                args.template_dir,
                args.template_name,
                args.inline_css,
                limits=limits,
                interactive=args.interactive,
            )
    except (FileNotFoundError, ValueError, ImportError) as e:
        print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - report any rendering failure as exit 1
        print(f"isis-report: failed to render output: {e}", file=sys.stderr)
        return 1
    if args.output:
        args.output.write_text(result, encoding="utf-8")
        if not args.quiet:
            print(str(args.output))
        _progress(args, f"wrote {args.output} ({_human_size(args.output.stat().st_size)}, {time.perf_counter() - started:.2f}s)")
    else:
        print(result)
        _progress(args, f"rendered {output_format} ({len(result)} chars, {time.perf_counter() - started:.2f}s)")
    return 0


def _cmd_schema(args: argparse.Namespace) -> int:
    from isis_report_lib.inputs import payload_schema

    text = json.dumps(payload_schema(), indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(str(args.output))
    else:
        print(text)
    return 0


def _cmd_completions(args: argparse.Namespace) -> int:
    """Print shell completion code generated from the argparse tree."""
    from isis_report_lib.completions import render_completions

    text = render_completions(args.shell, build_parser(), "isis-report")
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
        print(str(args.output))
    else:
        print(text, end="" if text.endswith("\n") else "\n")
    return 0


def _cmd_man(args: argparse.Namespace) -> int:
    """Print the generated manual page in roff or plain text form."""
    from isis_report_lib.completions import render_man_page

    text = render_man_page(build_parser(), "isis-report", args.format)
    if args.output:
        args.output.write_text(text, encoding="utf-8", newline="\n")
        print(str(args.output))
    else:
        print(text, end="" if text.endswith("\n") else "\n")
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    """Serve the Model Context Protocol over stdin/stdout."""
    from isis_report_lib.mcp import main as mcp_main

    return mcp_main()


def _cmd_lint(args: argparse.Namespace) -> int:
    """Report the variables a template reads that the rendering context lacks."""
    from isis_report_lib.rendering import lint_template

    try:
        template_name = args.template
        template_dir = args.template_dir
        if template_dir is None:
            candidate = Path(template_name)
            if candidate.is_file():
                template_dir = candidate.parent
                template_name = candidate.name
        meta: dict[str, Any] = {}
        if args.input is not None:
            payload, _is_json = _load_payload(args.input, _detect_format(args.input, "auto"), ",")
            raw_meta = payload.get("meta")
            if isinstance(raw_meta, dict):
                meta = raw_meta
        lint = lint_template(template_name, template_dir, meta)
    except (FileNotFoundError, ValueError, ImportError) as error:
        print(f"isis-report: error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - report any lint failure as exit 1
        print(f"isis-report: failed to lint template: {error}", file=sys.stderr)
        return 1
    if args.json:
        print(
            json.dumps(
                {
                    "template": template_name,
                    "variables": lint.variables,
                    "unknown_variables": lint.unknown_variables,
                },
                ensure_ascii=False,
            )
        )
    else:
        print(f"template: {template_name}")
        print(f"variables: {', '.join(lint.variables)}")
        print("unknown: none" if not lint.unknown_variables else f"unknown: {', '.join(lint.unknown_variables)}")
    return 1 if lint.unknown_variables else 0


def _diff_output(
    payload: dict[str, Any],
    output_format: str,
    args: argparse.Namespace,
    limits: dict[str, int],
) -> str:
    """Render one payload in the format selected for ``diff``."""
    if output_format == "html":
        return render_html(payload, limits=limits)
    if output_format == "csv":
        return generate_csv(payload, delimiter=args.delimiter, bom=False, limits=limits)
    if output_format == "text":
        return render_text(payload, limits=limits)
    if output_format == "markdown":
        return generate_markdown(payload, limits=limits)
    if output_format == "json":
        return generate_json(payload, limits=limits)
    if output_format == "jsonl":
        return generate_jsonl(payload, limits=limits)
    raise ValueError(f"Unknown diff format: {output_format!r} (expected html, csv, text, markdown, json or jsonl)")


def _cmd_diff(args: argparse.Namespace) -> int:
    """Compare rendered outputs of two payloads with a unified diff."""
    try:
        if args.context < 0:
            raise ValueError("--context must be non-negative")
        limits = _limits_from_args(args)
        output_format = "html" if args.format in ("auto", "html") else args.format
        rendered: list[str] = []
        for path in (args.left, args.right):
            fmt = _detect_format(path, args.input_format)
            payload, _is_json = _load_payload(path, fmt, args.delimiter, sheet=args.sheet)
            payload = _apply_locale(payload, args.locale)
            rendered.append(_diff_output(payload, output_format, args, limits))
    except (FileNotFoundError, ValueError, ImportError) as error:
        print(f"isis-report: error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - report any rendering failure as exit 1
        print(f"isis-report: failed to diff reports: {error}", file=sys.stderr)
        return 1
    left_text, right_text = rendered
    if left_text == right_text:
        print("identical")
        return 0
    lines = list(
        difflib.unified_diff(
            left_text.splitlines(),
            right_text.splitlines(),
            fromfile=str(args.left),
            tofile=str(args.right),
            n=args.context,
            lineterm="",
        )
    )
    if not lines:
        lines = [f"--- {args.left}", f"+++ {args.right}", "@@ -1 +1 @@", f"-{left_text!r}", f"+{right_text!r}"]
    sys.stdout.write("\n".join(lines) + "\n")
    return 1


def _cmd_chart(args: argparse.Namespace) -> int:
    """Render a chart spec JSON file (or stdin) to standalone SVG."""
    from isis_report_lib.charts import render_chart

    try:
        if str(args.input) == "-":
            text = sys.stdin.read()
        else:
            try:
                text = args.input.read_text(encoding="utf-8")
            except FileNotFoundError:
                raise FileNotFoundError(f"Chart spec file not found: {args.input!r}") from None
            except OSError as error:
                raise ValueError(f"Cannot read chart spec file {args.input!r}: {error}") from None
        try:
            spec = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid chart spec JSON: {error.msg}") from None
        svg = render_chart(spec)
    except (FileNotFoundError, ValueError, ImportError) as error:
        print(f"isis-report: error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - report any rendering failure as exit 1
        print(f"isis-report: failed to render chart: {error}", file=sys.stderr)
        return 1
    if args.output:
        args.output.write_text(svg, encoding="utf-8", newline="\n")
        print(str(args.output))
    else:
        print(svg)
    return 0


def _cmd_qr(args: argparse.Namespace) -> int:
    """Render a QR code from a value (or stdin) to standalone SVG."""
    from isis_report_lib.codes import qr_code

    try:
        value = args.value
        if value == "-":
            value = sys.stdin.read().rstrip("\r\n")
        svg = qr_code(
            value,
            scale=args.scale,
            border=args.border,
            dark=args.dark,
            light=args.light,
            error=args.error,
        )
    except (ValueError, ImportError) as error:
        print(f"isis-report: error: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # noqa: BLE001 - report any QR generation failure as exit 1
        print(f"isis-report: failed to generate QR code: {error}", file=sys.stderr)
        return 1
    if args.output:
        try:
            args.output.write_text(svg, encoding="utf-8", newline="\n")
        except OSError as error:
            print(f"isis-report: error: cannot write {args.output}: {error}", file=sys.stderr)
            return 2
        print(str(args.output))
    else:
        print(svg)
    return 0


def _read_key_file(path: Path, *, require_permissions: bool = False) -> bytes:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise FileNotFoundError(f"Key file not found: {path!r}") from None
    except OSError as e:
        raise ValueError(f"Cannot read key file {path!r}: {e}") from None
    if os.name == "posix" and bool(path.stat().st_mode & 0o077):
        if require_permissions:
            raise ValueError("Key file is readable by group/others; chmod 600 or omit --require-key-permissions.")
        print(
            "warning: key file is readable by group/others; restrict it (chmod 600)",
            file=sys.stderr,
        )
    return data


def _cmd_keygen(args: argparse.Namespace) -> int:
    from isis_report_lib.signing import generate_ed25519_keypair, generate_hmac_key

    try:
        if args.kind == "hmac":
            if args.public_out is not None:
                print("isis-report: error: --public-out only applies to ed25519", file=sys.stderr)
                return 2
            args.output.write_bytes(generate_hmac_key())
        else:
            private_pem, public_pem = generate_ed25519_keypair()
            args.output.write_bytes(private_pem)
            if args.public_out is not None:
                args.public_out.write_bytes(public_pem)
    except (FileNotFoundError, ValueError, ImportError) as e:
        print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    print(str(args.output))
    return 0


def _cmd_sign(args: argparse.Namespace) -> int:
    from isis_report_lib.signing import sign_pdf

    try:
        try:
            pdf = args.input.read_bytes()
        except FileNotFoundError:
            raise FileNotFoundError(f"Input file not found: {args.input}") from None
        signed = sign_pdf(
            pdf,
            _read_key_file(args.key_file, require_permissions=args.require_key_permissions),
            alg=args.alg,
            key_id=args.key_id,
        )
    except (FileNotFoundError, ValueError, ImportError) as e:
        print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    output = args.output or args.input.with_name(f"{args.input.stem}.signed.pdf")
    output.write_bytes(signed)
    print(str(output))
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    from isis_report_lib.signing import verify_pdf

    try:
        try:
            signed = args.input.read_bytes()
        except FileNotFoundError:
            raise FileNotFoundError(f"Input file not found: {args.input}") from None
        info = verify_pdf(
            signed,
            [_read_key_file(path, require_permissions=args.require_key_permissions) for path in args.key_file],
            alg=args.alg,
        )
    except (FileNotFoundError, ValueError, ImportError) as e:
        print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "valid": info.valid,
                    "reason": info.reason,
                    "alg": info.alg,
                    "sha256": info.sha256,
                    "key_id": info.key_id,
                    "issued_at": info.issued_at,
                    "details": info.details,
                }
            )
        )
    else:
        print("VALID" if info.valid else f"INVALID: {info.reason}")
    if info.details.get("warning"):
        print(f"warning: {info.details['warning']}", file=sys.stderr)
    return 0 if info.valid else 1


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.1f} MiB"


def _cmd_structure(args: argparse.Namespace) -> int:
    from isis_report_lib.pdf_processing.structure import inspect_pdf_structure, structure_text

    try:
        pdf = args.input.read_bytes()
    except FileNotFoundError:
        print(f"isis-report: error: Input file not found: {args.input}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"isis-report: error: Cannot read {args.input}: {e}", file=sys.stderr)
        return 2
    password = None
    if args.password_env:
        password = os.environ.get(args.password_env)
        if password is None:
            print("isis-report: error: the --password-env variable is not set", file=sys.stderr)
            return 2
    try:
        tree = inspect_pdf_structure(pdf, password=password)
    except (ValueError, ImportError) as e:
        print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - report any structure inspection failure as exit 1
        print(f"isis-report: failed to inspect the PDF structure: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(tree, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(structure_text(tree))
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    from isis_report_lib.pdf_processing.attachments import extract_pdf_attachment, list_pdf_attachments
    from isis_report_lib.pdf_processing.common import _open_pdf_reader
    from isis_report_lib.pdf_processing.encryption import inspect_pdf_security

    try:
        pdf = args.input.read_bytes()
    except FileNotFoundError:
        print(f"isis-report: error: Input file not found: {args.input}", file=sys.stderr)
        return 2
    except OSError as e:
        print(f"isis-report: error: Cannot read {args.input}: {e}", file=sys.stderr)
        return 2
    password = None
    if args.password_env:
        password = os.environ.get(args.password_env)
        if password is None:
            # Do not echo the variable name: CodeQL treats it as password data.
            print("isis-report: error: the --password-env variable is not set", file=sys.stderr)
            return 2
    try:
        if args.extract is not None:
            if args.output is None:
                raise ValueError("--extract requires -o/--output")
            args.output.write_bytes(extract_pdf_attachment(pdf, args.extract, password=password))
            print(str(args.output))
            return 0
        reader, was_encrypted = _open_pdf_reader(pdf, password)
        attachments = list_pdf_attachments(pdf, password=password)
        security = inspect_pdf_security(pdf, password=password)
    except (ValueError, ImportError) as e:
        print(f"isis-report: error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 - report any inspection failure as exit 1
        print(f"isis-report: failed to inspect the PDF: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(
            json.dumps(
                {
                    "file": str(args.input),
                    "version": reader.pdf_header,
                    "pages": len(reader.pages),
                    "encrypted": was_encrypted,
                    "security": {
                        "encryption": security.encryption,
                        "version": security.version,
                        "revision": security.revision,
                        "key_length": security.key_length,
                        "encrypt_metadata": security.encrypt_metadata,
                        "permissions": security.permissions,
                    },
                    "attachments": [
                        {
                            "name": info.name,
                            "mime_type": info.mime_type,
                            "size": info.size,
                            "description": info.description,
                            "relationship": info.relationship,
                        }
                        for info in attachments
                    ],
                },
                indent=2,
            )
        )
        return 0
    print(f"File: {args.input}")
    print(f"PDF version: {reader.pdf_header}")
    print(f"Pages: {len(reader.pages)}")
    print(f"Encrypted: {'yes (opened with the supplied password)' if was_encrypted else 'no'}")
    if security.encryption:
        details = [
            f"V{security.version}" if security.version is not None else "",
            f"R{security.revision}" if security.revision is not None else "",
        ]
        if security.key_length:
            details.append(f"{security.key_length}-bit key")
        details.append("metadata encrypted" if security.encrypt_metadata else "metadata in clear")
        print(f"Encryption: {security.encryption} ({', '.join(part for part in details if part)})")
        if security.permissions:
            allowed = [name for name, value in security.permissions.items() if value]
            denied = [name for name, value in security.permissions.items() if not value]
            print(f"Permissions allowed: {', '.join(allowed) or 'none'}")
            print(f"Permissions denied: {', '.join(denied) or 'none'}")
    if not attachments:
        print("Attachments: none")
        return 0
    print(f"Attachments ({len(attachments)}):")
    for info in attachments:
        details = [info.mime_type, _human_size(info.size)]
        if info.relationship:
            details.append(info.relationship)
        if info.description:
            details.append(info.description)
        print(f"  - {info.name} ({', '.join(details)})")
    return 0


def _make_preview_server(host: str, port: int, render: Any, version: Any = None) -> Any:
    """Local preview HTTP server; every GET re-renders the report."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - http.server API
            if version is not None and self.path == "/__version":
                body = str(version()).encode()
                content_type = "text/plain; charset=utf-8"
            else:
                body = render()
                content_type = "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            return

    return http.server.ThreadingHTTPServer((host, port), Handler)


def _version_counter(files: Any) -> Any:
    """A callable returning a version that grows when a watched file changes."""
    state: dict[str, Any] = {"version": 0, "mtimes": {}}

    def counter() -> int:
        for path in files():
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            previous = state["mtimes"].get(path)
            if previous is None:
                state["mtimes"][path] = mtime
            elif previous != mtime:
                state["mtimes"][path] = mtime
                state["version"] += 1
        return state["version"]

    return counter


def _cmd_serve(args: argparse.Namespace) -> int:
    limits = _limits_from_args(args)
    version = None

    if args.watch:

        def watched_files() -> list[Path]:
            files = [args.input]
            if args.template_dir is not None and args.template_dir.is_dir():
                files.extend(path for path in args.template_dir.rglob("*") if path.is_file())
            return files

        version = _version_counter(watched_files)
        version()  # record the initial state

    reload_script = (
        "<script>let seen;setInterval(async()=>{const r=await fetch('/__version');const n=await r.text();"
        "if(seen===undefined)seen=n;else if(n!==seen)location.reload()},1000)</script>"
    )

    def render() -> bytes:
        try:
            fmt = _detect_format(args.input, args.input_format)
            payload, _is_json = _load_payload(args.input, fmt, args.delimiter, sheet=args.sheet)
            payload = _apply_locale(payload, args.locale)
            html = render_html(payload, args.template_dir, args.template_name, args.inline_css, limits=limits)
            if args.watch and "</body>" in html:
                html = html.replace("</body>", reload_script + "</body>", 1)
            return html.encode("utf-8")
        except Exception as error:  # noqa: BLE001 - show the error in the preview instead of crashing
            message = escape(str(error))
            return f"<pre style='color:#b00020;font-family:monospace'>isis-report: error: {message}</pre>".encode()

    try:
        server = _make_preview_server(args.host, args.port, render, version)
    except OSError as error:
        print(f"isis-report: error: cannot listen on {args.host}:{args.port}: {error}", file=sys.stderr)
        return 2
    url = f"http://{args.host}:{server.server_address[1]}/"
    print(f"serving {args.input} at {url} (Ctrl+C to stop)")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
    return 0


_INIT_PAYLOAD = """{
  "meta": {"title": "Sales report", "locale": "pt-BR"},
  "layout": {
    "company": {"label": "Company", "format_mask": "str"},
    "orders": {
      "order": {"label": "Order", "format_mask": "int"},
      "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum", "decimal": true},
      "items": {
        "product": {"label": "Product"},
        "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"},
        "price": {"label": "Price", "format_mask": "currency"}
      }
    }
  },
  "data": [
    {
      "company": "ACME",
      "orders": [
        {
          "order": 1,
          "total": 150.0,
          "items": [
            {"product": "Pen", "qty": 2, "price": 25.0},
            {"product": "Notebook", "qty": 5, "price": 20.0}
          ]
        }
      ]
    }
  ]
}
"""

_INIT_TEMPLATE = """{% extends 'tabular.jinja' %}
{% from 'components.jinja' import signature_block %}
{% block content %}
{{ super() }}
{{ signature_block('Prepared by', role='Analyst', date=meta.printed_at) }}
{% endblock %}
"""

_INIT_README = """# My isis-report project

- `payload.json` - an example report payload (meta + layout + data).
- `templates/report.jinja` - a custom template extending the bundled one.

Generate a PDF:

```bash
isis-report generate payload.json -o report.pdf \\
  --template-dir templates --template-name report.jinja
```

Live preview while editing:

```bash
isis-report serve payload.json --open --watch
```
"""


def _init_title(source: Path) -> str:
    title = source.stem.replace("_", " ").replace("-", " ").title().strip()
    return title or "Report"


def _init_sample_value(value: Any) -> Any:
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _infer_init_layout(rows: list[dict[str, Any]]) -> dict[str, Any]:
    first = next((row for row in rows if isinstance(row, dict)), None)
    if first is None:
        return {}
    layout: dict[str, Any] = {}
    for key in first:
        sample = next(
            (row[key] for row in rows if isinstance(row, dict) and row.get(key) is not None),
            None,
        )
        if isinstance(sample, bool):
            mask, alignment = "bool", "left"
        elif isinstance(sample, int):
            mask, alignment = "int", "right"
        elif isinstance(sample, (float, Decimal)):
            mask, alignment = "float", "right"
        elif isinstance(sample, (datetime.date, datetime.datetime)):
            mask, alignment = "date", "left"
        else:
            mask, alignment = "str", "left"
        layout[str(key)] = {
            "label": str(key).replace("_", " ").title(),
            "format_mask": mask,
            "alignment": alignment,
        }
    return layout


def _init_readme_from(source: Path, included: int, total: int) -> str:
    name = source.name
    if included == 0:
        note = "layout inferred; no sample rows included"
    elif total > included:
        note = f"{included} of {total} rows included as a preview"
    else:
        note = f"{included} rows included"
    return f"""# My isis-report project

- `payload.json` - a report payload inferred from `{name}` ({note}).
- `templates/report.jinja` - a custom template extending the bundled one.

Replace `data` with your full dataset (or load it with `from_csv`/`from_parquet`/`from_excel`/`from_json`/`from_jsonl`/`from_markdown`/`from_xml`), then generate a PDF:

```bash
isis-report generate payload.json -o report.pdf \\
  --template-dir templates --template-name report.jinja
```

Live preview while editing:

```bash
isis-report serve payload.json --open --watch
```
"""


def _init_payload_from_source(source: Path, args: argparse.Namespace) -> tuple[str, str]:
    from isis_report_lib.errors import InputError
    from isis_report_lib.inputs import from_csv, from_excel, from_json, from_jsonl, from_markdown, from_parquet, from_xml

    extension = source.suffix.lower().lstrip(".")
    if extension not in ("csv", "parquet", "xlsx", "xlsm", "json", "jsonl", "md", "markdown", "xml"):
        raise InputError(
            f"Unsupported --from extension {extension!r} for {source} (expected csv, parquet, xlsx/xlsm, json, jsonl, md/markdown or xml)",
            field="from",
        )
    if isinstance(args.sample_rows, bool) or not isinstance(args.sample_rows, int) or args.sample_rows < 0:
        raise InputError(
            f"Invalid sample_rows (must be a non-negative integer): {args.sample_rows!r}",
            field="sample_rows",
        )
    if not source.is_file():
        raise InputError(f"Data file not found: {source}", field="from")
    if extension == "csv":
        data_payload = from_csv(source, delimiter=args.delimiter)
    elif extension == "parquet":
        data_payload = from_parquet(source)
    elif extension in ("xlsx", "xlsm"):
        data_payload = from_excel(source, sheet=args.sheet)
    elif extension == "json":
        try:
            loaded = json.loads(source.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise InputError(f"Invalid JSON in {source!r}: {error.msg}", field="json") from None
        except RecursionError:
            raise InputError("JSON input is nested too deeply to parse", field="json") from None
        if isinstance(loaded, dict):
            if any(key in loaded for key in ("meta", "layout", "data", "sections")):
                raise InputError(
                    "init --from expects raw JSON rows, not a full report payload; use the payload file directly with generate or validate",
                    field="from",
                )
            loaded = [loaded]
        if not isinstance(loaded, list) or not all(isinstance(item, dict) for item in loaded):
            raise InputError("JSON input must be a list of row objects or a row object", field="json")
        data_payload = from_json(loaded)
    elif extension == "jsonl":
        data_payload = from_jsonl(source)
    elif extension in ("md", "markdown"):
        data_payload = from_markdown(source)
    else:
        data_payload = from_xml(source)
    rows = data_payload.get("data")
    if not isinstance(rows, list) or not rows:
        raise InputError(f"No data rows found in {source}", field="from")
    sample = [
        {str(key): _init_sample_value(value) for key, value in row.items()} for row in rows[: args.sample_rows] if isinstance(row, dict)
    ]
    payload = {
        "meta": {"title": _init_title(source), "locale": "pt-BR"},
        "layout": _infer_init_layout(rows),
        "data": sample,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    return text, _init_readme_from(source, len(sample), len(rows))


def _cmd_init(args: argparse.Namespace) -> int:
    target = args.directory
    try:
        if args.from_file is not None:
            payload_text, readme_text = _init_payload_from_source(args.from_file, args)
        else:
            payload_text, readme_text = _INIT_PAYLOAD, _INIT_README
    except (OSError, ValueError, ImportError) as error:
        print(f"isis-report: error: {error}", file=sys.stderr)
        return 2
    files = {
        target / "payload.json": payload_text,
        target / "templates" / "report.jinja": _INIT_TEMPLATE,
        target / "README.md": readme_text,
    }
    existing = [str(path) for path in files if path.exists()]
    if existing and not args.force:
        print(f"isis-report: error: already exists (use --force): {', '.join(existing)}", file=sys.stderr)
        return 2
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(str(path))
    return 0


def _cmd_skill(args: argparse.Namespace) -> int:
    from isis_report_lib.skills import agent_skill

    text = agent_skill()
    if args.output:
        args.output.write_text(text, encoding="utf-8")
        print(str(args.output))
    else:
        print(text, end="" if text.endswith("\n") else "\n")
    return 0


def _cmd_migrate(args: argparse.Namespace) -> int:
    """Scan a legacy report file into a starter payload plus a migration inventory."""
    from isis_report_lib.errors import ReportError
    from isis_report_lib.jrxml import jrxml_to_payload

    try:
        data = args.input.read_bytes()
    except FileNotFoundError:
        print(f"isis-report: error: not found: {args.input}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"isis-report: error: cannot read {args.input}: {error}", file=sys.stderr)
        return 2
    try:
        report = jrxml_to_payload(data)
    except ReportError as error:
        suffix = f" ({error.field})" if error.field else ""
        print(f"isis-report: error: {error}{suffix}", file=sys.stderr)
        return 2
    payload = report["payload"]
    inventory = report["inventory"]
    if args.output is not None:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        except OSError as error:
            print(f"isis-report: error: cannot write {args.output}: {error}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps({"payload": payload, "inventory": inventory}, ensure_ascii=False, indent=2))
    elif args.output is not None:
        print(str(args.output))
    else:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    if not args.json:
        print(f"inventory ({len(inventory)}):", file=sys.stderr)
        for item in inventory:
            print(f"  - {item['kind']}: {item['detail']} -- {item['hint']}", file=sys.stderr)
    return 0


_VALIDATE_SUFFIXES = {
    ".json",
    ".jsonl",
    ".toon",
    ".csv",
    ".md",
    ".markdown",
    ".xlsx",
    ".xlsm",
    ".parquet",
    ".xml",
    ".jinja",
}


def _load_any_payload(
    path: Path,
    input_format: str = "auto",
    delimiter: str = ",",
    sheet: str | None = None,
) -> dict[str, Any]:
    """Load a payload from any supported payload input file."""
    from isis_report_lib.inputs import (
        from_csv,
        from_excel,
        from_json,
        from_jsonl,
        from_markdown,
        from_parquet,
        from_xml,
    )
    from isis_report_lib.toon import parse_toon

    fmt = _detect_format(path, input_format)
    if fmt == "json":
        return from_json(path)
    if fmt == "jsonl":
        return from_jsonl(path)
    if fmt == "toon":
        return parse_toon(path.read_text(encoding="utf-8"))
    if fmt == "markdown":
        return from_markdown(path)
    if fmt == "xlsx":
        return from_excel(path, sheet=sheet)
    if fmt == "parquet":
        return from_parquet(path)
    if fmt == "xml":
        return from_xml(path)
    return from_csv(path, delimiter=delimiter)


def _markdown_has_table(path: Path) -> bool:
    """True when a discovered Markdown file contains a GFM table (docs without tables are skipped)."""
    from isis_report_lib.inputs import _markdown_tables

    try:
        return bool(_markdown_tables(path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError):
        return True


def _validate_file(
    path: Path,
    *,
    template_name: str = "tabular.jinja",
    template_dir: Path | None = None,
    limits: dict[str, int] | None = None,
    input_format: str = "auto",
    delimiter: str = ",",
    sheet: str | None = None,
) -> tuple[list[str], dict[str, Any] | None]:
    """Validate one payload or template file; return (problem messages, payload report)."""
    from isis_report_lib.rendering import get_jinja_env
    from isis_report_lib.service import validate_project_summary

    try:
        if path.suffix.lower() == ".jinja":
            env = get_jinja_env(path.parent)
            env.get_template(path.name)
            for dependency in _template_dependencies(env.parse(path.read_text(encoding="utf-8"))):
                env.get_template(dependency)
            return [], None
        payload = _load_any_payload(path, input_format, delimiter, sheet=sheet)
    except ImportError:
        raise
    except Exception as error:  # noqa: BLE001 - report every validation failure
        return [f"{path}: {error}"], None
    report = validate_project_summary(payload, template_name=template_name, template_dir=template_dir, limits=limits)
    if report["valid"]:
        return [], report
    return [f"{path}: {entry['message']}" for entry in report["errors"]], report


def _template_dependencies(ast: Any) -> set[str]:
    """Names of the templates this one extends, includes or imports."""
    from jinja2 import nodes

    names: set[str] = set()
    for child in ast.find_all(nodes.Node):
        target = getattr(child, "template", None)
        if isinstance(child, (nodes.Extends, nodes.Include, nodes.Import, nodes.FromImport)) and isinstance(target, nodes.Const):
            names.add(str(target.value))
    return names


def _cmd_validate(args: argparse.Namespace) -> int:
    from isis_report_lib.service import normalize_limits

    try:
        limits = _limits_from_args(args)
        if limits:
            limits = normalize_limits(limits)
    except ValueError as error:
        print(f"isis-report: error: {error}", file=sys.stderr)
        return 2
    roots = args.paths or [Path(".")]
    files: list[Path] = []
    for root in roots:
        if root.is_dir():
            discovered = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in _VALIDATE_SUFFIXES)
            files.extend(p for p in discovered if p.suffix.lower() not in (".md", ".markdown") or _markdown_has_table(p))
        elif root.is_file():
            files.append(root)
        else:
            print(f"isis-report: error: not found: {root}", file=sys.stderr)
            return 2
    problems: list[str] = []
    summaries = []
    for path in files:
        _progress(args, f"checking {path}")
        try:
            file_problems, report = _validate_file(
                path,
                template_name=args.template_name,
                template_dir=args.template_dir,
                limits=limits,
                input_format=args.input_format,
                delimiter=args.delimiter,
                sheet=args.sheet,
            )
        except ImportError as error:
            print(f"isis-report: error: {error}", file=sys.stderr)
            return 2
        problems.extend(file_problems)
        if report is not None:
            summaries.append({"path": str(path), "summary": report})
    if args.json:
        print(
            json.dumps(
                {"checked": len(files), "problems": problems, "summaries": summaries},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for problem in problems:
            print(f"isis-report: error: {problem}", file=sys.stderr)
        if not problems and not args.quiet:
            print(f"OK: {len(files)} file(s) validated")
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
