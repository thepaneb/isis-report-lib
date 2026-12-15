"""PDF post-processing: metadata, PDF/A, PDF/UA, encryption and attachments."""

from isis_report_lib.pdf_processing.attachments import PdfAttachmentInfo, extract_pdf_attachment, list_pdf_attachments
from isis_report_lib.pdf_processing.encryption import decrypt_pdf
from isis_report_lib.pdf_processing.fonts import FontAudit, audit_pdf_fonts
from isis_report_lib.pdf_processing.postprocess import apply_pdf_metadata

__all__ = [
    "FontAudit",
    "PdfAttachmentInfo",
    "apply_pdf_metadata",
    "audit_pdf_fonts",
    "decrypt_pdf",
    "extract_pdf_attachment",
    "list_pdf_attachments",
]
