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

import re
from typing import Any

from isis_report_lib.errors import PdfOptionError

_MAX_FACTUR_X_BYTES = 8 * 1024 * 1024
_FACTUR_X_FORBIDDEN_DECLARATION = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_FACTUR_X_LEVELS = {
    "minimum": "MINIMUM",
    "basic-wl": "BASIC WL",
    "basic wl": "BASIC WL",
    "basic": "BASIC",
    "en16931": "EN16931",
    "en 16931": "EN16931",
    "en-16931": "EN16931",
    "extended": "EXTENDED",
}
_FACTUR_X_KEYS = {"xml", "level", "file_name", "version"}


def _normalize_factur_x_level(level: Any, field: str = "factur_x.level") -> str:
    if not isinstance(level, str):
        raise PdfOptionError("Factur-X level must be a string", field=field)
    key = " ".join(level.strip().lower().replace("_", "-").split())
    display = _FACTUR_X_LEVELS.get(key)
    if display is None:
        raise PdfOptionError(
            f"Unsupported Factur-X level: {level!r} (expected minimum, basic-wl, basic, en16931 or extended)",
            field=field,
        )
    return display


def _normalize_factur_x(value: Any) -> dict[str, str] | None:
    """Validate a Factur-X builder/mapping/XML string and return normalized values."""
    if value is None:
        return None
    return _normalize_factur_x_spec(value)


def _normalize_factur_x_spec(value: Any) -> dict[str, str]:
    if isinstance(value, FacturX):
        source: dict[str, Any] = value.to_dict()
    elif isinstance(value, str):
        source = {"xml": value}
    elif isinstance(value, dict):
        source = value
    else:
        raise PdfOptionError("Factur-X option must be a FacturX builder, a mapping or an XML string", field="factur_x")
    unknown = set(source) - _FACTUR_X_KEYS
    if unknown:
        names = sorted(str(key) for key in unknown)
        raise PdfOptionError(f"Unsupported Factur-X keys: {', '.join(names)}", field=f"factur_x.{names[0]}")
    xml = source.get("xml")
    if xml is None:
        raise PdfOptionError("Factur-X xml is required", field="factur_x.xml")
    if not isinstance(xml, str):
        raise PdfOptionError("Factur-X xml must be a string", field="factur_x.xml")
    if not xml.strip():
        raise PdfOptionError("Factur-X XML must not be empty", field="factur_x.xml")
    if "\x00" in xml:
        raise PdfOptionError("Factur-X XML must not contain NUL", field="factur_x.xml")
    if len(xml.encode("utf-8")) > _MAX_FACTUR_X_BYTES:
        raise PdfOptionError(f"Factur-X XML exceeds {_MAX_FACTUR_X_BYTES} bytes", field="factur_x.xml")
    if _FACTUR_X_FORBIDDEN_DECLARATION.search(xml):
        raise PdfOptionError("Factur-X XML must not contain DOCTYPE or ENTITY declarations", field="factur_x.xml")
    level = _normalize_factur_x_level(source.get("level", "en16931"))
    file_name = source.get("file_name", "factur-x.xml")
    if not isinstance(file_name, str) or not file_name.strip() or "\x00" in file_name:
        raise PdfOptionError("Factur-X file_name must be a non-empty string without NUL", field="factur_x.file_name")
    version = source.get("version", "1.0")
    if not isinstance(version, str) or not version.strip() or "\x00" in version:
        raise PdfOptionError("Factur-X version must be a non-empty string without NUL", field="factur_x.version")
    return {"xml": xml, "level": level, "file_name": file_name, "version": version}


class FacturX:
    """Fluent Factur-X/ZUGFeRD hybrid invoice spec (CII XML in a PDF/A-3b).

    ``xml`` is supplied by the application and is embedded as ``factur-x.xml``
    with the PDF ``/Data`` relationship; the XMP metadata declares the
    conformance level (``MINIMUM``, ``BASIC WL``, ``BASIC``, ``EN16931`` or
    ``EXTENDED``). The library does not validate the XML against the Factur-X
    schema; validate it with external Factur-X tooling.
    """

    def __init__(
        self,
        xml: str,
        level: str = "en16931",
        file_name: str = "factur-x.xml",
        version: str = "1.0",
    ) -> None:
        self._spec: dict[str, str] = {"xml": xml, "level": level, "file_name": file_name, "version": version}
        _normalize_factur_x_spec(self._spec)

    def _with(self, **changes: str) -> FacturX:
        spec = {**self._spec, **changes}
        _normalize_factur_x_spec(spec)
        self._spec = spec
        return self

    def with_level(self, level: str) -> FacturX:
        """Set the Factur-X conformance level declared in the metadata."""
        return self._with(level=level)

    def with_file_name(self, file_name: str) -> FacturX:
        """Set the embedded file name."""
        return self._with(file_name=file_name)

    def with_version(self, version: str) -> FacturX:
        """Set the Factur-X version declared in the metadata."""
        return self._with(version=version)

    def to_dict(self) -> dict[str, str]:
        """Plain ``factur_x`` mapping (level normalized to its XMP label)."""
        return dict(_normalize_factur_x_spec(self._spec))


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

    def with_factur_x(self, factur_x: FacturX | dict[str, Any] | str) -> PdfProfile:
        """Attach a Factur-X/ZUGFeRD invoice and select PDF/A-3b."""
        self._set("factur_x", factur_x)
        return self._set("pdf_a", "3b")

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
        if isinstance(options.get("factur_x"), FacturX):
            options["factur_x"] = options["factur_x"].to_dict()
        return options
