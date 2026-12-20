"""AES-256 encryption options, security inspection and encrypted-PDF decryption."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

from isis_report_lib.errors import PdfOptionError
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
        raise PdfOptionError("PDF encryption must be an object", field="encryption")
    unknown = set(encryption) - {"user_password", "owner_password", "permissions"}
    if unknown:
        raise PdfOptionError(
            f"Unsupported PDF encryption keys: {', '.join(sorted(unknown))}",
            field=f"encryption.{sorted(unknown)[0]}",
        )
    user = encryption.get("user_password", "")
    owner = encryption.get("owner_password")
    if not isinstance(user, str):
        raise PdfOptionError("PDF encryption passwords must be strings", field="encryption.user_password")
    if owner is not None and not isinstance(owner, str):
        raise PdfOptionError("PDF encryption passwords must be strings", field="encryption.owner_password")
    if "\x00" in user:
        raise PdfOptionError("PDF encryption passwords must not contain NUL", field="encryption.user_password")
    if isinstance(owner, str) and "\x00" in owner:
        raise PdfOptionError("PDF encryption passwords must not contain NUL", field="encryption.owner_password")
    if len(user.encode("utf-8")) > _MAX_PASSWORD_BYTES:
        raise PdfOptionError(
            f"PDF encryption passwords are limited to {_MAX_PASSWORD_BYTES} UTF-8 bytes",
            field="encryption.user_password",
        )
    if isinstance(owner, str) and len(owner.encode("utf-8")) > _MAX_PASSWORD_BYTES:
        raise PdfOptionError(
            f"PDF encryption passwords are limited to {_MAX_PASSWORD_BYTES} UTF-8 bytes",
            field="encryption.owner_password",
        )
    if owner is None:
        owner = user
    if not user and not owner:
        raise PdfOptionError("PDF encryption requires a user or owner password", field="encryption.user_password")
    if not owner and user:
        raise PdfOptionError(
            "PDF encryption owner_password must not be empty when user_password is set",
            field="encryption.owner_password",
        )
    permissions = encryption.get("permissions", {})
    if not isinstance(permissions, dict):
        raise PdfOptionError("PDF encryption permissions must be an object", field="encryption.permissions")
    unknown_permissions = set(permissions) - set(_PERMISSION_NAMES)
    if unknown_permissions:
        raise PdfOptionError(
            f"Unsupported PDF permission names: {', '.join(sorted(unknown_permissions))}",
            field=f"encryption.permissions.{sorted(unknown_permissions)[0]}",
        )
    for name, value in permissions.items():
        if not isinstance(value, bool):
            raise PdfOptionError("PDF permissions must be booleans", field=f"encryption.permissions.{name}")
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


@dataclass(frozen=True)
class PdfSecurityInfo:
    """Encryption and permission details of an opened PDF."""

    encryption: str | None = None
    version: int | None = None
    revision: int | None = None
    key_length: int | None = None
    encrypt_metadata: bool = True
    permissions: dict[str, bool] = field(default_factory=dict)


def _encryption_algorithm(encrypt: Any) -> str:
    """Human-readable cipher name from the /Encrypt dictionary."""
    from pypdf.generic import DictionaryObject

    version = encrypt.get("/V", 0)
    if version == 5:
        return "AES-256"
    if version == 4:
        filters = encrypt.get("/CF")
        filters = filters.get_object() if hasattr(filters, "get_object") else filters
        stream_filter = str(encrypt.get("/StmF", "/Identity"))
        if isinstance(filters, DictionaryObject) and stream_filter in filters:
            entry: Any = filters[stream_filter]
            if hasattr(entry, "get_object"):
                entry = entry.get_object()
            if isinstance(entry, DictionaryObject):
                method = entry.get("/CFM")
                if method == "/AESV2":
                    return "AES-128"
                if method == "/AESV3":
                    return "AES-256"
                if method == "/V2":
                    return "RC4"
        return "unknown"
    if version == 2:
        return "RC4"
    if version == 1:
        return "RC4-40"
    return "unknown"


def inspect_pdf_security(pdf_bytes: bytes, *, password: str | None = None) -> PdfSecurityInfo:
    """Report the encryption and permission details of ``pdf_bytes``.

    Encrypted PDFs are decrypted in memory with ``password`` (user or owner);
    permission-only PDFs open without one. Unencrypted input returns an empty
    :class:`PdfSecurityInfo` (``encryption`` is ``None``). The password is never
    included in errors or logs.
    """
    from pypdf.constants import UserAccessPermissions
    from pypdf.generic import DictionaryObject

    reader, was_encrypted = _open_pdf_reader(pdf_bytes, password)
    if not was_encrypted:
        return PdfSecurityInfo()
    encrypt = reader.trailer["/Encrypt"]
    encrypt = encrypt.get_object() if hasattr(encrypt, "get_object") else encrypt
    if not isinstance(encrypt, DictionaryObject):
        return PdfSecurityInfo()
    flags = encrypt.get("/P", 0)
    permissions = {}
    if isinstance(flags, int):
        for name, attribute in _PERMISSION_NAMES.items():
            permissions[name] = bool(flags & getattr(UserAccessPermissions, attribute))
    return PdfSecurityInfo(
        encryption=_encryption_algorithm(encrypt),
        version=encrypt.get("/V"),
        revision=encrypt.get("/R"),
        key_length=encrypt.get("/Length"),
        encrypt_metadata=bool(encrypt.get("/EncryptMetadata", True)),
        permissions=permissions,
    )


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
