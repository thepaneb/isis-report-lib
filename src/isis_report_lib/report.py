"""Object-oriented facade over one prepared report payload.

``Report`` prepares the payload once (shaping, layout, formatting domains) and
reuses that preparation for every export, mirroring the Rust port's
``Report::builder``. The PDF export goes through the regular service pipeline
because it needs the browser.
"""

from __future__ import annotations

from typing import Any

from isis_report_lib.models import ReportPayload


class Report:
    """A validated payload with cached preparation and export methods.

    Example::

        report = Report(payload)
        html = report.render_html()
        workbook = report.export_xlsx({"excel_table": True})

    ``limits`` is the operator quota cap; the payload may only tighten it.
    """

    def __init__(self, payload: dict[str, Any] | ReportPayload, limits: dict[str, int] | None = None) -> None:
        from isis_report_lib.api import _normalize_payload
        from isis_report_lib.service import prepare_report

        self._payload = _normalize_payload(payload)
        self._limits = limits
        self._prepared: tuple[dict[str, Any], dict[str, Any], dict[str, Any]] | None = prepare_report(self._payload, limits=limits)

    @classmethod
    def from_toon(cls, text: str, limits: dict[str, int] | None = None) -> Report:
        """Build a report from `.toon` text."""
        from isis_report_lib.toon import parse_toon

        return cls(parse_toon(text), limits)

    def __enter__(self) -> Report:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def close(self) -> None:
        """Drop the cached preparation (the report cannot be exported afterwards)."""
        self._prepared = None

    @property
    def _data(self) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        if self._prepared is None:
            raise ValueError("Report is closed")
        return self._prepared

    @property
    def meta(self) -> dict[str, Any]:
        """Display metadata of the prepared report (title, locale, printed_at, ...)."""
        return self._data[2]

    def __repr__(self) -> str:
        meta = self.meta
        return f"Report(title={meta.get('title') or 'Report'!r}, locale={meta.get('locale')!r})"

    def _repr_html_(self) -> str:
        """Render the report inline in Jupyter (HTML display hook)."""
        return self.render_html()

    def _tables(self) -> tuple[list[Any], list[tuple[str, Any, str]]]:
        from isis_report_lib.exporting import collect_tables

        dataset, layout, meta = self._data
        return collect_tables(dataset, layout, meta)

    def render_html(
        self,
        template_dir: Any = None,
        template_name: str = "tabular.jinja",
        inline_css: bool = False,
    ) -> str:
        """Render the intermediate HTML (no browser)."""
        from isis_report_lib.rendering import render_report_html

        dataset, layout, meta = self._data
        name = template_name
        if "sections" in self._payload and template_name == "tabular.jinja":
            name = "sections.jinja"
        return render_report_html(dataset, layout, meta, name, template_dir, inline_css)

    def export_xlsx(self, xlsx_options: dict[str, Any] | None = None) -> bytes:
        """Build the XLSX workbook."""
        from isis_report_lib.exporting import build_workbook

        tables, summaries = self._tables()
        return build_workbook(tables, summaries, self._data[2], xlsx_options)

    def export_csv(self, delimiter: str = ",", bom: bool = False) -> str:
        """Render the CSV text (optionally with a UTF-8 BOM)."""
        from isis_report_lib.exporting import render_csv

        tables, summaries = self._tables()
        text = render_csv(tables, summaries, self._data[2], delimiter=delimiter)
        return "\ufeff" + text if bom else text

    def export_markdown(self) -> str:
        """Render GitHub-flavored Markdown tables."""
        from isis_report_lib.exporting import render_markdown

        tables, summaries = self._tables()
        return render_markdown(tables, summaries, self._data[2])

    def export_json(self) -> str:
        """Export the tables and summary as a JSON document."""
        from isis_report_lib.exporting import render_json

        tables, summaries = self._tables()
        return render_json(tables, summaries, self._data[2])

    def export_jsonl(self) -> str:
        """Export the tables and summary as JSON Lines (one object per line)."""
        from isis_report_lib.exporting import render_jsonl

        tables, summaries = self._tables()
        return render_jsonl(tables, summaries, self._data[2])

    def export_docx(self, docx_options: dict[str, Any] | None = None) -> bytes:
        """Build a Word (.docx) document (needs the optional ``[docx]`` extra).

        ``docx_options={"reproducible": True}`` fixes the zip timestamps and
        document dates for byte-stable output.
        """
        import io

        from isis_report_lib.exporting import write_docx

        dataset, _layout, meta = self._data
        tables, summaries = self._tables()
        buffer = io.BytesIO()
        write_docx(tables, summaries, meta, buffer, sections=dataset.get("sections"), docx_options=docx_options)
        return buffer.getvalue()

    def export_parquet(self, table: str | None = None) -> bytes:
        """Export one table as Parquet bytes (needs ``[arrow]``; ``table`` selects by key)."""
        import io

        from isis_report_lib.exporting import write_parquet

        tables, _summaries = self._tables()
        buffer = io.BytesIO()
        write_parquet(tables, buffer, table)
        return buffer.getvalue()

    def export_text(self, sanitize: bool = True) -> str:
        """Visible-only plain-text export for LLM/RAG ingestion."""
        from isis_report_lib.text import sanitize_text, wrap_report_text

        text = self.export_csv()
        return wrap_report_text(sanitize_text(text) if sanitize else text)

    def export_pdf(
        self,
        pdf_options: dict[str, Any] | None = None,
        template_dir: Any = None,
        template_name: str = "tabular.jinja",
        allowed_hosts: list[str] | None = None,
        debug_dir: Any = None,
    ) -> bytes:
        """Render the PDF through the regular pipeline (Chromium backend)."""
        from isis_report_lib.api import generate_pdf

        return generate_pdf(
            self._payload,
            pdf_options,
            template_dir,
            template_name,
            allowed_hosts=allowed_hosts,
            limits=self._limits,
            debug_dir=debug_dir,
        )

    async def aexport_pdf(
        self,
        pdf_options: dict[str, Any] | None = None,
        template_dir: Any = None,
        template_name: str = "tabular.jinja",
        allowed_hosts: list[str] | None = None,
        debug_dir: Any = None,
    ) -> bytes:
        """Async PDF export (reuses the browser pool)."""
        from isis_report_lib.api import agenerate_pdf

        return await agenerate_pdf(
            self._payload,
            pdf_options,
            template_dir,
            template_name,
            allowed_hosts=allowed_hosts,
            limits=self._limits,
            debug_dir=debug_dir,
        )
