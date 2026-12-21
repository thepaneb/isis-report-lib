"""Shared Playwright browser pool (singleton) reused across generations.

Playwright is imported lazily: HTML, XLSX, CSV and text exports stay
browser-free. PDF generation requires the optional ``[pdf]`` extra and raises
an :class:`ImportError` with the install hint when it is missing.

Call :func:`close_browser` when shutting down long-lived processes. The pool
is bound to an event loop: state owned by a foreign/closed loop is abandoned,
never awaited (cross-loop close hangs on Linux).
"""

from __future__ import annotations

import asyncio
import os
import tempfile
from collections.abc import Callable, Iterable
from html import escape
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict
from urllib.parse import urlsplit

from isis_report_lib.errors import PdfOptionError
from isis_report_lib.logging_utils import get_logger, log_value
from isis_report_lib.pdf_backends import render_weasyprint, resolve_backend
from isis_report_lib.pdf_metadata import apply_pdf_metadata
from isis_report_lib.pdf_options import _normalize_factur_x

if TYPE_CHECKING:
    from playwright.async_api import Browser, BrowserContext, Playwright, Route

logger = get_logger()

PLAYWRIGHT_HINT = (
    'PDF generation requires Playwright. Install it with `pip install "isis-report-lib[pdf]"` and run `playwright install chromium`.'
)

DEBUG_HTML_NAME = "report.html"
DEBUG_PNG_NAME = "report.png"
DEBUG_TRACE_NAME = "trace.zip"
DEBUG_MAX_BYTES = 50 * 1024 * 1024


def _import_async_playwright() -> Callable[[], Any]:
    """Import the Playwright entry point lazily (PDF path only)."""
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise ImportError(PLAYWRIGHT_HINT) from exc
    return async_playwright


def validate_debug_dir(debug_dir: str | Path) -> Path:
    """Validate/create the opt-in PDF debug directory."""
    if not str(debug_dir).strip():
        raise PdfOptionError("PDF debug directory must be a non-empty path", field="debug_dir")
    path = Path(debug_dir).expanduser()
    if path.exists() and not path.is_dir():
        raise PdfOptionError(f"PDF debug directory is not a directory: {path}", field="debug_dir")
    try:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError as exc:
        raise PdfOptionError(f"Cannot create PDF debug directory {path}: {exc}", field="debug_dir") from exc
    return path


def _debug_temp(directory: Path, suffix: str) -> Path:
    fd, name = tempfile.mkstemp(dir=directory, prefix=".isis-report-", suffix=suffix)
    os.close(fd)
    return Path(name)


def _check_debug_size(path: Path, label: str) -> None:
    if path.stat().st_size > DEBUG_MAX_BYTES:
        raise PdfOptionError(f"PDF debug {label} artifact exceeds {DEBUG_MAX_BYTES} bytes", field="debug_dir")


_playwright_ctx = None
_playwright: Playwright | None = None
_browser: Browser | None = None
_context: BrowserContext | None = None
_owner_loop: asyncio.AbstractEventLoop | None = None
_lock = asyncio.Lock()


FOOTER_STRINGS = {
    # language -> (printed-label, page-label, of-label). "powered by" stays
    # untranslated: it is the brand lockup, like the logo next to it. Unknown
    # languages fall back to English.
    "pt": ("Impresso em", "Página", "de"),
    "en": ("Printed on", "Page", "of"),
    "es": ("Impreso el", "Página", "de"),
    "fr": ("Imprimé le", "Page", "sur"),
    "de": ("Gedruckt am", "Seite", "von"),
    "it": ("Stampato il", "Pagina", "di"),
    "nl": ("Afgedrukt op", "Pagina", "van"),
}

FOOTER_LOGO = (
    '<svg width="28" height="28" viewBox="0 0 86 86" fill="none" xmlns="http://www.w3.org/2000/svg" style="vertical-align:middle">'
    '<path d="M27.3331 25.9999C22.9331 27.8666 18.2665 29.3332 17.0665 29.3332C15.7332 29.3332 14.6665 30.2666 14.6665 31.4666C14.6665 33.9999 19.8665 33.0666 28.5331 29.1999C35.5998 25.9999 44.9331 25.9999 52.133 29.3332C55.733 30.9332 58.533 31.3332 59.1997 30.6666C60.7997 29.0666 60.7997 29.0666 52.3997 25.5999C43.4664 21.8666 37.1997 21.9999 27.3331 25.9999Z" fill="#0A2F46"/>'
    '<path d="M64.7998 23.8666C62.9331 24.5333 62.6664 25.1999 63.7331 25.8666C64.9331 26.5332 62.9331 29.7332 57.3331 35.9999C50.3998 43.7332 48.7998 45.0665 46.7998 43.7332C44.9332 42.5332 43.1998 43.7332 36.2665 50.5332C28.7999 58.1331 27.5999 58.7998 23.0666 58.3998C18.7999 58.1331 17.8666 57.4665 17.5999 54.6665C17.1999 51.8665 17.3333 51.7332 19.1999 53.1998C21.3333 55.0665 25.3332 54.3998 25.3332 52.1331C25.3332 49.5998 21.3333 46.9332 18.5333 47.5998C15.0666 48.5332 13.3333 53.0665 14.9333 57.3331C16.5333 61.4664 18.2666 62.6664 23.4666 62.6664C27.7332 62.6664 35.3332 57.8665 41.1999 51.4665C44.1332 48.3998 44.6665 48.2665 46.6665 49.9998C48.6665 51.7331 49.7332 50.9332 58.1331 41.3332C63.1998 35.4665 68.2664 30.7999 69.3331 31.0666C70.6664 31.1999 71.4664 29.9999 71.7331 26.9332C72.1331 22.3999 70.3997 21.5999 64.7998 23.8666Z" fill="#0A2F46"/>'
    '<path d="M27.9998 32.6666C23.9998 34.3999 19.3332 35.8666 17.7332 35.9999C13.7332 35.9999 13.5999 39.9999 17.4665 39.9999C19.0665 39.9999 23.8665 41.5999 28.1331 43.4665C33.0665 45.7332 36.7998 46.6665 38.2664 45.9999C40.2664 45.1999 40.2664 44.9332 38.6664 44.3999C37.5998 43.9999 33.9998 42.5332 30.6665 41.0665L24.6665 38.3999L29.9998 35.8666C35.3331 33.4666 35.3331 33.4666 35.9998 36.2666C37.0664 40.3999 40.6664 42.2665 43.1997 40.1332C44.3997 39.0665 45.3331 37.1999 45.3331 35.8666C45.3331 33.4666 45.5997 33.4666 49.8664 35.1999C54.133 36.9332 55.9997 36.7999 55.9997 34.5332C55.9997 32.7999 45.3331 29.3333 40.2664 29.3333C37.5998 29.4666 31.9998 30.9332 27.9998 32.6666ZM41.5998 36.2666C39.5998 38.2666 38.1331 36.7999 39.1998 33.8666C39.8664 32.1332 40.3998 31.8666 41.5998 33.0666C42.7997 34.2666 42.7997 35.0666 41.5998 36.2666ZM52.133 50.5332C49.3331 54.3998 48.2664 61.3331 50.3997 61.3331C51.5997 61.3331 60.533 50.6665 59.8663 50.2665C59.5997 49.9998 58.3997 49.1998 57.0664 48.2665C55.1997 46.7999 54.533 47.1999 52.133 50.5332Z" fill="#0A2F46"/>'
    "</svg>"
)


def footer_labels(locale: str | None) -> tuple[str, str, str]:
    """(printed, page, of) footer labels for the locale, English when unsupported."""
    language = (locale or "").replace("_", "-").split("-")[0].lower()
    return FOOTER_STRINGS.get(language, FOOTER_STRINGS["en"])


def default_footer(
    printed_at: str | None = None,
    locale: str = "pt-BR",
    footer: str | Iterable[str] | None = None,
) -> str:
    """Build the PDF page footer: timestamp left, page count center, brand right.

    ``footer`` adds escaped static lines above the standard row; newlines in a
    string create separate lines. Without ``footer`` the template is unchanged.
    """
    printed_label, page_label, of_label = footer_labels(locale)
    date_html = f"<span>{printed_label} {printed_at}</span>" if printed_at else "<span></span>"
    standard = (
        '<div style="width:100%;font-size:10px;display:flex;'
        'justify-content:space-between;align-items:center;padding:0 .4in;">'
        f"{date_html}"
        f"<span>{page_label} <span class='pageNumber'></span> {of_label} <span class='totalPages'></span></span>"
        f"<span>powered by {FOOTER_LOGO}</span></div>"
    )
    lines = list(footer.splitlines()) if isinstance(footer, str) else list(footer or [])
    if not lines:
        return standard
    escaped = "<br>".join(escape(str(line), quote=False) for line in lines)
    extra = (
        '<div style="width:100%;font-size:10px;line-height:1.35;padding:.1in .4in 0;box-sizing:border-box;">'
        f'<div style="white-space:pre-wrap;">{escaped}</div></div>'
    )
    return (
        '<div style="width:100%;font-size:10px;padding:0;box-sizing:border-box;">'
        f"{extra}"
        '<div style="width:100%;display:flex;justify-content:space-between;align-items:center;padding:0 .4in;">'
        f"{date_html}"
        f"<span>{page_label} <span class='pageNumber'></span> {of_label} <span class='totalPages'></span></span>"
        f"<span>powered by {FOOTER_LOGO}</span></div></div>"
    )


DEFAULT_FOOTER = default_footer()
DEFAULT_MARGIN = {"top": ".15in", "bottom": ".4in", "left": ".15in", "right": ".15in"}


class PdfOptions(TypedDict, total=False):
    """Keyword options accepted by ``pdf_options`` (see :func:`get_pdf_from_html`).

    Every key is optional; unsupported or conflicting combinations raise
    ``ValueError`` (``PdfOptionError``).
    """

    # page geometry
    format: str
    landscape: bool
    margin: dict[str, str] | str
    width: float | str
    height: float | str
    scale: float
    page_ranges: str
    prefer_css_page_size: bool
    # content and rendering
    print_background: bool
    display_header_footer: bool
    header_template: str
    footer_template: str
    timeout: float
    backend: str
    # PDF features (Chromium backend)
    outline: bool
    tagged: bool
    pdf_ua: bool
    pdf_ua2: bool
    pdf_a: str
    attachments: list[dict[str, Any]]
    encryption: dict[str, Any]
    metadata: dict[str, str]
    factur_x: Any


def validate_allowed_hosts(allowed_hosts: list[str] | tuple[str, ...] | None) -> list[str] | None:
    """Fail closed on malformed network policy: bare hostnames (DNS/IPv4), no URLs or wildcards."""
    if allowed_hosts is None:
        return None
    if isinstance(allowed_hosts, str) or not isinstance(allowed_hosts, (list, tuple)):
        raise PdfOptionError(f"Invalid allowed_hosts (must be a list of bare hostnames): {allowed_hosts!r}", field="allowed_hosts")
    cleaned: list[str] = []
    for entry in allowed_hosts:
        if not isinstance(entry, str) or not entry.strip():
            raise PdfOptionError(f"Invalid allowed_hosts entry (must be a non-empty hostname): {entry!r}", field="allowed_hosts")
        host = entry.strip().lower().rstrip(".")
        if not host or host.startswith(".") or "*" in host or any(char in host for char in "/:@?#") or any(char.isspace() for char in host):
            raise PdfOptionError(
                f"Invalid allowed_hosts entry (bare hostname, no scheme/port/path/wildcard): {entry!r}",
                field="allowed_hosts",
            )
        cleaned.append(host)
    return cleaned


def is_host_allowed(url: str, allowed_hosts: list[str] | tuple[str, ...] | None) -> bool:
    """Pure predicate for outbound requests: only http(s) is gated.

    Non-network schemes (``data:``, ``blob:``, ``file:``...) always pass;
    http(s) passes only for allow-listed hostnames (exact, case-insensitive).
    ``None``/empty allow-list denies all network traffic.
    """
    try:
        parts = urlsplit(url)
        scheme = parts.scheme.lower()
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:  # malformed URL (e.g. bad IPv6): deny
        return False
    if scheme not in ("http", "https"):
        return True
    if not allowed_hosts:
        return False
    allowed = {entry.strip().lower().rstrip(".") for entry in allowed_hosts}
    return host in allowed and bool(host)


async def _guard_outbound(route: Route, allowed_hosts: list[str] | None) -> None:
    """Playwright route handler: continue listed hosts, abort everything else network-bound."""
    if is_host_allowed(route.request.url, allowed_hosts):
        await route.continue_()
        return
    try:
        host = urlsplit(route.request.url).hostname or "?"
    except ValueError:
        host = "?"
    logger.warning("Blocked outbound request to %s (not in allowed_hosts).", log_value(host))
    await route.abort()


def _browser_usable() -> bool:
    """True when the browser exists, belongs to the current loop and is connected."""
    if _browser is None:
        return False
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:  # pragma: no cover - always called with a running loop
        return False
    if _owner_loop is not running:
        return False
    try:
        return _browser.is_connected()
    except Exception:
        return False


async def _reset_unlocked() -> None:
    """Close and clear the browser/Playwright without acquiring the lock (caller holds it).

    Critical rule: never await objects owned by another event loop (it can hang
    forever on Linux, even under ``wait_for``). Foreign/closed-loop state is
    abandoned; only same-loop state is closed, with a timeout.
    """

    async def _close_quietly(coro, label: str) -> None:
        try:
            await asyncio.wait_for(coro, timeout=10)
        except Exception:
            logger.warning("Failed to close %s during pool reset; abandoning.", log_value(label))

    global _playwright_ctx, _playwright, _browser, _context, _owner_loop
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:  # pragma: no cover - always called with a running loop
        running = None
    same_loop = running is not None and _owner_loop is running

    if _context is not None:
        if same_loop:
            await _close_quietly(_context.close(), "browser context")
        _context = None
    if _browser is not None:
        if same_loop:
            await _close_quietly(_browser.close(), "browser")
        else:
            logger.warning("Abandoning browser from another event loop without closing (avoids deadlock).")
        _browser = None
    if _playwright_ctx is not None:
        if same_loop:
            await _close_quietly(_playwright_ctx.__aexit__(None, None, None), "playwright")
        _playwright_ctx = None
        _playwright = None
    _owner_loop = None


async def ensure_browser(headless: bool = True) -> None:
    """Ensure the shared browser is started (idempotent).

    If the browser belongs to a different/closed event loop (e.g. test suites
    creating one loop per test), it is recreated on the current loop.

    Pages render with JavaScript disabled: reports are static documents, and
    executing page scripts would let report data run code in the server-side
    browser (XSS/SSRF) or stall generation.

    Raises:
        ImportError: If the optional ``[pdf]`` extra is not installed.
    """
    global _playwright_ctx, _playwright, _browser, _context, _owner_loop
    async with _lock:
        if _browser_usable():
            return
        await _reset_unlocked()
        _playwright_ctx = _import_async_playwright()()
        _playwright = await _playwright_ctx.__aenter__()
        _browser = await _playwright.chromium.launch(headless=headless)
        _context = await _browser.new_context(java_script_enabled=False, service_workers="block")
        _owner_loop = asyncio.get_running_loop()


async def _configure_page(page: Any, allowed_hosts: list[str] | tuple[str, ...] | None) -> None:
    """Attach the per-page network allow-list guard."""
    allowed = validate_allowed_hosts(allowed_hosts)

    async def _guard(route: Route) -> None:
        try:
            await _guard_outbound(route, allowed)
        except Exception:
            logger.exception("Egress guard failed; aborting request (fail closed).")
            try:
                await route.abort()
            except Exception:
                logger.warning("Could not abort request after guard failure.")

    await page.route("**/*", _guard)


async def new_page(allowed_hosts: list[str] | tuple[str, ...] | None = None):
    """Return a new Page from the shared browser (close it with ``await page.close()``).

    Outbound http(s) is denied unless the host is allow-listed (page-scoped
    routing, so concurrent reports keep independent policies).
    """
    await ensure_browser()
    if _context is None:
        raise RuntimeError("Browser context is not initialized")
    page = await _context.new_page()
    await _configure_page(page, allowed_hosts)
    return page


def _valid_pdf_size(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return value > 0
    return isinstance(value, str) and bool(value.strip())


def _normalize_pdf_options(kwargs: dict[str, Any]) -> tuple[dict[str, Any], float | None]:
    """Validate and translate the supported PDF options into ``page.pdf`` kwargs."""
    timeout = kwargs.get("timeout")
    if timeout is not None:
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise PdfOptionError("Invalid PDF timeout (expected a positive number of milliseconds)", field="timeout")
        timeout = float(timeout)

    scale = kwargs.get("scale")
    if scale is not None:
        if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not 0.1 <= scale <= 2:
            raise PdfOptionError("Invalid PDF scale (expected a number between 0.1 and 2)", field="scale")
        scale = float(scale)

    page_ranges = kwargs.get("page_ranges")
    if page_ranges is not None:
        if not isinstance(page_ranges, str) or not page_ranges.strip():
            raise PdfOptionError("Invalid PDF page_ranges (expected a non-empty string such as '1-3,5')", field="page_ranges")
        page_ranges = page_ranges.strip()

    print_background = kwargs.get("print_background", True)
    if not isinstance(print_background, bool):
        raise PdfOptionError("Invalid PDF print_background (expected a boolean)", field="print_background")

    width = kwargs.get("width")
    height = kwargs.get("height")
    if (width is None) != (height is None):
        raise PdfOptionError("PDF width and height must be provided together", field="width")
    if width is not None:
        if not _valid_pdf_size(width) or not _valid_pdf_size(height):
            raise PdfOptionError("Invalid PDF width/height (expected a positive number or CSS length)", field="width")
        width = width.strip() if isinstance(width, str) else width
        height = height.strip() if isinstance(height, str) else height

    outline = kwargs.get("outline", False)
    pdf_ua = kwargs.get("pdf_ua", False)
    pdf_ua2 = kwargs.get("pdf_ua2", False)
    if not isinstance(pdf_ua, bool):
        raise PdfOptionError("Invalid pdf_ua/pdf_ua2 flag (expected booleans)", field="pdf_ua")
    if not isinstance(pdf_ua2, bool):
        raise PdfOptionError("Invalid pdf_ua/pdf_ua2 flag (expected booleans)", field="pdf_ua2")
    if pdf_ua and pdf_ua2:
        raise PdfOptionError("pdf_ua (PDF/UA-1) and pdf_ua2 (PDF/UA-2) cannot be combined", field="pdf_ua2")
    if pdf_ua or pdf_ua2:
        if kwargs.get("footer_template") or kwargs.get("header_template"):
            raise PdfOptionError(
                "PDF/UA does not support header/footer templates",
                field="header_template" if kwargs.get("header_template") else "footer_template",
            )
        if kwargs.get("tagged") is False:
            raise PdfOptionError("PDF/UA requires tagged=True", field="tagged")
        display_header_footer = False
        tagged = True
    else:
        display_header_footer = kwargs.get("display_header_footer", True)
        tagged = kwargs.get("tagged", outline)
    options: dict[str, Any] = {
        "display_header_footer": display_header_footer,
        "header_template": kwargs.get("header_template", ""),
        "footer_template": kwargs.get("footer_template", DEFAULT_FOOTER),
        "margin": kwargs.get("margin", DEFAULT_MARGIN),
        "landscape": kwargs.get("landscape", False),
        "outline": outline,
        # Chromium only emits the outline for a tagged document.
        "tagged": tagged,
        "prefer_css_page_size": kwargs.get("prefer_css_page_size", False),
        "print_background": print_background,
    }
    if width is not None:
        # Explicit width/height define the page; ``format`` would conflict.
        options["width"] = width
        options["height"] = height
    else:
        options["format"] = kwargs.get("format", "A4")
    if page_ranges is not None:
        options["page_ranges"] = page_ranges
    if scale is not None:
        options["scale"] = scale
    return options, timeout


def _log_pdf_console(message: Any) -> None:
    logger.debug(
        "PDF console (%s): %s",
        log_value(getattr(message, "type", "")),
        log_value(getattr(message, "text", "")),
    )


def _log_pdf_pageerror(error: Any) -> None:
    logger.warning("PDF page error: %s", log_value(error))


def _log_pdf_requestfailed(request: Any) -> None:
    parts = urlsplit(str(getattr(request, "url", "")))
    target = f"{parts.scheme}://{parts.netloc}{parts.path}" if parts.scheme in {"http", "https"} else parts.scheme
    logger.debug(
        "PDF request failed (%s): %s",
        log_value(getattr(request, "resource_type", "")),
        log_value(target),
    )


def _attach_pdf_logs(page: Any) -> None:
    page.on("console", _log_pdf_console)
    page.on("pageerror", _log_pdf_pageerror)
    page.on("requestfailed", _log_pdf_requestfailed)


async def _load_html(page: Any, html: str, timeout: float | None) -> None:
    if timeout is None:
        await page.set_content(html)
    else:
        await page.set_content(html, timeout=timeout)


async def _render_pdf(page: Any, pdf_kwargs: dict[str, Any], timeout: float | None) -> bytes:
    if timeout is None:
        return await page.pdf(**pdf_kwargs)
    try:
        return await asyncio.wait_for(page.pdf(**pdf_kwargs), timeout=timeout / 1000)
    except TimeoutError as exc:
        raise TimeoutError(f"PDF generation timed out after {timeout:g} ms") from exc


async def _get_pdf_from_html_debug(
    html: str,
    allowed_hosts: list[str] | tuple[str, ...] | None,
    pdf_kwargs: dict[str, Any],
    timeout: float | None,
    debug_dir: str | Path,
) -> bytes:
    debug_path = validate_debug_dir(debug_dir)
    html_bytes = html.encode("utf-8")
    if len(html_bytes) > DEBUG_MAX_BYTES:
        raise PdfOptionError(f"PDF debug HTML artifact exceeds {DEBUG_MAX_BYTES} bytes", field="debug_dir")
    await ensure_browser()
    if _browser is None:
        raise RuntimeError("Browser is not initialized")
    # Tracing is context-scoped: isolate the debug run so concurrent reports are
    # not traced and the shared context is untouched.
    context = await _browser.new_context(java_script_enabled=False, service_workers="block")
    temps: list[Path] = []
    trace_started = False
    try:
        html_tmp = _debug_temp(debug_path, ".html")
        temps.append(html_tmp)
        png_tmp = _debug_temp(debug_path, ".png")
        temps.append(png_tmp)
        trace_tmp = _debug_temp(debug_path, ".zip")
        temps.append(trace_tmp)
        html_tmp.write_bytes(html_bytes)
        await context.tracing.start(screenshots=True, snapshots=True, sources=False)
        trace_started = True
        page = await context.new_page()
        await _configure_page(page, allowed_hosts)
        _attach_pdf_logs(page)
        await _load_html(page, html, timeout)
        await page.screenshot(path=str(png_tmp), full_page=True)
        pdf_bytes = await _render_pdf(page, pdf_kwargs, timeout)
        await context.tracing.stop(path=str(trace_tmp))
        trace_started = False
        _check_debug_size(html_tmp, "HTML")
        _check_debug_size(png_tmp, "PNG")
        _check_debug_size(trace_tmp, "trace")
        os.replace(html_tmp, debug_path / DEBUG_HTML_NAME)
        os.replace(png_tmp, debug_path / DEBUG_PNG_NAME)
        os.replace(trace_tmp, debug_path / DEBUG_TRACE_NAME)
        return pdf_bytes
    finally:
        if trace_started:
            try:
                await context.tracing.stop()
            except Exception:
                logger.warning("Failed to stop the PDF debug trace.")
        try:
            await context.close()
        except Exception:
            logger.warning("Failed to close the PDF debug context.")
        for temp in temps:
            temp.unlink(missing_ok=True)


async def get_pdf_from_html(
    html: str,
    allowed_hosts: list[str] | tuple[str, ...] | None = None,
    debug_dir: str | Path | None = None,
    **kwargs: Any,
) -> bytes:
    """Render HTML to PDF via the shared browser pool or the WeasyPrint spike.

    Accepted kwargs: ``format``, ``landscape``, ``display_header_footer``,
    ``header_template``, ``footer_template``, ``margin``, ``print_background``
    (print CSS backgrounds; default ``True``), ``scale`` (0.1-2), ``page_ranges``
    (e.g. ``"1-3,5"``), ``width``/``height`` (both required; they override
    ``format``), ``timeout`` (milliseconds, applied to the content load and PDF
    rendering), ``outline`` (clickable PDF outline; implies ``tagged``),
    ``tagged`` (accessible tagged PDF), ``pdf_ua`` (tagged PDF + Info/XMP and
    PDF/UA catalog markers; Chromium only), ``pdf_ua2`` (PDF/UA-2 marker and
    structure-tree repairs on PDF 2.0; Chromium only), ``pdf_a`` (``"2b"``/
    ``"3b"``/``"4"``/``"4e"``/``"4f"`` ICC output intent and ``pdfaid`` XMP;
    Chromium only), ``attachments`` (embedded
    files; PDF/A-2b rejects them), ``encryption`` (AES-256 with user/owner
    passwords and permissions; conflicts with PDF/A/UA), ``metadata`` (PDF Info
    overrides: ``title``, ``author``, ``subject``, ``keywords``, ``language``,
    ``creator``), ``factur_x`` (``FacturX`` builder or mapping for a
    Factur-X/ZUGFeRD invoice XML; selects PDF/A-3b and conflicts with other
    PDF/A profiles/encryption), ``prefer_css_page_size`` (let CSS ``@page`` win over
    ``format``) and ``backend`` (``chromium`` or ``weasyprint``; default from
    ``ISIS_REPORT_PDF_BACKEND``, else Chromium).

    ``allowed_hosts`` allow-lists outbound http(s) hosts (bare hostnames);
    ``None`` (default) denies all network traffic at render time. The
    experimental WeasyPrint backend blocks external resources and rejects
    ``allowed_hosts``.

    ``debug_dir`` is an opt-in directory for the rendered HTML, a full-page PNG
    and a Playwright trace (each capped at 50 MiB). It is never read from the
    payload and may contain report data; protect or delete it after use. It is
    Playwright-only; WeasyPrint rejects it.

    Raises:
        ImportError: If the selected optional extra is not installed.
        ValueError: If an option is unsupported by the selected backend.
    """
    options = dict(kwargs)
    backend = resolve_backend(options)
    options.pop("backend", None)
    if backend == "weasyprint":
        return await asyncio.to_thread(render_weasyprint, html, options, allowed_hosts, debug_dir)
    metadata = options.pop("metadata", None)
    pdf_ua = options.get("pdf_ua", False)
    pdf_ua2 = options.get("pdf_ua2", False)
    pdf_a = options.pop("pdf_a", None)
    attachments = options.pop("attachments", None)
    encryption = options.pop("encryption", None)
    reproducible = options.pop("reproducible", False)
    if not isinstance(reproducible, bool):
        raise PdfOptionError("Invalid reproducible flag (expected a boolean)", field="reproducible")
    if pdf_a not in (None, "1a", "1b", "2a", "2b", "2u", "3a", "3b", "3u", "4", "4e", "4f"):
        raise PdfOptionError(
            "Unsupported PDF/A conformance (expected '1a', '1b', '2a', '2b', '2u', '3a', '3b', '3u', '4', '4e' or '4f')",
            field="pdf_a",
        )
    factur_spec = _normalize_factur_x(options.pop("factur_x", None))
    if factur_spec is not None:
        if pdf_a not in (None, "3b"):
            raise PdfOptionError("Factur-X requires PDF/A-3b; omit pdf_a or use pdf_a='3b'", field="pdf_a")
        pdf_a = "3b"
    pdf_kwargs, timeout = _normalize_pdf_options(options)
    if factur_spec is not None and encryption:
        raise PdfOptionError("Factur-X requires PDF/A-3b, which does not allow encryption", field="encryption")
    if pdf_a in ("4", "4e", "4f") and pdf_ua:
        raise PdfOptionError(f"PDF/A-{pdf_a.upper()} cannot be combined with PDF/UA-1; use PDF/UA-2", field="pdf_a")
    if pdf_a in ("1a", "1b") and pdf_ua:
        raise PdfOptionError("PDF/A-1 (PDF 1.4) cannot be combined with PDF/UA-1", field="pdf_a")
    if pdf_a and pdf_a not in ("4", "4e", "4f") and pdf_ua2:
        raise PdfOptionError("PDF/UA-2 requires PDF 2.0; combine it with PDF/A-4 or no PDF/A profile", field="pdf_ua2")
    if pdf_a in ("1a", "1b", "2a", "2b", "2u") and attachments:
        raise PdfOptionError(f"PDF/A-{pdf_a.upper()} does not allow embedded files; use PDF/A-3", field="attachments")
    if pdf_a == "4" and attachments:
        raise PdfOptionError(
            "PDF/A-4 only allows PDF/A-compliant embedded files; use PDF/A-4e or PDF/A-4f",
            field="attachments",
        )
    if pdf_a == "4f" and not attachments:
        raise PdfOptionError("PDF/A-4f requires at least one embedded file", field="attachments")
    if encryption and (pdf_ua or pdf_ua2 or pdf_a):
        raise PdfOptionError("PDF encryption cannot be combined with PDF/A or PDF/UA", field="encryption")
    if debug_dir is not None:
        pdf_bytes = await _get_pdf_from_html_debug(html, allowed_hosts, pdf_kwargs, timeout, debug_dir)
    else:
        page = await new_page(allowed_hosts)
        _attach_pdf_logs(page)
        try:
            await _load_html(page, html, timeout)
            pdf_bytes = await _render_pdf(page, pdf_kwargs, timeout)
        finally:
            await page.close()
    if pdf_ua or pdf_ua2 or metadata is not None or pdf_a or attachments or encryption or reproducible or factur_spec is not None:
        return apply_pdf_metadata(
            pdf_bytes,
            metadata,
            pdf_ua=bool(pdf_ua),
            pdf_a=pdf_a,
            attachments=attachments,
            encryption=encryption,
            pdf_ua2=bool(pdf_ua2),
            reproducible=reproducible,
            factur_x=factur_spec,
        )
    return pdf_bytes


async def close_browser() -> None:
    """Close the shared browser and shut down Playwright."""
    global _playwright_ctx, _playwright, _browser, _owner_loop
    async with _lock:
        await _reset_unlocked()


async def close_owned_browser() -> None:
    """Close the browser only if it belongs to the current loop.

    Internal use by the sync API: each ``generate_pdf`` runs on an ephemeral
    loop (``asyncio.run``), so the browser must be shut down at the end of the
    call to avoid leaking Chromium processes. Never touches another loop's
    browser (the async API keeps the pool reusable).
    """
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:  # pragma: no cover - coroutine body needs a running loop
        return
    if _owner_loop is not None and _owner_loop is running:
        await close_browser()
