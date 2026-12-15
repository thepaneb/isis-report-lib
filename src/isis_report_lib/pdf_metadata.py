"""PDF post-processing: metadata, PDF/A, PDF/UA, encryption and attachments.

The implementation lives in :mod:`isis_report_lib.pdf_processing`; this module
is kept as the stable import path.
"""

from isis_report_lib.pdf_processing import (
    FontAudit,
    PdfAttachmentInfo,
    apply_pdf_metadata,
    audit_pdf_fonts,
    decrypt_pdf,
    extract_pdf_attachment,
    list_pdf_attachments,
)

__all__ = [
    "FontAudit",
    "PdfAttachmentInfo",
    "apply_pdf_metadata",
    "audit_pdf_fonts",
    "decrypt_pdf",
    "extract_pdf_attachment",
    "list_pdf_attachments",
]
