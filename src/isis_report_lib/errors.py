"""Typed exceptions for the library.

Every class subclasses :class:`ValueError`, so existing ``except ValueError``
handlers keep working while callers can opt into the more specific classes.
"""


class ReportError(ValueError):
    """Base class for isis-report-lib errors (also a ``ValueError``)."""


class PayloadError(ReportError):
    """Invalid report payload shape or values."""


class LayoutError(ReportError):
    """Invalid layout definition or unsupported report parameter."""


class QuotaExceededError(ReportError):
    """The payload exceeded an operator quota (records, bytes or nesting)."""


class FormattingError(ReportError):
    """Unknown locale or invalid mask/format configuration."""


class ExportError(ReportError):
    """Invalid XLSX/CSV export options."""


class PdfError(ReportError):
    """PDF rendering, post-processing or backend failure."""


class PdfOptionError(PdfError):
    """Unsupported or conflicting PDF options (PDF/A, PDF/UA, encryption, ...)."""


class TemplateError(ReportError):
    """Invalid or blocked Jinja template."""


class InputError(ReportError):
    """Invalid input source or adapter option."""


class SignatureError(ReportError):
    """Invalid signing key, algorithm or configuration."""
