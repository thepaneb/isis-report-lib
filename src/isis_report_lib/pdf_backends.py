"""Experimental WeasyPrint PDF backend (no browser, optional dependency).

The Chromium/Playwright path remains the default. Select this backend explicitly
with ``pdf_options={"backend": "weasyprint"}`` or the environment variable
``ISIS_REPORT_PDF_BACKEND=weasyprint``. The report payload never chooses a
backend.

WeasyPrint is a smaller/no-browser renderer. Tagged PDF (``tagged=True``) and
bookmarks from headings (``outline=True``) are supported; page ranges, scale,
Playwright header/footer templates, timeouts, debug dumps, hosted URL fetching
and right-to-left documents are rejected instead of silently ignored. External
resources must be data URIs (the bundled templates already use them).
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote, unquote_to_bytes

from isis_report_lib.errors import PdfOptionError

BACKENDS = ("chromium", "weasyprint")
DEFAULT_BACKEND = "chromium"
DEFAULT_MARGIN = {"top": ".15in", "bottom": ".4in", "left": ".15in", "right": ".15in"}
WEASYPRINT_FIXES = "hr.divider, hr.divider-table { border: 0; border-top: 1px solid #f1f1f1; }"
OUTLINE_OFF = "h1, h2, h3, h4, h5, h6 { bookmark-level: none; }"
_RTL_TAG = re.compile(r"<(?:html|body)\b[^>]*?\bdir\s*=\s*([\"'])\s*rtl\s*\1", re.IGNORECASE)


def _reject_rtl(html: str) -> None:
    if _RTL_TAG.search(html):
        raise PdfOptionError(
            "WeasyPrint backend does not support right-to-left documents (meta.direction='rtl'); use the Chromium backend",
            field="meta.direction",
        )


def resolve_backend(pdf_options: Mapping[str, Any]) -> str:
    """Resolve the backend: explicit ``pdf_options['backend']``, env, Chromium."""
    explicit = pdf_options.get("backend")
    fallback = os.environ.get("ISIS_REPORT_PDF_BACKEND")
    backend = explicit if explicit is not None else (fallback or DEFAULT_BACKEND)
    if not isinstance(backend, str) or backend not in BACKENDS:
        raise PdfOptionError(f"Invalid PDF backend {backend!r} (expected one of: {', '.join(BACKENDS)})", field="backend")
    return backend


def _validate_weasyprint_options(options: Mapping[str, Any]) -> None:
    if options.get("pdf_ua") or options.get("pdf_ua2"):
        raise PdfOptionError(
            "WeasyPrint backend does not support PDF/UA",
            field="pdf_ua2" if options.get("pdf_ua2") else "pdf_ua",
        )
    if options.get("pdf_a"):
        raise PdfOptionError("WeasyPrint backend does not support PDF/A", field="pdf_a")
    if options.get("attachments"):
        raise PdfOptionError("WeasyPrint backend does not support PDF attachments", field="attachments")
    if options.get("factur_x") is not None:
        raise PdfOptionError("WeasyPrint backend does not support Factur-X", field="factur_x")
    if options.get("encryption"):
        raise PdfOptionError("WeasyPrint backend does not support PDF encryption", field="encryption")
    if options.get("reproducible"):
        raise PdfOptionError("WeasyPrint backend does not support reproducible output", field="reproducible")
    if options.get("metadata"):
        raise PdfOptionError("WeasyPrint backend does not support PDF metadata overrides", field="metadata")
    for key in ("page_ranges", "scale", "timeout"):
        if key in options and options.get(key) is not None:
            raise PdfOptionError(f"WeasyPrint backend does not support PDF option {key!r}", field=key)
    if options.get("display_header_footer"):
        raise PdfOptionError("WeasyPrint backend does not support Playwright header/footer templates", field="display_header_footer")
    if options.get("header_template") or options.get("footer_template"):
        raise PdfOptionError(
            "WeasyPrint backend does not support header_template/footer_template",
            field="header_template" if options.get("header_template") else "footer_template",
        )
    if options.get("prefer_css_page_size"):
        raise PdfOptionError("WeasyPrint backend does not support prefer_css_page_size", field="prefer_css_page_size")
    if options.get("print_background") is False:
        raise PdfOptionError("WeasyPrint backend does not support print_background=False", field="print_background")
    width, height = options.get("width"), options.get("height")
    if (width is None) != (height is None):
        raise PdfOptionError("PDF width and height must be provided together", field="width")


def _css_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "\\A ")


def _footer_logo_css() -> str:
    """Return the brand logo as a data-URI CSS image (same SVG as Chromium)."""
    from isis_report_lib.pdf import FOOTER_LOGO

    return f'url("data:image/svg+xml,{quote(FOOTER_LOGO)}")'


def _page_css(options: Mapping[str, Any]) -> str:
    width, height = options.get("width"), options.get("height")
    if width is not None:
        size = f"{width} {height}"
    else:
        size = str(options.get("format", "A4"))
    if options.get("landscape"):
        size += " landscape"
    margin = options.get("margin", DEFAULT_MARGIN)
    if isinstance(margin, dict):
        margin_css = " ".join(str(margin.get(side, DEFAULT_MARGIN[side])) for side in ("top", "right", "bottom", "left"))
    elif isinstance(margin, str) and margin.strip():
        margin_css = margin.strip()
    else:
        raise PdfOptionError("Invalid PDF margin for WeasyPrint (expected a CSS string or a side mapping)", field="margin")
    footer_left = options.get("weasyprint_footer_left")
    footer_style = "font-family: sans-serif; font-size: 10px; color: #6b7280; vertical-align: top; white-space: pre-wrap;"
    footer = (
        f'@bottom-center {{ content: "Page " counter(page) " of " counter(pages); {footer_style} }} '
        '@bottom-right { content: "powered by"; '
        f"background-image: {_footer_logo_css()}; background-repeat: no-repeat; "
        f"background-position: right 24px top; background-size: 28px 28px; "
        f"padding-right: 52px; {footer_style} }}"
    )
    if footer_left:
        footer += f' @bottom-left {{ content: "{_css_string(str(footer_left))}"; padding-left: 0.25in; {footer_style} }}'
    return f"@page {{ size: {size}; margin: {margin_css}; {footer} }}"


def _import_weasyprint():
    try:
        import weasyprint
    except (ImportError, OSError) as exc:
        raise ImportError(
            "WeasyPrint PDF backend requires the 'weasyprint' extra and Pango/GTK: pip install \"isis-report-lib[weasyprint]\""
        ) from exc
    return weasyprint


def _deny_external_urls(url: str, *args: Any, **kwargs: Any):
    if not url.startswith("data:"):
        raise PdfOptionError("WeasyPrint backend blocks external resources; use data URIs", field="url")
    try:
        from weasyprint.urls import URLFetcher
    except (ImportError, OSError):  # older releases / no native libraries: response mapping
        from base64 import b64decode

        header, _, payload = url[5:].partition(",")
        is_base64 = header.endswith(";base64")
        raw = b64decode(payload) if is_base64 else unquote_to_bytes(payload)
        mime_type = header.split(";", 1)[0] or "application/octet-stream"
        return {"string": raw, "mime_type": mime_type}
    return URLFetcher()(url)


def render_weasyprint(
    html: str,
    pdf_options: Mapping[str, Any],
    allowed_hosts: list[str] | tuple[str, ...] | None = None,
    debug_dir: str | os.PathLike[str] | None = None,
) -> bytes:
    """Render HTML to PDF with WeasyPrint (experimental, no browser)."""
    if allowed_hosts:
        raise PdfOptionError("WeasyPrint backend does not support allowed_hosts; external resources are blocked", field="allowed_hosts")
    if debug_dir is not None:
        raise PdfOptionError("WeasyPrint backend does not support debug_dir (Playwright-specific artifacts)", field="debug_dir")
    _validate_weasyprint_options(pdf_options)
    _reject_rtl(html)
    weasyprint = _import_weasyprint()
    css = _page_css(pdf_options)
    page = weasyprint.HTML(string=html, url_fetcher=_deny_external_urls)
    outline = bool(pdf_options.get("outline", False))
    tagged = bool(pdf_options.get("tagged", outline))
    stylesheets = [weasyprint.CSS(string=css), weasyprint.CSS(string=WEASYPRINT_FIXES)]
    if not outline:
        stylesheets.append(weasyprint.CSS(string=OUTLINE_OFF))
    options: dict[str, Any] = {"stylesheets": stylesheets}
    if tagged:
        if "pdf_tags" not in getattr(weasyprint, "DEFAULT_OPTIONS", {}):
            raise PdfOptionError("WeasyPrint backend requires WeasyPrint >= 66 for tagged PDF", field="tagged")
        options["pdf_tags"] = True
    return page.write_pdf(**options)
