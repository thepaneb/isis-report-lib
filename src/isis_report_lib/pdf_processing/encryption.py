"""AES-256 encryption options and encrypted-PDF decryption."""

from __future__ import annotations

import io
from typing import Any

from isis_report_lib.pdf_processing.common import _MAX_PASSWORD_BYTES, _open_pdf_reader, _pypdf

_PERMISSION_NAMES = {
    "print": "PRINT",
    "modify": "MODIFY",
    "copy": "EXTRACT",
    "annotate": "ADD_OR_MODIFY",
    "fill_forms": "FILL_FORM_FIELDS",
    "extract_text": "EXTRACT_TEXT_AND_GRAPHICS",
    "assemble": "ASSEMBLE_DOC",
    "print_high_quality": "PRINT_TO_REPRESENTATION",
}


def _normalize_encryption(encryption: dict[str, Any] | None) -> dict[str, Any] | None:
    if encryption is None:
        return None
    if not isinstance(encryption, dict):
        raise ValueError("PDF encryption must be an object")
    unknown = set(encryption) - {"user_password", "owner_password", "permissions"}
    if unknown:
        raise ValueError(f"Unsupported PDF encryption keys: {', '.join(sorted(unknown))}")
    user = encryption.get("user_password", "")
    owner = encryption.get("owner_password")
    if not isinstance(user, str) or (owner is not None and not isinstance(owner, str)):
        raise ValueError("PDF encryption passwords must be strings")
    if "\x00" in user or (isinstance(owner, str) and "\x00" in owner):
        raise ValueError("PDF encryption passwords must not contain NUL")
    for password in (user, owner):
        if isinstance(password, str) and len(password.encode("utf-8")) > _MAX_PASSWORD_BYTES:
            raise ValueError(f"PDF encryption passwords are limited to {_MAX_PASSWORD_BYTES} UTF-8 bytes")
    if owner is None:
        owner = user
    if not user and not owner:
        raise ValueError("PDF encryption requires a user or owner password")
    if not owner and user:
        raise ValueError("PDF encryption owner_password must not be empty when user_password is set")
    permissions = encryption.get("permissions", {})
    if not isinstance(permissions, dict):
        raise ValueError("PDF encryption permissions must be an object")
    unknown_permissions = set(permissions) - set(_PERMISSION_NAMES)
    if unknown_permissions:
        raise ValueError(f"Unsupported PDF permission names: {', '.join(sorted(unknown_permissions))}")
    for value in permissions.values():
        if not isinstance(value, bool):
            raise ValueError("PDF permissions must be booleans")
    return {"user_password": user, "owner_password": owner, "permissions": permissions}


def _permission_flags(permissions: dict[str, bool]) -> Any:
    from pypdf.constants import UserAccessPermissions

    flags = UserAccessPermissions(0xFFFFFFFC)
    for name, allowed in permissions.items():
        flag = getattr(UserAccessPermissions, _PERMISSION_NAMES[name])
        if not allowed:
            flags &= ~flag
    if not permissions.get("print", True):
        flags &= ~UserAccessPermissions.PRINT_TO_REPRESENTATION
    return flags


def decrypt_pdf(pdf_bytes: bytes, password: str = "") -> bytes:
    """Return an unencrypted copy of ``pdf_bytes``.

    ``password`` may be the user or owner password; the empty default works for
    PDFs that only restrict permissions. Unencrypted input is returned
    unchanged. The returned bytes are no longer protected, and the password is
    never included in errors or logs.
    """
    reader, was_encrypted = _open_pdf_reader(pdf_bytes, password)
    if not was_encrypted:
        return pdf_bytes
    pypdf = _pypdf()
    writer = pypdf.PdfWriter(clone_from=reader)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()
