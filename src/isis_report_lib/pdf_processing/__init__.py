"""PDF post-processing: metadata, PDF/A, PDF/UA, encryption and attachments."""

from isis_report_lib.pdf_processing.attachments import PdfAttachmentInfo, extract_pdf_attachment, list_pdf_attachments
from isis_report_lib.pdf_processing.encryption import PdfSecurityInfo, decrypt_pdf, inspect_pdf_security
from isis_report_lib.pdf_processing.fonts import FontAudit, audit_pdf_fonts
from isis_report_lib.pdf_processing.postprocess import apply_pdf_metadata
from isis_report_lib.pdf_processing.structure import inspect_pdf_structure, structure_text

__all__ = [
    "FontAudit",
    "PdfAttachmentInfo",
    "PdfSecurityInfo",
    "apply_pdf_metadata",
    "audit_pdf_fonts",
    "decrypt_pdf",
    "extract_pdf_attachment",
    "inspect_pdf_security",
    "inspect_pdf_structure",
    "list_pdf_attachments",
    "structure_text",
]
