"""Public API of the library (sync + async)."""

import asyncio
import concurrent.futures
from pathlib import Path
from typing import Any

from isis_report_lib.models import ReportPayload
from isis_report_lib.service import TabularReportService
from isis_report_lib.toon import parse_toon


def _normalize_payload(payload: dict[str, Any] | ReportPayload) -> dict[str, Any]:
    if isinstance(payload, ReportPayload):
        # Full dump keeps declared defaults (e.g. mode="exact"); None only
        # ever means "unset" at the structural level, so drop those keys to
        # match raw-dict behavior exactly (no "sections" key, no None metas).
        dumped = payload.model_dump()
        meta = {key: value for key, value in dumped.get("meta", {}).items() if value is not None}
        normalized = {key: value for key, value in dumped.items() if value is not None}
        normalized["meta"] = meta
        return normalized
    return dict(payload)


def _run(coro):
    """Run a coroutine and shut down the ephemeral loop's browser (avoids leaking Chromium).

    The async API reuses the pool across calls; the sync API opens/closes per call.
    """
    from isis_report_lib.pdf import close_owned_browser

    async def _scoped():
        try:
            return await coro
        finally:
            await close_owned_browser()

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_scoped())
    # A loop is already running (e.g. Jupyter): run in a separate thread to avoid blocking.

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(lambda: asyncio.run(_scoped())).result()


async def agenerate_pdf(
    payload: dict[str, Any] | ReportPayload,
    pdf_options: dict[str, Any] | None = None,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
    debug_dir: str | Path | None = None,
) -> bytes:
    """Generate a PDF (async) from a dict/ReportPayload payload.

    Requires a PDF backend: the default ``[pdf]`` extra (Playwright + Chromium)
    or the experimental ``[weasyprint]`` extra with
    ``pdf_options={"backend": "weasyprint"}``. HTML, XLSX, CSV and text exports
    do not need either.

    Custom layouts: point ``template_dir`` at a directory with your own
    ``.jinja`` files and pick one via ``template_name``. Outbound http(s) is
    denied by default; pass ``allowed_hosts`` (bare hostnames) to opt in.
    ``limits`` is the operator quota cap (``None`` = defaults, ``{}`` = off);
    payload ``meta.limits`` may only tighten it. ``debug_dir`` opts in to a
    debug dump (HTML, PNG and Playwright trace); it is never read from the
    payload and may contain report data.
    """
    service = TabularReportService(
        pdf_options=pdf_options,
        template_dir=template_dir,
        template_name=template_name,
        allowed_hosts=allowed_hosts,
        limits=limits,
        debug_dir=debug_dir,
    )
    return await service.execute(_normalize_payload(payload))


def generate_pdf(
    payload: dict[str, Any] | ReportPayload,
    pdf_options: dict[str, Any] | None = None,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
    debug_dir: str | Path | None = None,
) -> bytes:
    """Generate a PDF (sync) from a dict/ReportPayload payload.

    Requires a PDF backend: ``[pdf]`` (default, Playwright + Chromium) or the
    experimental ``[weasyprint]`` extra with
    ``pdf_options={"backend": "weasyprint"}``. ``debug_dir`` opts in to the
    HTML/PNG/trace dump and may contain report data.
    """
    return _run(agenerate_pdf(payload, pdf_options, template_dir, template_name, allowed_hosts, limits, debug_dir))


async def agenerate_pdf_from_toon(
    text: str,
    pdf_options: dict[str, Any] | None = None,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
    debug_dir: str | Path | None = None,
) -> bytes:
    """Generate a PDF (async) from `.toon` text.

    Requires the optional ``[pdf]`` extra (Playwright + Chromium).
    """
    return await agenerate_pdf(parse_toon(text), pdf_options, template_dir, template_name, allowed_hosts, limits, debug_dir)


def generate_pdf_from_toon(
    text: str,
    pdf_options: dict[str, Any] | None = None,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
    debug_dir: str | Path | None = None,
) -> bytes:
    """Generate a PDF (sync) from `.toon` text.

    Requires the optional ``[pdf]`` extra (Playwright + Chromium).
    """
    return _run(agenerate_pdf_from_toon(text, pdf_options, template_dir, template_name, allowed_hosts, limits, debug_dir))


async def arender_html(
    payload: dict[str, Any] | ReportPayload,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    inline_css: bool = False,
    limits: dict[str, int] | None = None,
    interactive: bool = False,
) -> str:
    """Render only the intermediate HTML (async, no Playwright).

    ``interactive=True`` adds the optional sort/filter script; it is for HTML
    output only (the PDF path never sets it).
    """
    from isis_report_lib.service import prepare_report

    data = _normalize_payload(payload)
    dataset, layout, meta = prepare_report(data, limits=limits)

    from isis_report_lib.rendering import arender_report_html

    if "sections" in data and template_name == "tabular.jinja":
        template_name = "sections.jinja"
    return await arender_report_html(
        dataset=dataset,
        layout=layout,
        meta=meta,
        template_name=template_name,
        template_dir=template_dir,
        inline_css=inline_css,
        interactive=interactive,
    )


def render_html(
    payload: dict[str, Any] | ReportPayload,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    inline_css: bool = False,
    limits: dict[str, int] | None = None,
    interactive: bool = False,
) -> str:
    """Render only the intermediate HTML (sync, no Playwright)."""
    return _run(arender_html(payload, template_dir, template_name, inline_css, limits, interactive))


def render_html_from_toon(
    text: str,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    inline_css: bool = False,
    limits: dict[str, int] | None = None,
    interactive: bool = False,
) -> str:
    """Render HTML (sync) from `.toon` text."""
    return render_html(parse_toon(text), template_dir, template_name, inline_css, limits, interactive)


async def agenerate_xlsx(
    payload: dict[str, Any] | ReportPayload,
    limits: dict[str, int] | None = None,
    xlsx_options: dict[str, Any] | None = None,
) -> bytes:
    """Generate an .xlsx workbook (async, no browser needed).

    ``xlsx_options`` accepts ``{"excel_table": True}`` to wrap each data table
    in an Excel table (ListObject); it disables the native fast path.
    """
    from isis_report_lib.export import build_workbook, collect_tables
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    return build_workbook(tables, summaries, meta, xlsx_options)


async def agenerate_many(
    payloads: list[dict[str, Any] | ReportPayload],
    pdf_options: dict[str, Any] | None = None,
    max_concurrency: int = 4,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
) -> list[bytes]:
    """Generate several PDFs concurrently, rejoining results in input order.

    Requires the optional ``[pdf]`` extra (Playwright + Chromium).

    Pages share the browser pool; ``max_concurrency`` caps simultaneous pages.
    For mixed options per report, use ``asyncio.gather`` over ``agenerate_pdf`` directly.
    """
    if max_concurrency < 1:
        raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency!r}")
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _one(payload: dict[str, Any] | ReportPayload) -> bytes:
        async with semaphore:
            return await agenerate_pdf(payload, pdf_options, template_dir, template_name, allowed_hosts, limits)

    return list(await asyncio.gather(*[_one(payload) for payload in payloads]))


def generate_many(
    payloads: list[dict[str, Any] | ReportPayload],
    pdf_options: dict[str, Any] | None = None,
    max_concurrency: int = 4,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
) -> list[bytes]:
    """Generate several PDFs concurrently (sync); results come back in input order.

    Requires the optional ``[pdf]`` extra (Playwright + Chromium).
    """
    return _run(agenerate_many(payloads, pdf_options, max_concurrency, template_dir, template_name, allowed_hosts, limits))


async def agenerate_many_with(
    items: list[tuple[dict[str, Any] | ReportPayload, dict[str, Any] | None]],
    max_concurrency: int = 4,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
) -> list[bytes]:
    """Generate several PDFs concurrently, each with its own ``pdf_options``.

    ``items`` is a list of ``(payload, pdf_options)`` pairs; results keep the
    input order. Requires the optional ``[pdf]`` extra (Playwright + Chromium).
    """
    if max_concurrency < 1:
        raise ValueError(f"max_concurrency must be >= 1, got {max_concurrency!r}")
    for item in items:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError(f"items must be (payload, pdf_options) pairs, got {item!r}")
    semaphore = asyncio.Semaphore(max_concurrency)

    async def _one(item: tuple[dict[str, Any] | ReportPayload, dict[str, Any] | None]) -> bytes:
        payload, options = item
        async with semaphore:
            return await agenerate_pdf(payload, options, template_dir, template_name, allowed_hosts, limits)

    return list(await asyncio.gather(*[_one(item) for item in items]))


def generate_many_with(
    items: list[tuple[dict[str, Any] | ReportPayload, dict[str, Any] | None]],
    max_concurrency: int = 4,
    template_dir: str | Path | None = None,
    template_name: str = "tabular.jinja",
    allowed_hosts: list[str] | None = None,
    limits: dict[str, int] | None = None,
) -> list[bytes]:
    """Generate several PDFs concurrently with per-payload options (sync)."""
    return _run(agenerate_many_with(items, max_concurrency, template_dir, template_name, allowed_hosts, limits))


def generate_xlsx(
    payload: dict[str, Any] | ReportPayload,
    limits: dict[str, int] | None = None,
    xlsx_options: dict[str, Any] | None = None,
) -> bytes:
    """Generate an .xlsx workbook (sync, no browser needed)."""
    return _run(agenerate_xlsx(payload, limits, xlsx_options))


async def agenerate_xlsx_from_toon(text: str, limits: dict[str, int] | None = None, xlsx_options: dict[str, Any] | None = None) -> bytes:
    """Generate an .xlsx workbook (async) from `.toon` text."""
    return await agenerate_xlsx(parse_toon(text), limits, xlsx_options)


def generate_xlsx_from_toon(text: str, limits: dict[str, int] | None = None, xlsx_options: dict[str, Any] | None = None) -> bytes:
    """Generate an .xlsx workbook (sync) from `.toon` text."""
    return _run(agenerate_xlsx_from_toon(text, limits, xlsx_options))


async def agenerate_csv(
    payload: dict[str, Any] | ReportPayload,
    delimiter: str = ",",
    bom: bool = False,
    limits: dict[str, int] | None = None,
) -> str:
    """Generate CSV text (async, no browser needed).

    ``bom=True`` prepends a UTF-8 BOM so Excel (PT) opens accented text correctly.
    """
    from isis_report_lib.export import collect_tables, render_csv
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    text = render_csv(tables, summaries, meta, delimiter=delimiter)
    return "\ufeff" + text if bom else text


def generate_csv(
    payload: dict[str, Any] | ReportPayload,
    delimiter: str = ",",
    bom: bool = False,
    limits: dict[str, int] | None = None,
) -> str:
    """Generate CSV text (sync, no browser needed)."""
    return _run(agenerate_csv(payload, delimiter, bom, limits))


def write_csv(
    payload: dict[str, Any] | ReportPayload,
    stream: Any,
    delimiter: str = ",",
    bom: bool = False,
    limits: dict[str, int] | None = None,
) -> None:
    """Write CSV text to ``stream`` incrementally (sync, no browser needed).

    Unlike :func:`generate_csv`, the full CSV text is never materialized, which
    keeps the peak memory low for large reports. ``stream`` is any text
    file-like object.
    """
    from isis_report_lib.exporting import collect_tables
    from isis_report_lib.exporting import write_csv as _write_csv
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    if bom:
        stream.write("\ufeff")
    _write_csv(tables, summaries, meta, stream, delimiter=delimiter)


def write_xlsx(
    payload: dict[str, Any] | ReportPayload,
    stream: Any,
    limits: dict[str, int] | None = None,
) -> None:
    """Write an .xlsx workbook to ``stream`` (sync, no browser needed).

    ``stream`` is any binary file-like object; nothing is returned.
    """
    from isis_report_lib.exporting import collect_tables, write_workbook
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    write_workbook(tables, summaries, meta, stream)


async def agenerate_csv_from_toon(text: str, delimiter: str = ",", bom: bool = False, limits: dict[str, int] | None = None) -> str:
    """Generate CSV text (async) from `.toon` text."""
    return await agenerate_csv(parse_toon(text), delimiter, bom, limits)


def generate_csv_from_toon(text: str, delimiter: str = ",", bom: bool = False, limits: dict[str, int] | None = None) -> str:
    """Generate CSV text (sync) from `.toon` text."""
    return _run(agenerate_csv_from_toon(text, delimiter, bom, limits))


def generate_markdown(payload: dict[str, Any] | ReportPayload, limits: dict[str, int] | None = None) -> str:
    """Generate Markdown text (sync, no browser needed)."""
    from isis_report_lib.exporting import collect_tables, render_markdown
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    return render_markdown(tables, summaries, meta)


def generate_markdown_from_toon(text: str, limits: dict[str, int] | None = None) -> str:
    """Generate Markdown text (sync) from `.toon` text."""
    return generate_markdown(parse_toon(text), limits)


def generate_json(payload: dict[str, Any] | ReportPayload, limits: dict[str, int] | None = None) -> str:
    """Generate a JSON dataset export (sync, no browser needed)."""
    from isis_report_lib.exporting import collect_tables, render_json
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    return render_json(tables, summaries, meta)


def generate_json_from_toon(text: str, limits: dict[str, int] | None = None) -> str:
    """Generate a JSON dataset export (sync) from `.toon` text."""
    return generate_json(parse_toon(text), limits)


def generate_jsonl(payload: dict[str, Any] | ReportPayload, limits: dict[str, int] | None = None) -> str:
    """Generate a JSON Lines export (one object per line; sync, no browser)."""
    from isis_report_lib.exporting import collect_tables, render_jsonl
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    return render_jsonl(tables, summaries, meta)


def generate_jsonl_from_toon(text: str, limits: dict[str, int] | None = None) -> str:
    """Generate a JSON Lines export (sync) from `.toon` text."""
    return generate_jsonl(parse_toon(text), limits)


async def agenerate_parquet(
    payload: dict[str, Any] | ReportPayload,
    table: str | None = None,
    limits: dict[str, int] | None = None,
) -> bytes:
    """Generate Parquet bytes for one collected table (async, needs ``[arrow]``).

    ``table`` selects the table by key (default: the first one).
    """
    import io

    from isis_report_lib.exporting import collect_tables
    from isis_report_lib.exporting import write_parquet as _write_parquet
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, _summaries = collect_tables(dataset, layout, meta)
    buffer = io.BytesIO()
    _write_parquet(tables, buffer, table)
    return buffer.getvalue()


def generate_parquet(
    payload: dict[str, Any] | ReportPayload,
    table: str | None = None,
    limits: dict[str, int] | None = None,
) -> bytes:
    """Generate Parquet bytes for one collected table (sync, needs ``[arrow]``)."""
    return _run(agenerate_parquet(payload, table, limits))


def write_parquet(
    payload: dict[str, Any] | ReportPayload,
    stream: Any,
    table: str | None = None,
    limits: dict[str, int] | None = None,
) -> None:
    """Write one report table as Parquet to ``stream`` (sync, needs ``[arrow]``)."""
    if stream is None:
        raise ValueError("write_parquet requires a binary stream")
    stream.write(generate_parquet(payload, table=table, limits=limits))


async def agenerate_docx(
    payload: dict[str, Any] | ReportPayload,
    limits: dict[str, int] | None = None,
    docx_options: dict[str, Any] | None = None,
) -> bytes:
    """Generate a Word (.docx) document (async, no browser needed; needs ``[docx]``).

    ``docx_options={"reproducible": True}`` fixes the zip timestamps and
    document dates for byte-stable output.
    """
    import io

    from isis_report_lib.exporting import collect_tables, write_docx
    from isis_report_lib.service import prepare_report

    dataset, layout, meta = prepare_report(_normalize_payload(payload), limits=limits)
    tables, summaries = collect_tables(dataset, layout, meta)
    buffer = io.BytesIO()
    write_docx(tables, summaries, meta, buffer, sections=dataset.get("sections"), docx_options=docx_options)
    return buffer.getvalue()


def generate_docx(
    payload: dict[str, Any] | ReportPayload,
    limits: dict[str, int] | None = None,
    docx_options: dict[str, Any] | None = None,
) -> bytes:
    """Generate a Word (.docx) document (sync, no browser needed; needs ``[docx]``)."""
    return _run(agenerate_docx(payload, limits, docx_options))


async def agenerate_docx_from_toon(
    text: str,
    limits: dict[str, int] | None = None,
    docx_options: dict[str, Any] | None = None,
) -> bytes:
    """Generate a Word (.docx) document (async) from `.toon` text."""
    return await agenerate_docx(parse_toon(text), limits, docx_options)


def generate_docx_from_toon(
    text: str,
    limits: dict[str, int] | None = None,
    docx_options: dict[str, Any] | None = None,
) -> bytes:
    """Generate a Word (.docx) document (sync) from `.toon` text."""
    return _run(agenerate_docx_from_toon(text, limits, docx_options))


async def arender_text(
    payload: dict[str, Any] | ReportPayload,
    *,
    sanitize: bool = True,
    limits: dict[str, int] | None = None,
) -> str:
    """Render a visible-only, sanitized plain-text export (async, no browser).

    Intended for LLM/RAG ingestion. Only fields visible in the report are
    included (``visible: false`` is dropped by the normal layout builder); the
    text starts with a ``REPORT DATA`` preamble and end delimiter, and control,
    format, surrogate and private-use characters are stripped by default.
    Set ``sanitize=False`` only for exact debugging output.
    """
    from isis_report_lib.text import sanitize_text, wrap_report_text

    text = await agenerate_csv(payload, limits=limits)
    return wrap_report_text(sanitize_text(text) if sanitize else text)


def render_text(
    payload: dict[str, Any] | ReportPayload,
    *,
    sanitize: bool = True,
    limits: dict[str, int] | None = None,
) -> str:
    """Render a visible-only, sanitized plain-text export (sync, no browser).

    See :func:`arender_text` for the safety properties and the data boundary.
    """
    return _run(arender_text(payload, sanitize=sanitize, limits=limits))


async def arender_text_from_toon(
    text: str,
    *,
    sanitize: bool = True,
    limits: dict[str, int] | None = None,
) -> str:
    """Render a visible-only, sanitized plain-text export (async) from `.toon`."""
    return await arender_text(parse_toon(text), sanitize=sanitize, limits=limits)


def render_text_from_toon(
    text: str,
    *,
    sanitize: bool = True,
    limits: dict[str, int] | None = None,
) -> str:
    """Render a visible-only, sanitized plain-text export (sync) from `.toon`."""
    return _run(arender_text_from_toon(text, sanitize=sanitize, limits=limits))
