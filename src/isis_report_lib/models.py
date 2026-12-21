"""Data models of the library."""

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


@dataclass
class Column:
    """A table column: ``key`` reads values, ``label`` is the header, ``mask`` formats.

    ``field`` is the normalized layout field dict (carries ``cell_rules``,
    ``missing_text`` and ``substitutions`` for faithful display).
    """

    key: str
    label: str
    mask: str = "str"
    rules: list[dict[str, Any]] = field(default_factory=list)
    field: dict[str, Any] = field(default_factory=dict)


@dataclass
class Table:
    """One flat table with shared ``columns`` and raw ``rows`` (dicts).

    Footer (total) rows are appended to ``rows``; their indices are tracked in
    ``total_rows`` so renderers can style them (bold, top border). ``note``
    carries the ``empty_text`` message for tables with no rows; ``notes``
    carries ``(ref, text)`` footnotes plus ``("source", text)`` section notes.
    """

    key: str
    columns: list[Column] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)
    total_rows: set[int] = field(default_factory=set)
    note: str = ""
    notes: list[tuple[str, str]] = field(default_factory=list)
    chart: dict[str, Any] | None = None
    row_rules: list[dict[str, Any]] = field(default_factory=list)


class MetaInfo(BaseModel):
    """Report metadata."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    sub_title: str | None = None
    company: str | None = None
    mode: str = "exact"
    page: dict[str, Any] | None = None
    locale: str | None = None
    direction: Literal["ltr", "rtl"] | None = None
    currency: str | None = None
    accent_color: str | None = None
    logo: str | None = None
    watermark: Any = None
    printed_at: Any = None
    summary_side: Any = None
    source_note: Any = None
    empty_text: Any = None
    limits: Any = None
    style: Any = None
    theme: Any = None
    footer: Any = None


class ReportPayload(BaseModel):
    """Report payload: metadata + optional hierarchical layout + data."""

    model_config = ConfigDict(extra="forbid")

    meta: MetaInfo | None = None
    layout: dict[str, Any] | None = None
    data: list[Any] = Field(default_factory=list)
    sections: list[dict[str, Any]] | None = None
