"""Bundled agent skill for coding assistants (Agent Skills ``SKILL.md`` format)."""

from __future__ import annotations

from importlib.resources import files


def agent_skill() -> str:
    """Return the bundled ``isis-report`` skill text (Markdown with frontmatter).

    The skill teaches an agent the payload contract, the output formats, the
    PDF options, the security rules and the common pitfalls. It ships inside
    the wheel under ``isis_report_lib/assets/skills/isis-report/SKILL.md``.
    """
    return files("isis_report_lib").joinpath("assets/skills/isis-report/SKILL.md").read_text(encoding="utf-8")
