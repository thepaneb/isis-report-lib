"""Run an axe-core accessibility audit over a rendered report.

Usage: ``python scripts/check_a11y.py [payload.json]``

Renders the payload to HTML, loads it in headless Chromium (Playwright) and runs
axe-core. axe is not a Python dependency: it is fetched through Playwright's
request context from the pinned CDN URL and verified against a SHA-256 before
injection, so the audit is reproducible and nothing is redistributed. The
command fails when axe reports violations, so CI can run it as an accessibility
gate.

Requires the ``[pdf]`` extra (Playwright + Chromium).
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

DEFAULT_PAYLOAD = Path(__file__).parent.parent / "demo" / "payload.json"
AXE_URL = "https://cdn.jsdelivr.net/npm/axe-core@4.14.1/axe.min.js"
AXE_SHA256 = "29348999450cdf2849a8e70b7912fc2da85a849da39c0d0d5394f51d4a9ed95c"
AXE_RUN = "async () => await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa']}})"


def _axe_source(page: Any) -> str:
    """Fetch axe-core through Playwright and verify it against the pinned SHA-256."""
    data = page.request.get(AXE_URL).body()
    digest = hashlib.sha256(data).hexdigest()
    if digest != AXE_SHA256:
        raise ValueError(f"axe-core hash mismatch: {digest} != {AXE_SHA256}")
    return data.decode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run axe-core over a rendered report.")
    parser.add_argument("payload", type=Path, nargs="?", default=DEFAULT_PAYLOAD, help="payload JSON file")
    parser.add_argument("--json", action="store_true", help="print the raw axe result as JSON")
    args = parser.parse_args()

    from playwright.sync_api import sync_playwright

    from isis_report_lib import render_html

    payload = json.loads(args.payload.read_text(encoding="utf-8"))
    html = render_html(payload)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = browser.new_page()
            source = _axe_source(page)
            page.set_content(html)
            page.add_script_tag(content=source)
            results = page.evaluate(AXE_RUN)
        finally:
            browser.close()

    violations = results.get("violations", [])
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    if violations:
        print(f"{len(violations)} axe violation(s):", file=sys.stderr)
        for violation in violations:
            print(f"- {violation['id']} ({violation['impact']}): {violation['help']}", file=sys.stderr)
        return 1
    print(f"axe: no accessibility violations ({len(results.get('passes', []))} rules passed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
