"""isis_report_lib - generate tabular PDFs from dicts or `.toon` text."""

from importlib import import_module as _import_module
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from isis_report_lib.api import (
        agenerate_csv,
        agenerate_csv_from_toon,
        agenerate_many,
        agenerate_many_with,
        agenerate_pdf,
        agenerate_pdf_from_toon,
        agenerate_xlsx,
        agenerate_xlsx_from_toon,
        arender_html,
        arender_text,
        arender_text_from_toon,
        generate_csv,
        generate_csv_from_toon,
        generate_docx,
        generate_docx_from_toon,
        generate_json,
        generate_json_from_toon,
        generate_jsonl,
        generate_jsonl_from_toon,
        generate_many,
        generate_many_with,
        generate_markdown,
        generate_markdown_from_toon,
        generate_pdf,
        generate_pdf_from_toon,
        generate_xlsx,
        generate_xlsx_from_toon,
        render_html,
        render_html_from_toon,
        render_text,
        render_text_from_toon,
        write_csv,
        write_parquet,
        write_xlsx,
    )
    from isis_report_lib.charts import render_chart
    from isis_report_lib.codes import qr_code
    from isis_report_lib.crosstab import (
        Crosstab,
        build_crosstab,
    )
    from isis_report_lib.errors import (
        ExportError,
        FormattingError,
        InputError,
        LayoutError,
        PayloadError,
        PdfError,
        PdfOptionError,
        QuotaExceededError,
        ReportError,
        SignatureError,
        TemplateError,
    )
    from isis_report_lib.export import collect_tables
    from isis_report_lib.exporting import (
        CsvOptions,
        XlsxOptions,
    )
    from isis_report_lib.formatting import (
        available_masks,
        cell_style,
        cell_style_dict,
        field_text,
        format_value,
        formatter_for,
        match_rule,
        register_mask,
        sparkline_text,
    )
    from isis_report_lib.inputs import (
        ReadOptions,
        from_arrow,
        from_csv,
        from_dataframe,
        from_dbapi,
        from_duckdb,
        from_excel,
        from_json,
        from_jsonl,
        from_markdown,
        from_parquet,
        from_polars,
        from_rows,
        payload_schema,
    )
    from isis_report_lib.layout import (
        build_report,
        convert_data,
        convert_layout,
        infer_layout,
        is_template_format,
        template_header_layout,
    )
    from isis_report_lib.media import (
        Media,
        Watermark,
    )
    from isis_report_lib.models import (
        MetaInfo,
        ReportPayload,
    )
    from isis_report_lib.pdf import PdfOptions
    from isis_report_lib.pdf_metadata import (
        FontAudit,
        PdfAttachmentInfo,
        PdfSecurityInfo,
        audit_pdf_fonts,
        decrypt_pdf,
        extract_pdf_attachment,
        inspect_pdf_security,
        inspect_pdf_structure,
        list_pdf_attachments,
        structure_text,
    )
    from isis_report_lib.pdf_options import (
        PdfEncryption,
        PdfMetadata,
        PdfPermissions,
        PdfProfile,
    )
    from isis_report_lib.rendering import (
        RenderOptions,
        TemplateLint,
        lint_template,
    )
    from isis_report_lib.report import Report
    from isis_report_lib.sections import (
        available_sections,
        register_section,
    )
    from isis_report_lib.service import (
        DEFAULT_LIMITS,
        BaseReportService,
        TabularReportService,
        check_quotas,
        normalize_limits,
        validate_payload,
    )
    from isis_report_lib.signing import (
        HMAC_MIN_KEY_BYTES,
        SignatureInfo,
        generate_ed25519_keypair,
        generate_hmac_key,
        sign_pdf,
        verify_pdf,
    )
    from isis_report_lib.skills import agent_skill
    from isis_report_lib.text import TextOptions
    from isis_report_lib.themes import (
        THEMES,
        normalize_theme,
    )
    from isis_report_lib.toon import (
        ToonParser,
        parse_toon,
    )

# Public exports are imported on first access so ``import isis_report_lib`` stays lean.
_MODULE_EXPORTS: dict[str, tuple[str, ...]] = {
    "isis_report_lib.api": (
        "agenerate_csv",
        "agenerate_csv_from_toon",
        "agenerate_many",
        "agenerate_many_with",
        "agenerate_pdf",
        "agenerate_pdf_from_toon",
        "agenerate_xlsx",
        "agenerate_xlsx_from_toon",
        "arender_html",
        "arender_text",
        "arender_text_from_toon",
        "generate_csv",
        "generate_csv_from_toon",
        "generate_docx",
        "generate_docx_from_toon",
        "generate_json",
        "generate_json_from_toon",
        "generate_jsonl",
        "generate_jsonl_from_toon",
        "generate_many",
        "generate_many_with",
        "generate_markdown",
        "generate_markdown_from_toon",
        "generate_pdf",
        "generate_pdf_from_toon",
        "generate_xlsx",
        "generate_xlsx_from_toon",
        "render_html",
        "render_html_from_toon",
        "render_text",
        "render_text_from_toon",
        "write_csv",
        "write_parquet",
        "write_xlsx",
    ),
    "isis_report_lib.charts": ("render_chart",),
    "isis_report_lib.codes": ("qr_code",),
    "isis_report_lib.crosstab": (
        "Crosstab",
        "build_crosstab",
    ),
    "isis_report_lib.errors": (
        "ExportError",
        "FormattingError",
        "InputError",
        "LayoutError",
        "PayloadError",
        "PdfError",
        "PdfOptionError",
        "QuotaExceededError",
        "ReportError",
        "SignatureError",
        "TemplateError",
    ),
    "isis_report_lib.export": ("collect_tables",),
    "isis_report_lib.exporting": (
        "CsvOptions",
        "XlsxOptions",
    ),
    "isis_report_lib.formatting": (
        "available_masks",
        "cell_style",
        "cell_style_dict",
        "field_text",
        "format_value",
        "formatter_for",
        "match_rule",
        "register_mask",
        "sparkline_text",
    ),
    "isis_report_lib.inputs": (
        "ReadOptions",
        "from_arrow",
        "from_csv",
        "from_dataframe",
        "from_dbapi",
        "from_duckdb",
        "from_excel",
        "from_json",
        "from_jsonl",
        "from_markdown",
        "from_parquet",
        "from_polars",
        "from_rows",
        "payload_schema",
    ),
    "isis_report_lib.layout": (
        "build_report",
        "convert_data",
        "convert_layout",
        "infer_layout",
        "is_template_format",
        "template_header_layout",
    ),
    "isis_report_lib.media": (
        "Media",
        "Watermark",
    ),
    "isis_report_lib.models": (
        "MetaInfo",
        "ReportPayload",
    ),
    "isis_report_lib.pdf": ("PdfOptions",),
    "isis_report_lib.pdf_metadata": (
        "FontAudit",
        "PdfAttachmentInfo",
        "PdfSecurityInfo",
        "audit_pdf_fonts",
        "decrypt_pdf",
        "extract_pdf_attachment",
        "inspect_pdf_security",
        "inspect_pdf_structure",
        "list_pdf_attachments",
        "structure_text",
    ),
    "isis_report_lib.pdf_options": (
        "PdfEncryption",
        "PdfMetadata",
        "PdfPermissions",
        "PdfProfile",
    ),
    "isis_report_lib.rendering": (
        "RenderOptions",
        "TemplateLint",
        "lint_template",
    ),
    "isis_report_lib.report": ("Report",),
    "isis_report_lib.sections": (
        "available_sections",
        "register_section",
    ),
    "isis_report_lib.service": (
        "DEFAULT_LIMITS",
        "BaseReportService",
        "TabularReportService",
        "check_quotas",
        "normalize_limits",
        "validate_payload",
    ),
    "isis_report_lib.signing": (
        "HMAC_MIN_KEY_BYTES",
        "SignatureInfo",
        "generate_ed25519_keypair",
        "generate_hmac_key",
        "sign_pdf",
        "verify_pdf",
    ),
    "isis_report_lib.skills": ("agent_skill",),
    "isis_report_lib.text": ("TextOptions",),
    "isis_report_lib.themes": (
        "THEMES",
        "normalize_theme",
    ),
    "isis_report_lib.toon": (
        "ToonParser",
        "parse_toon",
    ),
}
_EXPORTS: dict[str, str] = {name: module for module, names in _MODULE_EXPORTS.items() for name in names}

try:
    __version__ = _pkg_version("isis-report-lib")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = [
    "MetaInfo",
    "Media",
    "Watermark",
    "ReportPayload",
    "PdfOptions",
    "PdfProfile",
    "PdfPermissions",
    "PdfEncryption",
    "PdfMetadata",
    "XlsxOptions",
    "CsvOptions",
    "TextOptions",
    "RenderOptions",
    "TemplateLint",
    "lint_template",
    "ReportError",
    "PayloadError",
    "LayoutError",
    "QuotaExceededError",
    "FormattingError",
    "ExportError",
    "PdfError",
    "PdfOptionError",
    "TemplateError",
    "InputError",
    "SignatureError",
    "ToonParser",
    "parse_toon",
    "THEMES",
    "normalize_theme",
    "format_value",
    "formatter_for",
    "register_mask",
    "available_masks",
    "register_section",
    "available_sections",
    "field_text",
    "sparkline_text",
    "match_rule",
    "cell_style",
    "cell_style_dict",
    "from_arrow",
    "from_csv",
    "from_dataframe",
    "from_dbapi",
    "from_duckdb",
    "from_excel",
    "from_json",
    "from_jsonl",
    "from_markdown",
    "from_parquet",
    "from_polars",
    "from_rows",
    "ReadOptions",
    "payload_schema",
    "SignatureInfo",
    "HMAC_MIN_KEY_BYTES",
    "generate_hmac_key",
    "generate_ed25519_keypair",
    "sign_pdf",
    "verify_pdf",
    "FontAudit",
    "audit_pdf_fonts",
    "decrypt_pdf",
    "PdfAttachmentInfo",
    "PdfSecurityInfo",
    "inspect_pdf_security",
    "inspect_pdf_structure",
    "structure_text",
    "list_pdf_attachments",
    "extract_pdf_attachment",
    "convert_layout",
    "convert_data",
    "build_report",
    "infer_layout",
    "is_template_format",
    "template_header_layout",
    "BaseReportService",
    "TabularReportService",
    "Report",
    "DEFAULT_LIMITS",
    "agent_skill",
    "normalize_limits",
    "check_quotas",
    "validate_payload",
    "Crosstab",
    "build_crosstab",
    "render_chart",
    "qr_code",
    "agenerate_pdf",
    "generate_pdf",
    "agenerate_many",
    "agenerate_many_with",
    "generate_many",
    "generate_many_with",
    "agenerate_pdf_from_toon",
    "generate_pdf_from_toon",
    "agenerate_xlsx",
    "generate_xlsx",
    "agenerate_xlsx_from_toon",
    "generate_xlsx_from_toon",
    "agenerate_csv",
    "generate_csv",
    "generate_docx",
    "generate_docx_from_toon",
    "agenerate_csv_from_toon",
    "generate_csv_from_toon",
    "generate_markdown",
    "generate_markdown_from_toon",
    "generate_json",
    "generate_json_from_toon",
    "generate_jsonl",
    "generate_jsonl_from_toon",
    "write_parquet",
    "collect_tables",
    "arender_html",
    "render_html",
    "render_html_from_toon",
    "arender_text",
    "render_text",
    "arender_text_from_toon",
    "write_csv",
    "write_xlsx",
    "render_text_from_toon",
    "__version__",
]


def __getattr__(name: str) -> Any:
    """Import a public export on first use (keeps ``import isis_report_lib`` lean)."""
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = _import_module(module_name)  # nosemgrep - fixed _EXPORTS whitelist
    value = getattr(module, name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """List the module attributes including lazy public exports."""
    return sorted(set(globals()) | set(__all__))
