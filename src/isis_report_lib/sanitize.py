"""Allow-list HTML sanitization for the ``html`` section.

The content is untrusted, so it is rebuilt from parsed tokens keeping only the
allowed tags and attributes: scripts, event handlers, styles, embedded objects
and network references never reach the output. The content is never logged.
"""

from __future__ import annotations

from html import escape
from html.parser import HTMLParser
from typing import Any

from markupsafe import Markup

ALLOWED_TAGS = frozenset(
    {
        "a",
        "b",
        "blockquote",
        "br",
        "code",
        "div",
        "em",
        "h1",
        "h2",
        "h3",
        "h4",
        "hr",
        "i",
        "li",
        "ol",
        "p",
        "pre",
        "s",
        "span",
        "strong",
        "table",
        "tbody",
        "td",
        "th",
        "thead",
        "tr",
        "u",
        "ul",
    }
)
ALLOWED_ATTRIBUTES: dict[str, frozenset[str]] = {
    "*": frozenset({"title"}),
    "a": frozenset({"href", "title"}),
    "th": frozenset({"colspan", "rowspan", "scope"}),
    "td": frozenset({"colspan", "rowspan"}),
    "ol": frozenset({"start"}),
}
SAFE_URL_PREFIXES = ("http://", "https://", "mailto:")
DROP_CONTENT = frozenset({"applet", "embed", "iframe", "noscript", "object", "script", "style", "svg", "template"})
VOID_TAGS = frozenset({"br", "hr"})


def _clean_attributes(tag: str, attributes: list[tuple[str, str | None]]) -> str:
    """Serialized allow-listed attributes of one tag (values escaped)."""
    allowed = ALLOWED_ATTRIBUTES.get(tag, frozenset()) | ALLOWED_ATTRIBUTES["*"]
    parts = []
    for name, value in attributes:
        if value is None or name not in allowed:
            continue
        if name == "href" and not value.strip().lower().startswith(SAFE_URL_PREFIXES):
            continue
        parts.append(f' {name}="{escape(value)}"')
    return "".join(parts)


class _Sanitizer(HTMLParser):
    """Rebuild the fragment from allow-listed start/end tags and escaped text."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in DROP_CONTENT:
            self.open.append(tag)
            return
        if tag not in ALLOWED_TAGS:
            return
        self.parts.append(f"<{tag}{_clean_attributes(tag, attrs)}>")
        if tag not in VOID_TAGS:
            self.open.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in DROP_CONTENT:
            if tag in self.open:
                while self.open:
                    if self.open.pop() == tag:
                        break
            return
        if tag not in ALLOWED_TAGS or tag in VOID_TAGS or tag not in self.open:
            return
        while self.open:
            candidate = self.open.pop()
            self.parts.append(f"</{candidate}>")
            if candidate == tag:
                break

    def handle_data(self, data: str) -> None:
        if any(tag in DROP_CONTENT for tag in self.open):
            return
        self.parts.append(escape(data))

    def close(self) -> None:
        super().close()
        while self.open:
            tag = self.open.pop()
            if tag not in DROP_CONTENT and tag not in VOID_TAGS:
                self.parts.append(f"</{tag}>")


class _TextCollector(HTMLParser):
    """Collect the visible text of a fragment, skipping dropped content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in DROP_CONTENT:
            self.skip += 1
        elif tag in ("br", "div", "h1", "h2", "h3", "h4", "li", "p", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in DROP_CONTENT:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def sanitize_html(content: Any) -> Markup:
    """Rebuild ``content`` with an allow-list of tags and attributes.

    Returns trusted markup for the template; anything not allow-listed is
    dropped (the text of unknown tags is kept, dropped elements lose their
    content). Raises ``ValueError`` for non-string input.
    """
    if not isinstance(content, str):
        raise ValueError(f"Invalid HTML content (must be a string): {type(content).__name__}")
    parser = _Sanitizer()
    parser.feed(content)
    parser.close()
    return Markup("".join(parser.parts))  # noqa: S704 - rebuilt from allow-listed tokens; nosemgrep: isis-markup-outside-charts, explicit-unescape-with-markup


def html_to_text(content: Any) -> str:
    """Plain text of an HTML fragment (tags dropped, entities decoded)."""
    if not isinstance(content, str):
        raise ValueError(f"Invalid HTML content (must be a string): {type(content).__name__}")
    collector = _TextCollector()
    collector.feed(content)
    collector.close()
    return "".join(collector.parts).strip()
