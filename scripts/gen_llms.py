#!/usr/bin/env python3
"""Generate docs/llms.txt (LLM crawler index) from the Zensical nav and toolbox JSON."""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "llms.txt"
EN_BASE = "https://thepaneb.github.io/isis-report-lib/"


def _flatten_nav(entries: Any, prefix: str = "") -> list[tuple[str, str]]:
    links: list[tuple[str, str]] = []
    if not isinstance(entries, list):
        return links
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for title, value in entry.items():
            if isinstance(value, str):
                if value.startswith("http"):
                    url = value
                else:
                    clean = value.split("#", 1)[0]
                    base = prefix or EN_BASE
                    if clean == "index.md":
                        url = base
                    elif clean.endswith("/index.md"):
                        url = base + clean[: -len("index.md")]
                    elif clean.endswith(".md"):
                        url = base + clean[:-3].rstrip("/") + "/"
                    else:
                        url = base + clean
                links.append((str(title), url))
            elif isinstance(value, list):
                links.extend(_flatten_nav(value, prefix))
    return links


def render() -> str:
    config = tomllib.loads((ROOT / "zensical.toml").read_text(encoding="utf-8"))
    nav = config["project"]["nav"]
    lines = [
        "# isis-report-lib",
        "",
        "> Python library for tabular PDF reports with hierarchical layouts, Jinja2 rendering and Playwright PDF.",
        "",
        "## Documentation",
        "",
    ]
    for title, url in _flatten_nav(nav, EN_BASE):
        lines.append(f"- [{title}]({url})")
    pt_config = tomllib.loads((ROOT / "zensical.pt-br.toml").read_text(encoding="utf-8"))
    pt_base = EN_BASE + "pt-br/"
    lines += ["", "## Documenta\u00e7\u00e3o (PT-BR)", ""]
    for title, url in _flatten_nav(pt_config["project"]["nav"], pt_base):
        if url.startswith(EN_BASE + "pt-br/") or url.startswith("http"):
            lines.append(f"- [{title}]({url})")
        else:
            lines.append(f"- [{title}]({pt_base}{url[len(EN_BASE) :]})")
    tools = json.loads((ROOT / "docs" / "toolbox.json").read_text(encoding="utf-8"))["tools"]
    lines += ["", "## Toolbox", ""]
    for tool in tools:
        summary = str(tool["summary"]).replace("\n", " ")
        lines.append(f"- **{tool['id']}**: {tool['command'].replace(chr(10), ' ')} - {summary}")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when docs/llms.txt is stale")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != text:
            print("docs/llms.txt is stale; run python scripts/gen_llms.py", file=sys.stderr)
            return 1
        print("docs/llms.txt is up to date")
        return 0
    OUTPUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
