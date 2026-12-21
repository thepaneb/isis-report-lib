"""Bundled agent skill coverage and cookbook/documentation cross-links."""

import json
from pathlib import Path

from isis_report_lib import agent_skill

ROOT = Path(__file__).resolve().parents[1]


def _read(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_agent_skill_covers_components_validation_migration_facturx_and_diff():
    text = agent_skill()
    needles = (
        "components.jinja",
        "cover",
        "kpi_grid",
        "signature_block",
        "disclaimer",
        "validate_project_summary",
        "validate_payload",
        "--template-dir",
        "--template-name",
        "--max-rows",
        "--max-bytes",
        "--unlimited",
        "isis-report migrate jrxml",
        "diff_payloads",
        "qr_code",
        "--scale",
        "isis-report qr",
        "init my-report --from",
        "FacturX",
        "factur_x",
        "--factur-x",
        "--factur-x-level",
        "--pdf-a",
        "--attach",
        "--user-password-env",
        "--permissions",
        "--reproducible",
        "--sheet",
        "--input-format xlsx",
        "export_docx",
        "docx_options",
        "template_dir",
        "inline_css",
        "interactive",
        "timezone",
        "datetime",
        "meta.style",
        "meta.footer",
        "layout.$footer",
        "agenerate_docx",
        "PDF/A-3b",
        "factur-x.xml",
        "/Data",
        "Factur-X tooling",
        "veraPDF",
        "how-to/cookbook/#ci-validation-gate",
        "how-to/cookbook/#factur-x-hybrid-invoice",
    )
    for needle in needles:
        assert needle in text, needle


def test_agent_skill_docs_describe_new_coverage():
    needles = (
        "components.jinja",
        "cover",
        "kpi_grid",
        "signature_block",
        "disclaimer",
        "validate_payload",
        "validate_project_summary",
        "migrate jrxml",
        "diff_payloads",
        "qr_code",
        "Factur-X",
    )
    for path in ("docs/agent-skill.md", "docs-pt-br/agent-skill.md"):
        text = _read(path)
        for needle in needles:
            assert needle in text, (path, needle)


def test_cookbook_recipes_cover_ci_gate_and_facturx():
    english = _read("docs/how-to/cookbook.md")
    portuguese = _read("docs-pt-br/how-to/cookbook.md")
    for text in (english, portuguese):
        assert "{#ci-validation-gate}" in text
        assert "{#factur-x-hybrid-invoice}" in text
        assert "isis-report validate" in text
        assert "validate_payload" in text
        assert "from isis_report_lib.mcp import handle" in text
        assert "FacturX" in text
        assert "PDF/A-3b" in text
        assert "veraPDF" in text
        assert "isis-report inspect invoice.pdf --json" in text


def test_guides_link_cookbook_recipes():
    for path in (
        "docs/how-to/mcp.md",
        "docs-pt-br/how-to/mcp.md",
        "docs/migration.md",
        "docs-pt-br/migration.md",
        "docs/toolbox.md",
        "docs-pt-br/toolbox.md",
        "docs/agent-skill.md",
        "docs-pt-br/agent-skill.md",
    ):
        text = _read(path)
        assert "cookbook.md#ci-validation-gate" in text, path
        assert "cookbook.md#factur-x-hybrid-invoice" in text, path


def test_toolbox_and_llms_expose_recipe_links():
    entries = {entry["id"]: entry for entry in json.loads(_read("docs/toolbox.json"))["tools"]}
    assert "#ci-validation-gate" in entries["validate"]["summary"]
    assert "#factur-x-hybrid-invoice" in entries["generate"]["summary"]
    assert "#ci-validation-gate" in entries["mcp"]["summary"]
    assert "#factur-x-hybrid-invoice" in entries["mcp"]["summary"]
    llms = _read("docs/llms.txt")
    assert "how-to/cookbook.md#ci-validation-gate" in llms
    assert "how-to/cookbook.md#factur-x-hybrid-invoice" in llms
