"""Check that README, docs and the GitHub wiki still cover current features.

The check is intentionally fact-based, not a text diff: it looks for a small,
curated list of public facts that have changed in recent releases (optional
extras, text output, RTL, JSONL, Polars/Arrow/DuckDB, new CLI flags). Missing
facts are reported by file and token; the wiki can be supplied with
``--wiki-dir`` or is cloned into a temporary directory.

Usage::

    python scripts/check_wiki_drift.py --wiki-dir ../isis-report-lib.wiki
    python scripts/check_wiki_drift.py --self-test
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

WIKI_URL = "https://github.com/thepaneb/isis-report-lib.wiki.git"

DOCS_REQUIRED: dict[str, tuple[str, ...]] = {
    "README.md": (
        "from_polars",
        "from_arrow",
        "from_duckdb",
        "from_dbapi",
        "meta.direction",
        "--format text",
        "render_text",
        "JSONL",
        "weasyprint",
        "pdf_ua",
        "pdf_ua2",
        "pdf_a",
        "attachments",
        "encryption",
        "audit_pdf_fonts",
    ),
    "docs/how-to/loading-data.md": (
        "from_polars",
        "from_arrow",
        "from_duckdb",
        "from_dbapi",
    ),
    "docs/how-to/shaping-report.md": (
        "meta.direction",
        "pdf_ua",
        "pdf_ua2",
        "pdf_a",
        "attachments",
        "encryption",
        "audit_pdf_fonts",
    ),
    "docs/how-to/pdf-backends.md": ("weasyprint",),
    "docs/how-to/cli-recipes.md": ("--format text",),
    "docs-pt-br/how-to/loading-data.md": (
        "from_polars",
        "from_arrow",
        "from_duckdb",
        "from_dbapi",
    ),
    "docs-pt-br/how-to/shaping-report.md": (
        "meta.direction",
        "pdf_ua",
        "pdf_ua2",
        "pdf_a",
        "attachments",
        "encryption",
        "audit_pdf_fonts",
    ),
    "docs-pt-br/how-to/pdf-backends.md": ("weasyprint",),
    "docs-pt-br/how-to/cli-recipes.md": ("--format text",),
    "docs/index.md": ("render_text", "[pdf]", "JSONL"),
    "docs/api.md": ("from_polars", "from_arrow", "from_duckdb", "from_dbapi", "render_text", "audit_pdf_fonts"),
}

WIKI_REQUIRED: dict[str, tuple[str, ...]] = {
    "Home.md": ("[pdf]",),
    "Installation.md": ("[pdf]", "[polars]", "[arrow]", "[duckdb]", "[weasyprint]", "Python 3.11"),
    "Output-formats.md": (
        "render_text",
        "[pdf]",
        "--format text",
        "weasyprint",
        "pdf_ua",
        "pdf_ua2",
        "pdf_a",
        "attachments",
        "encryption",
    ),
    "Data-inputs.md": ("from_jsonl", "from_polars", "from_arrow", "from_duckdb", "from_dbapi"),
    "CLI-reference.md": (
        "--version",
        "jsonl",
        "--debug-dir",
        "--format text",
        "--allowed-hosts",
        "--max-rows",
        "keygen",
        "sign",
        "verify",
        "inspect",
    ),
    "Payload-format.md": ("direction", "limits", "watermark", "logo"),
    "Locales-and-formatting.md": ("direction", "rtl"),
    "Sections-and-charts.md": ("image", "toc", "crosstab"),
    "Python-API.md": (
        "render_text",
        "from_polars",
        "from_arrow",
        "from_duckdb",
        "from_dbapi",
        "generate_many",
        "sign_pdf",
        "audit_pdf_fonts",
        "decrypt_pdf",
    ),
    "FAQ.md": ("[pdf]", "jsonl", "debug"),
}


@dataclass(frozen=True)
class Gap:
    path: str
    marker: str


def _missing(root: Path, required: dict[str, tuple[str, ...]], prefix: str) -> list[Gap]:
    gaps: list[Gap] = []
    for name, tokens in required.items():
        path = root / name
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            gaps.extend(Gap(f"{prefix}{name}", marker) for marker in tokens)
            continue
        gaps.extend(Gap(f"{prefix}{name}", marker) for marker in tokens if marker not in text)
    return gaps


def check(repo: Path, wiki: Path) -> list[Gap]:
    """Return every missing docs/wiki fact; an empty list means no drift."""
    return _missing(repo, DOCS_REQUIRED, "") + _missing(wiki, WIKI_REQUIRED, "wiki/")


def _print_gaps(gaps: Sequence[Gap]) -> None:
    for gap in gaps:
        print(f"- {gap.path}: missing `{gap.marker}`")


def _clone_wiki(url: str, destination: Path) -> None:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    git = shutil.which("git")
    if git is None:
        raise FileNotFoundError("git executable not found")
    subprocess.run(  # noqa: S603 - fixed public URL and resolved git executable
        [git, "clone", "--depth", "1", "--quiet", url, str(destination)],
        check=True,
        env=env,
    )


def _self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        wiki = root / "wiki"
        wiki.mkdir()
        for name, tokens in DOCS_REQUIRED.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(tokens), encoding="utf-8")
        for name, tokens in WIKI_REQUIRED.items():
            (wiki / name).write_text("\n".join(tokens), encoding="utf-8")
        if check(root, wiki):
            print("self-test failed: complete fixture reported drift", file=sys.stderr)
            return 1
        (wiki / "Home.md").write_text("no extra marker", encoding="utf-8")
        gaps = check(root, wiki)
        if not any(gap.path == "wiki/Home.md" and gap.marker == "[pdf]" for gap in gaps):
            print("self-test failed: missing fact was not detected", file=sys.stderr)
            return 1
    print("self-test ok")
    return 0


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1], help="project repository root")
    parser.add_argument("--wiki-dir", type=Path, default=None, help="checkout of isis-report-lib.wiki.git")
    parser.add_argument("--wiki-url", default=WIKI_URL, help="wiki remote used when --wiki-dir is omitted")
    parser.add_argument("--json", action="store_true", help="print the gaps as JSON")
    parser.add_argument("--self-test", action="store_true", help="run local fixture checks only")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.self_test:
        return _self_test()
    repo = args.repo.resolve()
    try:
        if args.wiki_dir is not None:
            wiki = args.wiki_dir.resolve()
            if not wiki.is_dir():
                raise FileNotFoundError(f"wiki directory not found: {wiki}")
            gaps = check(repo, wiki)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                wiki = Path(tmp) / "wiki"
                _clone_wiki(args.wiki_url, wiki)
                gaps = check(repo, wiki)
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"drift check failed to read the wiki: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"gaps": [{"path": gap.path, "marker": gap.marker} for gap in gaps]}, indent=2))
    elif gaps:
        print(f"docs/wiki drift: {len(gaps)} gap(s)")
        _print_gaps(gaps)
    else:
        print("docs/wiki drift: OK")
    return 1 if gaps else 0


if __name__ == "__main__":
    raise SystemExit(main())
