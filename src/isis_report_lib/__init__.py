"""isis_report_lib — generate tabular PDFs from dicts or `.toon` text."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version

from isis_report_lib.api import (
    agenerate_csv,
    agenerate_csv_from_toon,
    agenerate_many,
    agenerate_pdf,
    agenerate_pdf_from_toon,
    agenerate_xlsx,
    agenerate_xlsx_from_toon,
    arender_html,
    arender_text,
    arender_text_from_toon,
    generate_csv,
    generate_csv_from_toon,
    generate_many,
    generate_pdf,
    generate_pdf_from_toon,
    generate_xlsx,
    generate_xlsx_from_toon,
    render_html,
    render_html_from_toon,
    render_text,
    render_text_from_toon,
)
from isis_report_lib.crosstab import Crosstab, build_crosstab
from isis_report_lib.export import collect_tables
from isis_report_lib.formatting import (
    cell_style,
    cell_style_dict,
    field_text,
    format_value,
    formatter_for,
    match_rule,
    sparkline_text,
)
from isis_report_lib.inputs import (
    from_arrow,
    from_csv,
    from_dataframe,
    from_dbapi,
    from_duckdb,
    from_json,
    from_jsonl,
    from_polars,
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
from isis_report_lib.models import MetaInfo, ReportPayload
from isis_report_lib.pdf_metadata import (
    FontAudit,
    PdfAttachmentInfo,
    audit_pdf_fonts,
    decrypt_pdf,
    extract_pdf_attachment,
    list_pdf_attachments,
)
from isis_report_lib.service import DEFAULT_LIMITS, BaseReportService, TabularReportService
from isis_report_lib.signing import (
    HMAC_MIN_KEY_BYTES,
    SignatureInfo,
    generate_ed25519_keypair,
    generate_hmac_key,
    sign_pdf,
    verify_pdf,
)
from isis_report_lib.toon import ToonParser, parse_toon

try:
    __version__ = _pkg_version("isis-report-lib")
except PackageNotFoundError:
    __version__ = "0.0.0+unknown"

__all__ = [
    "MetaInfo",
    "ReportPayload",
    "ToonParser",
    "parse_toon",
    "format_value",
    "formatter_for",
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
    "from_json",
    "from_jsonl",
    "from_polars",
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
    "DEFAULT_LIMITS",
    "Crosstab",
    "build_crosstab",
    "agenerate_pdf",
    "generate_pdf",
    "agenerate_many",
    "generate_many",
    "agenerate_pdf_from_toon",
    "generate_pdf_from_toon",
    "agenerate_xlsx",
    "generate_xlsx",
    "agenerate_xlsx_from_toon",
    "generate_xlsx_from_toon",
    "agenerate_csv",
    "generate_csv",
    "agenerate_csv_from_toon",
    "generate_csv_from_toon",
    "collect_tables",
    "arender_html",
    "render_html",
    "render_html_from_toon",
    "arender_text",
    "render_text",
    "arender_text_from_toon",
    "render_text_from_toon",
    "__version__",
]
