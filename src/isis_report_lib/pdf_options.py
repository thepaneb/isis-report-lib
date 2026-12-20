"""Fluent builders for the PDF options (mirrors the Rust port).

They are optional sugar over the plain dicts accepted by ``generate_pdf``::

    options = (
        PdfProfile()
        .with_pdf_a("2b")
        .with_page_size("A4", landscape=True)
        .with_metadata(PdfMetadata().with_title("Board pack").with_language("pt-BR"))
        .to_dict()
    )
"""

from __future__ import annotations

from typing import Any

from isis_report_lib.errors import PdfOptionError


class PdfPermissions:
    """Fluent set of PDF permissions (everything is allowed unless denied)."""

    def __init__(self) -> None:
        self._permissions: dict[str, bool] = {}

    def allow(self, name: str) -> PdfPermissions:
        """Allow a permission (print, copy, modify, annotate, ...)."""
        self._permissions[name] = True
        return self

    def deny(self, name: str) -> PdfPermissions:
        """Deny a permission (print, copy, modify, annotate, ...)."""
        self._permissions[name] = False
        return self

    def to_dict(self) -> dict[str, bool]:
        """Plain permission mapping for the ``encryption`` option."""
        return dict(self._permissions)


class PdfEncryption:
    """Fluent AES-256 encryption spec (user/owner passwords and permissions)."""

    def __init__(self, user_password: str = "", owner_password: str | None = None) -> None:
        self._spec: dict[str, Any] = {"user_password": user_password}
        if owner_password is not None:
            self._spec["owner_password"] = owner_password
        self._permissions: dict[str, bool] | None = None

    def with_user_password(self, password: str) -> PdfEncryption:
        self._spec["user_password"] = password
        return self

    def with_owner_password(self, password: str) -> PdfEncryption:
        self._spec["owner_password"] = password
        return self

    def with_permissions(self, permissions: PdfPermissions | dict[str, bool]) -> PdfEncryption:
        self._permissions = permissions.to_dict() if isinstance(permissions, PdfPermissions) else dict(permissions)
        return self

    def to_dict(self) -> dict[str, Any]:
        """Plain ``encryption`` mapping."""
        spec = dict(self._spec)
        if self._permissions is not None:
            spec["permissions"] = dict(self._permissions)
        return spec


class PdfMetadata:
    """Fluent PDF Info metadata overrides."""

    def __init__(self) -> None:
        self._values: dict[str, str] = {}

    def with_title(self, value: str) -> PdfMetadata:
        self._values["title"] = value
        return self

    def with_author(self, value: str) -> PdfMetadata:
        self._values["author"] = value
        return self

    def with_subject(self, value: str) -> PdfMetadata:
        self._values["subject"] = value
        return self

    def with_keywords(self, value: str) -> PdfMetadata:
        self._values["keywords"] = value
        return self

    def with_language(self, value: str) -> PdfMetadata:
        self._values["language"] = value
        return self

    def with_creator(self, value: str) -> PdfMetadata:
        self._values["creator"] = value
        return self

    def to_dict(self) -> dict[str, str]:
        """Plain ``metadata`` mapping."""
        return dict(self._values)


class PdfProfile:
    """Fluent builder for ``pdf_options``."""

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}

    def _set(self, key: str, value: Any) -> PdfProfile:
        self._options[key] = value
        return self

    def with_pdf_a(self, profile: str) -> PdfProfile:
        """PDF/A conformance (1a, 1b, 2a, 2b, 2u, 3a, 3b, 3u, 4, 4e or 4f)."""
        return self._set("pdf_a", profile)

    def with_pdf_ua(self, version: int = 1) -> PdfProfile:
        """PDF/UA version (1 or 2); PDF/UA-2 needs PDF 2.0 (PDF/A-4 or none)."""
        if version == 1:
            return self._set("pdf_ua", True)
        if version == 2:
            return self._set("pdf_ua2", True)
        raise PdfOptionError(f"Unsupported PDF/UA version: {version!r} (expected 1 or 2)", field="pdf_ua")

    def with_page_size(self, size: str = "A4", landscape: bool = False, margin: Any = None) -> PdfProfile:
        self._set("format", size)
        self._set("landscape", landscape)
        if margin is not None:
            self._set("margin", margin)
        return self

    def with_attachments(self, attachments: list[dict[str, Any]]) -> PdfProfile:
        return self._set("attachments", attachments)

    def with_encryption(self, encryption: PdfEncryption | dict[str, Any]) -> PdfProfile:
        return self._set("encryption", encryption)

    def with_metadata(self, metadata: PdfMetadata | dict[str, str]) -> PdfProfile:
        return self._set("metadata", metadata)

    def with_timeout(self, milliseconds: float) -> PdfProfile:
        return self._set("timeout", milliseconds)

    def with_backend(self, backend: str) -> PdfProfile:
        return self._set("backend", backend)

    def with_option(self, key: str, value: Any) -> PdfProfile:
        """Escape hatch for any other ``pdf_options`` key."""
        return self._set(key, value)

    def to_dict(self) -> dict[str, Any]:
        """Plain ``pdf_options`` mapping (nested builders resolved)."""
        options = dict(self._options)
        if isinstance(options.get("encryption"), PdfEncryption):
            options["encryption"] = options["encryption"].to_dict()
        if isinstance(options.get("metadata"), PdfMetadata):
            options["metadata"] = options["metadata"].to_dict()
        return options
