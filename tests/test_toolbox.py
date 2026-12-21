"""Toolbox index consistency: every CLI command in toolbox.json exists."""

import argparse
import json
from pathlib import Path

from isis_report_lib.cli import build_parser

TOOLBOX = Path(__file__).resolve().parents[1] / "docs" / "toolbox.json"


def test_toolbox_cli_commands_exist():
    entries = json.loads(TOOLBOX.read_text(encoding="utf-8"))["tools"]
    assert entries
    parser = build_parser()
    subparsers = next(action for action in parser._actions if isinstance(action, argparse._SubParsersAction))
    names = set(subparsers.choices)
    for entry in entries:
        assert entry["id"] and entry["summary"]
        if entry["kind"] != "cli":
            continue
        command = entry["command"].split()[1]
        assert command in names, entry


MARKERS = {
    "api": "from isis_report_lib import Report",
    "action": "uses: thepaneb/isis-report-lib",
    "docker": "docker run",
    "python-migration": "compare_migration_pdfs.py",
}


def test_toolbox_docs_pages_exist():
    root = TOOLBOX.parent
    english = (root / "toolbox.md").read_text(encoding="utf-8")
    portuguese = (root.parent / "docs-pt-br" / "toolbox.md").read_text(encoding="utf-8")
    entries = json.loads(TOOLBOX.read_text(encoding="utf-8"))["tools"]
    for entry in entries:
        marker = MARKERS.get(entry["id"], f"isis-report {entry['id']}")
        assert marker in english, entry["id"]
        assert marker in portuguese, entry["id"]


def test_llms_txt_lists_navigation_and_toolbox():
    llms = (TOOLBOX.parent / "llms.txt").read_text(encoding="utf-8")
    assert llms.startswith("# isis-report-lib\n")
    assert "## Documentation" in llms and "## Toolbox" in llms
    assert "how-to/mcp/" in llms
    for entry in json.loads(TOOLBOX.read_text(encoding="utf-8"))["tools"]:
        assert f"**{entry['id']}**" in llms, entry["id"]
