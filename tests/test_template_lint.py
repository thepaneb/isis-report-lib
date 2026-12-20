"""Template lint tests (static variables vs rendering context)."""

import json

import pytest

from isis_report_lib import TemplateError, TemplateLint, lint_template
from isis_report_lib.cli import main


def test_lint_bundled_templates_are_clean():
    for name in ("tabular.jinja", "sections.jinja", "base.jinja", "components.jinja", "interactive.jinja"):
        lint = lint_template(name)
        assert isinstance(lint, TemplateLint)
        assert lint.unknown_variables == [], name
    tabular = lint_template("tabular.jinja")
    assert "dataset" in tabular.variables and "meta" in tabular.variables
    assert tabular.variables == sorted(tabular.variables)


def test_lint_custom_template_reports_unknown_and_ignores_locals(tmp_path):
    template = tmp_path / "mystery.jinja"
    template.write_text(
        "{% set local = 1 %}{% macro show(x) %}{{ x }}{% endmacro %}"
        "{{ local }}{{ show(meta.title) }}{{ dataset.groups }}{{ mystery }}{{ rowstyle }}{{ range(2) }}",
        encoding="utf-8",
    )
    lint = lint_template("mystery.jinja", tmp_path, {"title": "T"})
    assert lint.unknown_variables == ["mystery"]
    assert "dataset" in lint.variables and "mystery" in lint.variables
    assert "local" not in lint.variables and "x" not in lint.variables
    assert TemplateLint([], []) == TemplateLint([], [])


def test_lint_follows_imports_and_inheritance(tmp_path):
    (tmp_path / "parent.jinja").write_text("{{ secret }}<div>{% block body %}{% endblock %}</div>", encoding="utf-8")
    (tmp_path / "child.jinja").write_text(
        "{% extends 'parent.jinja' %}{% from 'components.jinja' import disclaimer %}"
        "{% block body %}{{ super() }}{{ disclaimer('x') }}{% endblock %}",
        encoding="utf-8",
    )
    lint = lint_template("child.jinja", tmp_path)
    assert lint.unknown_variables == ["secret"]
    assert "disclaimer" not in lint.unknown_variables and "super" not in lint.unknown_variables


def test_lint_syntax_and_resolution_errors(tmp_path):
    broken = tmp_path / "broken.jinja"
    broken.write_text("{% if %}", encoding="utf-8")
    with pytest.raises(TemplateError, match="syntax error"):
        lint_template("broken.jinja", tmp_path)
    with pytest.raises(TemplateError, match="not found"):
        lint_template("absent.jinja")
    with pytest.raises(TemplateError, match="Template directory not found"):
        lint_template("tabular.jinja", tmp_path / "missing-dir")


def test_cli_lint_text_json_input_and_template_dir(tmp_path, capsys, monkeypatch):
    assert main(["lint", "tabular.jinja"]) == 0
    out = capsys.readouterr().out
    assert "template: tabular.jinja" in out and "unknown: none" in out and "variables: " in out

    custom = tmp_path / "mystery.jinja"
    custom.write_text("{{ meta.title }} {{ oops }}", encoding="utf-8")
    assert main(["lint", str(custom)]) == 1
    out = capsys.readouterr().out
    assert "template: mystery.jinja" in out
    assert "variables: meta, oops" in out
    assert "unknown: oops" in out

    assert main(["lint", str(custom), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report == {"template": "mystery.jinja", "variables": ["meta", "oops"], "unknown_variables": ["oops"]}

    valid = tmp_path / "valid.jinja"
    valid.write_text("{{ meta.title }}", encoding="utf-8")
    payload = tmp_path / "payload.json"
    payload.write_text(json.dumps({"meta": {"title": "T"}, "data": []}), encoding="utf-8")
    assert main(["lint", str(valid), "--input", str(payload)]) == 0
    assert "unknown: none" in capsys.readouterr().out

    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "named.jinja").write_text("{{ dataset.groups }}", encoding="utf-8")
    assert main(["lint", "named.jinja", "--template-dir", str(templates)]) == 0
    assert "unknown: none" in capsys.readouterr().out

    bad = tmp_path / "bad.jinja"
    bad.write_text("{% if %}", encoding="utf-8")
    assert main(["lint", str(bad)]) == 2
    assert "syntax error" in capsys.readouterr().err
    assert main(["lint", "absent.jinja"]) == 2
    assert "not found" in capsys.readouterr().err
    assert main(["lint", str(valid), "--input", str(tmp_path / "missing.json")]) == 2
    assert "not found" in capsys.readouterr().err

    from isis_report_lib import rendering

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(rendering, "lint_template", boom)
    assert main(["lint", str(valid)]) == 1
    assert "failed to lint template: boom" in capsys.readouterr().err
