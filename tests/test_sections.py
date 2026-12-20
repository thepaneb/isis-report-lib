import importlib.metadata

import pytest

import isis_report_lib.sections as sections
from isis_report_lib import available_sections, generate_csv, register_section, render_html, render_text


@pytest.fixture(autouse=True)
def isolated_registry(monkeypatch):
    monkeypatch.setattr(sections, "_CUSTOM_SECTIONS", {})
    monkeypatch.setattr(sections, "_plugins_loaded", True)


def test_custom_section_is_rendered_and_sanitized():
    def callout(section):
        return (
            '<div class="callout" onclick="evil()"><strong>Note</strong>'
            "<script>alert(1)</script>"
            '<a href="javascript:evil()">bad</a>'
            "<p>Hello</p></div>"
        )

    register_section("callout", callout)
    payload = {
        "meta": {"title": "T"},
        "sections": [{"type": "callout", "title": "Notice", "text": "Hello"}],
    }
    html = render_html(payload)
    assert "Notice" in html
    assert "<strong>Note</strong>" in html
    assert "<p>Hello</p>" in html
    assert "onclick" not in html
    assert "javascript:" not in html
    assert "<script>" not in html
    assert "alert(1)" not in html
    assert "callout" in available_sections()


def test_custom_section_exports_as_text():
    register_section("callout", lambda section: f"<p>{section.get('text', '')}</p>")
    payload = {
        "meta": {"title": "T"},
        "sections": [{"type": "callout", "title": "Notice", "text": "Hello"}],
    }
    assert "Hello" in render_text(payload)
    assert "Hello" in generate_csv(payload)


def test_register_section_validation():
    with pytest.raises(ValueError, match="non-empty string"):
        register_section("", print)
    with pytest.raises(ValueError, match="Invalid section name"):
        register_section("Bad Name", print)
    with pytest.raises(ValueError, match="built-in section"):
        register_section("table", print)
    with pytest.raises(ValueError, match="callable"):
        register_section("callout", "nope")


def test_custom_section_renderer_must_return_html():
    register_section("broken", lambda section: 42)
    with pytest.raises(ValueError, match="must return an HTML string"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "broken"}]})


def test_unknown_section_lists_registered_plugins():
    register_section("callout", lambda section: "<p>x</p>")
    with pytest.raises(ValueError, match=r"Unknown section type.*registered plugin \(callout\)"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "fancy"}]})
    with pytest.raises(ValueError, match="Invalid section type"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": 1}]})


def test_section_entry_points_are_loaded(monkeypatch):
    class Entry:
        name = "badge"

        def load(self):
            return lambda section: f"<span>{section.get('text', '')}</span>"

    class Broken:
        name = "broken"

        def load(self):
            raise ImportError("missing")

    class Clashing:
        name = "table"

        def load(self):
            return lambda section: "clash"

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda group: [Entry(), Broken(), Clashing()])
    monkeypatch.setattr(sections, "_plugins_loaded", False)
    monkeypatch.setattr(sections, "_CUSTOM_SECTIONS", {})
    assert "badge" in available_sections()
    html = render_html({"meta": {"title": "T"}, "sections": [{"type": "badge", "title": "B", "text": "Hi"}]})
    assert "<span>Hi</span>" in html
    registered = available_sections()
    assert "broken" not in registered and "table" not in registered
