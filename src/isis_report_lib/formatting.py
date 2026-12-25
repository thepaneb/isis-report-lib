"""Locale-aware value formatting (Babel/CLDR).

The locale comes from ``meta.locale`` (default ``"pt-BR"``) and drives the
``int``/``float``/``percent``/``currency``/``date`` masks. ``meta.currency``
optionally overrides the currency code (default: the locale's territory currency).
"""

import contextlib
import datetime
import decimal
import re
from functools import lru_cache, partial
from typing import Any

from babel.core import Locale, UnknownLocaleError
from babel.dates import format_date as _format_date
from babel.dates import format_datetime as _format_datetime
from babel.dates import format_time as _format_time
from babel.numbers import (
    NumberFormatError,
    format_currency,
    format_decimal,
    format_percent,
    get_territory_currencies,
    parse_pattern,
)

from isis_report_lib.errors import FormattingError

DEFAULT_LOCALE = "pt-BR"

_INT_PATTERN = "#,##0"
_FLOAT_PATTERN = "#,##0.00"
_PERCENT_PATTERN = "#,##0.00%"
_NAMED_MASKS = {"str", "int", "float", "percent", "currency", "bool", "date", "time", "datetime", "sparkline"}
_ROUNDINGS = {
    "half_even": decimal.ROUND_HALF_EVEN,
    "half_up": decimal.ROUND_HALF_UP,
    "half_down": decimal.ROUND_HALF_DOWN,
    "up": decimal.ROUND_UP,
    "down": decimal.ROUND_DOWN,
    "ceiling": decimal.ROUND_CEILING,
    "floor": decimal.ROUND_FLOOR,
}
_DATE_PATTERN_CHARS = set("yYuMdDhHmsS Ea/.,:-")
_NUMBER_PATTERN_CHARS = set("#0.,;% '-")


_LABELS = {
    "en": {
        "yes": "Yes",
        "no": "No",
        "summary": "Summary",
        "item": "Item",
        "value": "Value",
        "table": "Table",
        "ref": "Ref",
        "note": "Note",
        "target": "Target",
    },
    "pt": {
        "yes": "Sim",
        "no": "Não",
        "summary": "Resumo",
        "item": "Item",
        "value": "Valor",
        "table": "Tabela",
        "ref": "Ref.",
        "note": "Nota",
        "target": "Meta",
    },
    "es": {
        "yes": "Sí",
        "no": "No",
        "summary": "Resumen",
        "item": "Elemento",
        "value": "Valor",
        "table": "Tabla",
        "ref": "Ref.",
        "note": "Nota",
        "target": "Meta",
    },
    "fr": {
        "yes": "Oui",
        "no": "Non",
        "summary": "Résumé",
        "item": "Élément",
        "value": "Valeur",
        "table": "Tableau",
        "ref": "Réf.",
        "note": "Note",
        "target": "Cible",
    },
    "de": {
        "yes": "Ja",
        "no": "Nein",
        "summary": "Zusammenfassung",
        "item": "Eintrag",
        "value": "Wert",
        "table": "Tabelle",
        "ref": "Ref.",
        "note": "Hinweis",
        "target": "Ziel",
    },
    "it": {
        "yes": "Sì",
        "no": "No",
        "summary": "Riepilogo",
        "item": "Voce",
        "value": "Valore",
        "table": "Tabella",
        "ref": "Rif.",
        "note": "Nota",
        "target": "Obiettivo",
    },
    "nl": {
        "yes": "Ja",
        "no": "Nee",
        "summary": "Samenvatting",
        "item": "Item",
        "value": "Waarde",
        "table": "Tabel",
        "ref": "Ref.",
        "note": "Opmerking",
        "target": "Doel",
    },
    "ja": {
        "yes": "はい",
        "no": "いいえ",
        "summary": "概要",
        "item": "項目",
        "value": "値",
        "table": "表",
        "ref": "参照",
        "note": "注記",
        "target": "目標",
    },
    "ar": {
        "yes": "نعم",
        "no": "لا",
        "summary": "ملخص",
        "item": "عنصر",
        "value": "قيمة",
        "table": "جدول",
        "ref": "مرجع",
        "note": "ملاحظة",
        "target": "هدف",
    },
    "pl": {
        "yes": "Tak",
        "no": "Nie",
        "summary": "Podsumowanie",
        "item": "Pozycja",
        "value": "Wartość",
        "table": "Tabela",
        "ref": "Odn.",
        "note": "Uwaga",
        "target": "Cel",
    },
    "tr": {
        "yes": "Evet",
        "no": "Hayır",
        "summary": "Özet",
        "item": "Öğe",
        "value": "Değer",
        "table": "Tablo",
        "ref": "Ref.",
        "note": "Not",
        "target": "Hedef",
    },
    "ko": {
        "yes": "예",
        "no": "아니요",
        "summary": "요약",
        "item": "항목",
        "value": "값",
        "table": "표",
        "ref": "참조",
        "note": "참고",
        "target": "목표",
    },
    "zh": {
        "yes": "是",
        "no": "否",
        "summary": "摘要",
        "item": "項目",
        "value": "數值",
        "table": "表格",
        "ref": "參照",
        "note": "備註",
        "target": "目標",
    },
    "sv": {
        "yes": "Ja",
        "no": "Nej",
        "summary": "Sammanfattning",
        "item": "Post",
        "value": "Värde",
        "table": "Tabell",
        "ref": "Ref.",
        "note": "Notering",
        "target": "Mål",
    },
    "uk": {
        "yes": "Так",
        "no": "Ні",
        "summary": "Підсумок",
        "item": "Елемент",
        "value": "Значення",
        "table": "Таблиця",
        "ref": "Прим.",
        "note": "Примітка",
        "target": "Ціль",
    },
    "th": {
        "yes": "ใช่",
        "no": "ไม่ใช่",
        "summary": "สรุป",
        "item": "รายการ",
        "value": "ค่า",
        "table": "ตาราง",
        "ref": "อ้างอิง",
        "note": "หมายเหตุ",
        "target": "เป้าหมาย",
    },
    "fa": {
        "yes": "بله",
        "no": "خیر",
        "summary": "خلاصه",
        "item": "مورد",
        "value": "مقدار",
        "table": "جدول",
        "ref": "مرجع",
        "note": "یادداشت",
        "target": "هدف",
    },
}


def localized_label(locale: str | None, key: str) -> str:
    """Human-facing built-in label for the locale (20-locale matrix, English fallback).

    Used for display values (the ``bool`` mask, summary/notes headers and the
    chart Target column). Sheet names, CSV markers and CLI messages stay in
    English as stable identifiers.
    """
    language = (locale or "").replace("_", "-").split("-")[0].lower()
    labels = _LABELS.get(language, _LABELS["en"])
    return labels.get(key, _LABELS["en"].get(key, key))


_CUSTOM_MASKS: dict[str, Any] = {}
_plugins_loaded = False


def register_mask(name: str, formatter: Any) -> None:
    """Register a custom ``format_mask`` (built-in names cannot be overridden).

    ``formatter`` is called as ``formatter(value, field)`` where ``field`` is
    the layout field dict (or ``None``) and must return the display text.
    """
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Invalid mask name (must be a non-empty string): {name!r}")
    clean = name.strip()
    if clean in _NAMED_MASKS:
        raise ValueError(f"Cannot override the built-in mask {clean!r}")
    if not callable(formatter):
        raise ValueError(f"Invalid mask formatter (must be callable): {formatter!r}")
    _CUSTOM_MASKS[clean] = formatter


def _load_mask_plugins() -> None:
    """Load ``isis_report_lib.masks`` entry points once (broken ones are skipped)."""
    global _plugins_loaded
    if _plugins_loaded:
        return
    _plugins_loaded = True
    from importlib.metadata import entry_points

    try:
        entries = entry_points(group="isis_report_lib.masks")
    except Exception:  # noqa: BLE001 - packaging metadata is optional
        return
    for entry in entries:
        try:
            formatter = entry.load()
        except Exception:  # noqa: BLE001, S112 - a broken plugin must not break reports
            continue
        try:
            register_mask(entry.name, formatter)
        except ValueError:
            continue


def available_masks() -> dict[str, Any]:
    """Custom masks registered in code or through ``isis_report_lib.masks`` entry points."""
    _load_mask_plugins()
    return dict(_CUSTOM_MASKS)


@contextlib.contextmanager
def _rounding_context(spec: str | None):
    """Temporarily set the Decimal rounding used by Babel's quantization."""
    if spec is None:
        yield
        return
    with decimal.localcontext() as context:
        context.rounding = _ROUNDINGS[spec]
        yield


def _is_number_pattern(mask: str) -> bool:
    """True for a literal DecimalFormat-style number pattern (#,##0.00)."""
    return any(char in mask for char in "#0") and set(mask) <= _NUMBER_PATTERN_CHARS


def _temporal_pattern_kind(mask: str) -> str | None:
    """Classify a literal date/time pattern as ``date``, ``time`` or ``datetime``."""
    if not mask or set(mask) - _DATE_PATTERN_CHARS:
        return None
    has_date = any(char in "yMd" for char in mask)
    has_time = any(char in "HhmsS" for char in mask)
    if has_date and has_time:
        return "datetime"
    if has_date:
        return "date"
    if has_time:
        return "time"
    return None


def _is_date_pattern(mask: str) -> bool:
    """True for a literal SimpleDateFormat-style date pattern (MM/yy)."""
    return _temporal_pattern_kind(mask) in ("date", "datetime")


@lru_cache(maxsize=32)
def _zoneinfo(name: str) -> datetime.tzinfo:
    from zoneinfo import ZoneInfo

    return ZoneInfo(name)


def _field_timezone(field: Any) -> datetime.tzinfo | None:
    if not isinstance(field, dict) or field.get("timezone") is None:
        return None
    raw = field["timezone"]
    name = field.get("name") if isinstance(field.get("name"), str) else None
    location = f"layout.{name}.timezone" if name else "timezone"
    if not isinstance(raw, str) or not raw.strip():
        raise FormattingError("Invalid timezone (must be a non-empty IANA name)", field=location)
    value = raw.strip()
    try:
        return _zoneinfo(value)
    except Exception:  # noqa: BLE001 - ZoneInfoNotFoundError/ValueError and missing tzdata
        raise FormattingError(f"Unknown timezone: {value!r}", field=location) from None


def _with_timezone(value: Any, timezone: datetime.tzinfo | None) -> Any:
    if timezone is None or not isinstance(value, datetime.datetime):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=datetime.UTC)
    return value.astimezone(timezone)


def _format_temporal(
    value: Any,
    kind: str,
    loc: Locale,
    timezone: datetime.tzinfo | None,
    pattern: str | None = None,
) -> str:
    if kind == "datetime":
        if not isinstance(value, datetime.datetime):
            return str(value)
        value = _with_timezone(value, timezone)
        if pattern is None:
            return _format_datetime(value, locale=loc)
        return _format_datetime(value, format=pattern, locale=loc)
    if kind == "time":
        if not isinstance(value, (datetime.datetime, datetime.time)):
            return str(value)
        if isinstance(value, datetime.datetime):
            value = _with_timezone(value, timezone)
        if pattern is None:
            return _format_time(value, locale=loc)
        return _format_time(value, format=pattern, locale=loc)
    if not isinstance(value, (datetime.date, datetime.datetime)):
        return str(value)
    value = _with_timezone(value, timezone)
    if pattern is None:
        return _format_date(value, locale=loc)
    return _format_date(value, format=pattern, locale=loc)


@lru_cache(maxsize=32)
def _locale(normalized_locale: str) -> Locale:
    """Return the parsed Babel ``Locale`` (cached per normalized locale)."""
    return Locale.parse(normalized_locale)


@lru_cache(maxsize=8)
def _number_pattern(pattern: str) -> Any:
    """Parse a Babel number pattern once and reuse it for every cell."""
    return parse_pattern(pattern)


@lru_cache(maxsize=64)
def _fast_symbols(normalized_locale: str) -> tuple[str, str]:
    """(group, decimal) symbols for the fast numeric path (Babel's own getters)."""
    from babel.numbers import get_decimal_symbol, get_group_symbol

    locale = _locale(normalized_locale)
    return get_group_symbol(locale), get_decimal_symbol(locale)


def _fast_number(value: int | float, pattern: str, normalized_locale: str) -> str | None:
    """Babel-equivalent formatting for the default patterns (None when unsure).

    Mirrors ``babel.numbers.NumberPattern.apply`` for ``#,##0``, ``#,##0.00``
    and ``#,##0.00%``: Decimal quantization (half-even), 3-digit grouping and
    the locale's group/decimal symbols. Non-finite or unquantizable values
    return None so Babel keeps handling them.
    """
    from decimal import Decimal, InvalidOperation

    if isinstance(value, bool):
        return None
    try:
        decimal_value = Decimal(value) if isinstance(value, int) else Decimal(str(value))
    except (TypeError, ValueError):
        return None
    if not decimal_value.is_finite():
        return None
    percent = pattern == _PERCENT_PATTERN
    try:
        if percent:
            decimal_value = decimal_value.scaleb(2)
        negative = decimal_value.is_signed()
        decimal_value = abs(decimal_value).normalize()
        fraction = 0 if pattern == _INT_PATTERN else 2
        rounded = decimal_value.quantize(Decimal(1) if fraction == 0 else Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None
    group, decimal_symbol = _fast_symbols(normalized_locale)
    integer, _, tail = f"{rounded:f}".partition(".")
    if len(integer) > 3:
        try:
            # C-speed grouping, then swap the separator for the locale's symbol.
            integer = f"{int(integer):,}".replace(",", group)
        except ValueError:
            # int() refuses absurdly long digit strings; group them manually.
            parts: list[str] = []
            while len(integer) > 3:
                parts.insert(0, integer[-3:])
                integer = integer[:-3]
            parts.insert(0, integer)
            integer = group.join(parts)
    text = f"{'-' if negative else ''}{integer}"
    if fraction:
        text += decimal_symbol + (tail or "0").ljust(fraction, "0")[:fraction]
    return text + ("%" if percent else "")


@lru_cache(maxsize=64)
def _currency_pattern(normalized_locale: str) -> Any:
    """Return the locale's standard currency pattern (parsed once)."""
    return _locale(normalized_locale).currency_formats["standard"]


@lru_cache(maxsize=32)
def normalize_locale(locale: str) -> str:
    """Accept ``pt-BR`` or ``pt_BR``; raise ``ValueError`` for unknown locales."""
    norm = locale.replace("-", "_")
    try:
        Locale.parse(norm)
    except (UnknownLocaleError, ValueError) as e:
        raise FormattingError(f"Unknown locale: {locale!r}", field="meta.locale") from e
    return norm


@lru_cache(maxsize=32)
def default_currency(normalized_locale: str) -> str:
    """Return the locale territory's currency code (``USD`` fallback)."""
    try:
        territory = Locale.parse(normalized_locale).territory
        codes = get_territory_currencies(territory) if territory else []
        return codes[0] if codes else "USD"
    except UnknownLocaleError as e:
        raise FormattingError(f"Unknown locale: {normalized_locale!r}", field="meta.locale") from e


def field_text(value: Any, field: dict[str, Any] | None) -> str | None:
    """Mapped display text via ``substitutions``/``missing_text``, else None.

    ``substitutions`` maps raw values (exact match, then ``str(value)`` match)
    to display strings; a ``None`` value with no substitution falls back to
    ``missing_text`` (default: unmapped, i.e. None). Non-dict ``substitutions``
    is a schema error.
    """
    if not isinstance(field, dict):
        return None
    if "substitutions" in field:
        subs = field["substitutions"]
        if not isinstance(subs, dict):
            name = field.get("name") if isinstance(field.get("name"), str) else None
            raise FormattingError(
                f"Invalid substitutions (must be an object): {subs!r}",
                field=f"layout.{name}.substitutions" if name else "substitutions",
            )
        try:
            if value in subs:
                return str(subs[value])
        except TypeError:
            pass
        if value is not None and str(value) in subs:
            return str(subs[str(value)])
    if value is None and "missing_text" in field:
        missing = field["missing_text"]
        return "" if missing is None else str(missing)
    return None


def _format_plain(
    value: Any,
    format_mask: str,
    locale: str = DEFAULT_LOCALE,
    currency: str | None = None,
    field: dict[str, Any] | None = None,
) -> str:
    """Format a value according to the mask and locale (no Markdown rendering)."""
    mapped = field_text(value, field)
    if mapped is not None:
        return mapped
    if value is None:
        return ""
    if format_mask == "sparkline":
        from isis_report_lib.charts import sparkline

        options = field if isinstance(field, dict) else {}
        try:
            return sparkline(
                value,
                kind=options.get("spark_kind", "line"),
                color=options.get("spark_color", "#0A2F46"),
            )
        except ValueError as error:
            name = field.get("name") if isinstance(field, dict) and isinstance(field.get("name"), str) else None
            raise FormattingError(str(error), field=f"layout.{name}.spark_kind" if name else "spark_kind") from None
    norm = normalize_locale(locale)
    rounding = field.get("rounding") if isinstance(field, dict) else None
    if rounding is not None and rounding not in _ROUNDINGS:
        name = field.get("name") if isinstance(field, dict) and isinstance(field.get("name"), str) else None
        raise FormattingError(
            f"Unknown rounding mode: {rounding!r} (expected one of {sorted(_ROUNDINGS)})",
            field=f"layout.{name}.rounding" if name else "rounding",
        )
    if format_mask == "str":
        # Nothing locale-dependent: skip the locale/timezone resolution below.
        return str(value)
    if format_mask not in _NAMED_MASKS:
        loc = _locale(norm)
        timezone = _field_timezone(field)
        _load_mask_plugins()
        custom = _CUSTOM_MASKS.get(format_mask)
        if custom is not None:
            return str(custom(value, field if isinstance(field, dict) else None))
        kind = _temporal_pattern_kind(format_mask)
        if kind is not None:
            return _format_temporal(value, kind, loc, timezone, pattern=format_mask)
        if _is_number_pattern(format_mask):
            try:
                with _rounding_context(rounding):
                    return format_decimal(value, format=format_mask, locale=loc)
            except (ValueError, TypeError, NumberFormatError, ArithmeticError):
                return str(value)
    if format_mask == "int":
        try:
            integer = int(value)
            fast = _fast_number(integer, _INT_PATTERN, norm) if rounding is None else None
            if fast is not None:
                return fast
            with _rounding_context(rounding):
                return format_decimal(integer, format=_number_pattern(_INT_PATTERN), locale=_locale(norm))
        except (ValueError, TypeError, NumberFormatError, ArithmeticError):
            return str(value)
    if format_mask == "float":
        try:
            decimal_number = float(value)
            fast = _fast_number(decimal_number, _FLOAT_PATTERN, norm) if rounding is None else None
            if fast is not None:
                return fast
            with _rounding_context(rounding):
                return format_decimal(decimal_number, format=_number_pattern(_FLOAT_PATTERN), locale=_locale(norm))
        except (ValueError, TypeError, NumberFormatError, ArithmeticError):
            return str(value)
    if format_mask == "percent":
        try:
            percent_number = float(value)
            fast = _fast_number(percent_number, _PERCENT_PATTERN, norm) if rounding is None else None
            if fast is not None:
                return fast
            with _rounding_context(rounding):
                return format_percent(percent_number, format=_number_pattern(_PERCENT_PATTERN), locale=_locale(norm))
        except (ValueError, TypeError, NumberFormatError, ArithmeticError):
            return str(value)
    if format_mask == "currency":
        loc = _locale(norm)
        code = currency or default_currency(norm)
        try:
            with _rounding_context(rounding):
                return format_currency(float(value), code, format=_currency_pattern(norm), locale=loc)
        except (ValueError, TypeError, NumberFormatError, ArithmeticError):
            return str(value)
    if format_mask == "bool":
        yes, no = localized_label(locale, "yes"), localized_label(locale, "no")
        if isinstance(value, str):
            return yes if value.strip().lower() in {"true", "yes", "y", "1", "sim", "ja", "oui", "sí", "si"} else no
        return yes if value else no
    if format_mask in ("date", "time", "datetime"):
        return _format_temporal(value, format_mask, _locale(norm), _field_timezone(field))
    return str(value)


_MARKDOWN_BOLD = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)
_MARKDOWN_ITALIC = re.compile(r"\*(.+?)\*", re.DOTALL)
_MARKDOWN_CODE = re.compile(r"`(.+?)`", re.DOTALL)


def render_markdown(text: str) -> Any:
    """Render a safe Markdown subset for HTML cells.

    The text is HTML-escaped first; only then are ``**bold**``, ``*italic*`` and
    ``code`` spans replaced by their tags, so cell content can never inject HTML.
    """
    from markupsafe import Markup, escape

    escaped = str(escape(text))
    escaped = _MARKDOWN_BOLD.sub(r"<strong>\1</strong>", escaped)
    escaped = _MARKDOWN_ITALIC.sub(r"<em>\1</em>", escaped)
    escaped = _MARKDOWN_CODE.sub(r"<code>\1</code>", escaped)
    # The text is escaped before the fixed tag substitutions, so no
    # caller-controlled HTML can reach the output (STANDARDS 3.2 exception).
    return Markup(escaped)  # noqa: S704 - escaped first (STANDARDS 3.2); nosemgrep: isis-markup-outside-charts, explicit-unescape-with-markup


def format_value(
    value: Any,
    format_mask: str,
    locale: str = DEFAULT_LOCALE,
    currency: str | None = None,
    field: dict[str, Any] | None = None,
    markdown: bool = False,
) -> str:
    """Format a value according to the mask and locale.

    Masks: ``str`` - ``int`` - ``float`` - ``percent`` (fraction, e.g. ``0.09`` -> ``9%``) -
    ``currency`` - ``bool`` (``Yes``/``No``) - ``date`` - ``time`` - ``datetime``
    (date/time/datetime objects are localized; strings and incompatible values
    pass through) - ``sparkline`` (list of numbers -> inline SVG nanoplot;
    ``spark_kind`` ``line``|``bar`` and ``spark_color`` field options).
    Field ``timezone`` (IANA name, stdlib ``zoneinfo``) converts datetime values
    for temporal masks and temporal literal patterns (naive datetimes are treated
    as UTC when converting). ``None`` -> ``""``.

    ``field`` (the layout field definition) applies ``substitutions`` first,
    then ``missing_text`` for ``None`` - see :func:`field_text`. With
    ``markdown=True`` and ``field["markdown"]`` the text is rendered as a safe
    Markdown subset (HTML output only). Templates pass the current field;
    direct callers may omit it (previous behavior).
    """
    text = _format_plain(value, format_mask, locale, currency, field)
    if markdown and isinstance(field, dict) and field.get("markdown") is True:
        return render_markdown(text)
    return text


def formatter_for(meta: dict[str, Any]):
    """Build the ``fmt(value, mask)`` helper bound to the payload's locale/currency."""
    return partial(
        format_value,
        locale=meta.get("locale", DEFAULT_LOCALE),
        currency=meta.get("currency"),
        markdown=True,
    )


def make_column_formatter(
    mask: str,
    field: dict[str, Any] | None,
    locale: str = DEFAULT_LOCALE,
    currency: str | None = None,
) -> Any:
    """Return ``f(value) -> str`` for a resolved column (CSV/Markdown/text exports)."""
    norm = normalize_locale(locale)
    has_field_text = isinstance(field, dict) and (field.get("missing_text") is not None or field.get("substitutions"))
    if mask == "str" and not has_field_text:
        return lambda value: "" if value is None else str(value)
    if mask == "bool" and not has_field_text:
        yes, no = localized_label(norm, "yes"), localized_label(norm, "no")

        def _fmt_bool(value: Any) -> str:
            if value is None:
                return ""
            if isinstance(value, str):
                return yes if value.strip().lower() in {"true", "yes", "y", "1", "sim", "ja", "oui", "s�", "si"} else no
            return yes if value else no

        return _fmt_bool
    if not has_field_text and not (isinstance(field, dict) and field.get("markdown")):
        # Common path: no substitutions/missing_text/markdown; keep full format_value semantics.
        def _fmt(value: Any) -> str:
            if value is None:
                return ""
            return _format_plain(value, mask, norm, currency, field)

        return _fmt
    return lambda value: format_value(value, mask, norm, currency, field)


CONDITION_OPS = (
    "equals",
    "not_equals",
    "in",
    "not_in",
    "gt",
    "gte",
    "lt",
    "lte",
    "between",
    "contains",
    "is_null",
    "not_null",
)

STYLE_KEYS = ("color", "background", "bold", "italic")

FOOTNOTE_MARKS = ("*", "†", "‡", "§", "‖", "¶")


def normalize_footnote(spec: Any, where: str) -> dict[str, Any]:
    """Normalize a footnote to ``{"mark": str | None, "text": str}``.

    Shorthand: a plain string is the note text (mark auto-assigned later).
    Explicit form: ``{"text": ..., "mark": ...}`` (mark optional). Marks are
    validated and auto-assigned by :func:`assign_footnote_marks`.
    """
    if isinstance(spec, str):
        if not spec:
            raise ValueError(f"Invalid empty footnote for {where}")
        return {"mark": None, "text": spec}
    if isinstance(spec, dict):
        unknown = [k for k in spec if k not in ("mark", "text")]
        if unknown:
            raise ValueError(f"Invalid footnote keys {unknown!r} for {where}")
        text = spec.get("text")
        if not isinstance(text, str) or not text:
            raise ValueError(f"Invalid footnote text for {where}")
        mark = spec.get("mark")
        if mark is not None and (not isinstance(mark, str) or not mark):
            raise ValueError(f"Invalid footnote mark for {where}")
        return {"mark": mark, "text": text}
    raise ValueError(f"Invalid footnote for {where} (need text or {{mark, text}})")


def assign_footnote_marks(fields: list[dict[str, Any]], state: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fill auto marks (``*†‡§‖¶`` then numbers) in a normalized field list.

    ``state`` carries ``{"used": set, "by_text": dict, "auto": int}`` across
    calls so numbering is deterministic in render order. Same text reuses its
    mark; an explicit mark colliding with another text raises ``ValueError``.
    """
    if state is None:
        state = {"used": set(), "by_text": {}, "auto": 0}
    for f in fields:
        note = f.get("footnote") if isinstance(f, dict) else None
        if not isinstance(note, dict):
            continue
        mark, text = note.get("mark"), note.get("text")
        if text in state["by_text"]:
            mark = state["by_text"][text]
            if note.get("mark") is not None and note["mark"] != mark:
                raise ValueError("Conflicting footnote marks for the same note")
        else:
            if mark is None:
                while True:
                    n = state["auto"]
                    candidate = FOOTNOTE_MARKS[n] if n < len(FOOTNOTE_MARKS) else str(n - len(FOOTNOTE_MARKS) + 1)
                    state["auto"] += 1
                    if candidate not in state["used"]:
                        mark = candidate
                        break
            elif mark in state["used"]:
                raise ValueError("Duplicate footnote mark for different notes")
            state["by_text"][text] = mark
        note["mark"] = mark
        state["used"].add(mark)
    return state


def _parse_hex_color(spec: Any, where: str) -> tuple[int, int, int]:
    if not isinstance(spec, str) or not spec.startswith("#"):
        raise ValueError(f"Invalid color for {where} (need #rrggbb): {spec!r}")
    hexpart = spec[1:]
    if len(hexpart) == 3:
        hexpart = "".join(c * 2 for c in hexpart)
    if len(hexpart) != 6:
        raise ValueError(f"Invalid color for {where} (need #rrggbb): {spec!r}")
    try:
        return int(hexpart[0:2], 16), int(hexpart[2:4], 16), int(hexpart[4:6], 16)
    except ValueError as e:
        raise ValueError(f"Invalid color for {where} (need #rrggbb): {spec!r}") from e


def normalize_color_scale(spec: Any, where: str) -> dict[str, str]:
    """Validate a ``color_scale`` (``{min, max}`` #rrggbb colors)."""
    if not isinstance(spec, dict):
        raise ValueError(f"Invalid color_scale for {where} (need {{min, max}} colors): {spec!r}")
    unknown = [k for k in spec if k not in ("min", "max")]
    if unknown or "min" not in spec or "max" not in spec:
        raise ValueError(f"Invalid color_scale for {where} (need {{min, max}} colors): {spec!r}")
    _parse_hex_color(spec["min"], where)
    _parse_hex_color(spec["max"], where)
    return {"min": spec["min"], "max": spec["max"]}


def color_scale_fill(value: float, low: float, high: float, min_color: str, max_color: str) -> str:
    """Interpolate a ``#rrggbb`` fill between min/max colors (clamped)."""
    lo_rgb, hi_rgb = _parse_hex_color(min_color, "color_scale"), _parse_hex_color(max_color, "color_scale")
    t = 0.5 if high == low else min(1.0, max(0.0, (value - low) / (high - low)))
    mixed = tuple(round(lo + (hi - lo) * t) for lo, hi in zip(lo_rgb, hi_rgb, strict=True))
    return f"#{mixed[0]:02X}{mixed[1]:02X}{mixed[2]:02X}"


SPARK_BLOCKS = (" ", "▁", "▂", "▃", "▄", "▅", "▆", "▇", "█")


def sparkline_text(value: Any) -> str:
    """Unicode block-art nanoplot (``""`` when there is no data).

    Text-safe fallback for CSV/XLSX, where inline SVG cannot be embedded.
    """
    from isis_report_lib.charts import _spark_numbers

    numbers = _spark_numbers(value)
    if not numbers:
        return ""
    lo, hi = min(numbers), max(numbers)
    span = (hi - lo) or 1.0
    return "".join(SPARK_BLOCKS[1 + int((v - lo) / span * 7)] for v in numbers)


def match_rule(value: Any, rule: dict[str, Any]) -> bool:
    """Match a value against every comparison operator in the rule (AND).

    Operators: ``equals`` · ``not_equals`` · ``in`` · ``not_in`` ·
    ``gt`` · ``gte`` · ``lt`` · ``lte`` · ``between`` (``[lo, hi]``,
    inclusive) · ``contains`` (substring of the stringified value) ·
    ``is_null`` · ``not_null``. Style keys (``color`` …) and unknown keys
    are ignored here (``cell_style_dict`` rejects the latter). A rule with
    no comparison operator matches everything (catch-all default).
    """
    matched = False
    for op in CONDITION_OPS:
        if op not in rule:
            continue
        matched = True
        expected = rule[op]
        if op == "equals":
            if not value == expected:
                return False
        elif op == "not_equals":
            if not value != expected:
                return False
        elif op == "in":
            try:
                if value not in expected:
                    return False
            except TypeError:
                return False
        elif op == "not_in":
            try:
                if value in expected:
                    return False
            except TypeError:
                return False
        elif op == "is_null":
            if value is not None:
                return False
        elif op == "not_null":
            if value is None:
                return False
        elif op == "between":
            try:
                lo, hi = expected
            except (TypeError, ValueError) as e:
                raise ValueError(f"'between' needs a [lo, hi] pair: {rule!r}") from e
            try:
                if not lo <= value <= hi:
                    return False
            except TypeError:
                return False
        elif op == "contains":
            if not isinstance(expected, str):
                raise ValueError(f"'contains' needs a string needle: {rule!r}")
            if value is None or expected not in str(value):
                return False
        else:  # gt / gte / lt / lte
            try:
                if op == "gt":
                    ok = bool(value > expected)
                elif op == "gte":
                    ok = bool(value >= expected)
                elif op == "lt":
                    ok = bool(value < expected)
                else:
                    ok = bool(value <= expected)
            except TypeError:
                return False
            if not ok:
                return False
    if not matched:
        raise ValueError(f"Rule has no known operator: {rule!r}")
    return True


RELATIVE_OPS = ("max", "min", "above_average")
VALIDATION_TYPES = ("list", "number")
ROW_RULE_KEYS = CONDITION_OPS + STYLE_KEYS + ("field",)


def normalize_row_rules(spec: Any, where: str = "row_rules") -> list[dict[str, Any]]:
    """Validate row-level rules (``[{field, operator(s), style}]``)."""
    if spec is None:
        return []
    if not isinstance(spec, list):
        raise ValueError(f"Invalid {where} (must be a list): {spec!r}")
    rules: list[dict[str, Any]] = []
    for rule in spec:
        if not isinstance(rule, dict):
            raise ValueError(f"Invalid {where} entry (must be an object): {rule!r}")
        unknown = set(rule) - set(ROW_RULE_KEYS)
        if unknown:
            raise ValueError(f"Invalid {where} keys {sorted(unknown)!r}: {rule!r}")
        field = rule.get("field")
        if not isinstance(field, str) or not field.strip():
            raise ValueError(f"Invalid {where} field: {rule!r}")
        if not any(key in CONDITION_OPS for key in rule):
            raise ValueError(f"Invalid {where} entry (needs a comparison operator): {rule!r}")
        style = {key: rule[key] for key in STYLE_KEYS if key in rule}
        if not style:
            raise ValueError(f"Invalid {where} entry (needs a style key): {rule!r}")
        normalized: dict[str, Any] = {"field": field.strip()}
        normalized.update({key: value for key, value in rule.items() if key in CONDITION_OPS})
        for key in ("color", "background"):
            if key in style:
                red, green, blue = _parse_hex_color(style[key], f"{where}.{key}")
                style[key] = f"#{red:02x}{green:02x}{blue:02x}"
        normalized.update(style)
        rules.append(normalized)
    return rules


def match_row_rule(row: Any, rules: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Style dict of the first matching row rule ({} when none match)."""
    for rule in rules or []:
        if not isinstance(rule, dict):
            continue
        field = rule.get("field")
        condition = {key: value for key, value in rule.items() if key in CONDITION_OPS}
        value = row.get(field) if isinstance(row, dict) and field in row else None
        if match_rule(value, condition):
            return {key: rule[key] for key in STYLE_KEYS if key in rule}
    return {}


def _style_css(style: dict[str, Any]) -> str:
    """Inline CSS for a style dict (color/background/bold/italic)."""
    parts = []
    if style.get("color"):
        parts.append(f"color:{style['color']}")
    if style.get("background"):
        parts.append(f"background:{style['background']}")
    if style.get("bold"):
        parts.append("font-weight:bold")
    if style.get("italic"):
        parts.append("font-style:italic")
    return ";".join(parts)


def row_style(row: Any, rules: list[dict[str, Any]] | None) -> str:
    """Inline CSS for the first matching row rule ("" when none match)."""
    return _style_css(match_row_rule(row, rules))


_WIDTH_RE = re.compile(r"^\d+(?:\.\d+)?(?:%|ch|px|em|rem|pt|in|cm|mm)$")


def normalize_column_width(spec: Any, where: str) -> str:
    """Validate a column width: a positive number (percent) or a CSS length."""
    if isinstance(spec, bool):
        raise ValueError(f"Invalid {where} (must be a positive number or CSS length): {spec!r}")
    if isinstance(spec, (int, float)):
        if spec <= 0 or spec > 100:
            raise ValueError(f"Invalid {where} (percentage must be between 0 and 100): {spec!r}")
        return f"{spec:g}%"
    if isinstance(spec, str) and _WIDTH_RE.match(spec.strip()):
        number = re.match(r"[\d.]+", spec.strip())
        if number is None or float(number.group(0)) <= 0:
            raise ValueError(f"Invalid {where} (must be positive): {spec!r}")
        return spec.strip()
    raise ValueError(f"Invalid {where} (must be a positive number or CSS length): {spec!r}")


def normalize_validation(spec: Any, where: str) -> dict[str, Any]:
    """Validate a field ``validation`` spec (list of values or numeric range)."""
    if not isinstance(spec, dict):
        raise ValueError(f"Invalid {where} (must be an object)")
    unknown = set(spec) - {"type", "values", "min", "max"}
    if unknown:
        raise ValueError(f"Invalid {where} keys {sorted(unknown)!r} (expected type|values|min|max)")
    kind = spec.get("type")
    if kind not in VALIDATION_TYPES:
        raise ValueError(f"Invalid {where}.type {kind!r} (expected list|number)")
    if kind == "list":
        values = spec.get("values")
        if not isinstance(values, (list, tuple)) or not values:
            raise ValueError(f"Invalid {where}.values (must be a non-empty list)")
        cleaned = []
        for value in values:
            if value is None or isinstance(value, (dict, list, bool)):
                raise ValueError(f"Invalid {where}.values item: {value!r}")
            text = str(value)
            if "," in text or '"' in text:
                raise ValueError(f"Invalid {where}.values item (no commas or quotes): {value!r}")
            cleaned.append(text)
        return {"type": "list", "values": cleaned}
    low, high = spec.get("min"), spec.get("max")
    for label, value in (("min", low), ("max", high)):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError(f"Invalid {where}.{label} (must be a number)")
    if low is None and high is None:
        raise ValueError(f"Invalid {where} (number validation needs min or max)")
    if low is not None and high is not None and float(low) > float(high):
        raise ValueError(f"Invalid {where} (min must be <= max)")
    out: dict[str, Any] = {"type": "number"}
    if low is not None:
        out["min"] = low
    if high is not None:
        out["max"] = high
    return out


def _relative_match(value: Any, rule: dict[str, Any], field_def: dict[str, Any]) -> bool:
    """Column-relative rule keys (``max``/``min``/``above_average``) against value_domain."""
    domain = field_def.get("value_domain")
    if not isinstance(domain, (list, tuple)) or len(domain) != 3:
        return False
    if isinstance(value, bool):
        return False
    try:
        number = float(value)
        low, high, average = (float(item) for item in domain)
    except (TypeError, ValueError):
        return False
    if rule.get("max") is True:
        return number >= high
    if rule.get("min") is True:
        return number <= low
    if rule.get("above_average") is True:
        return number > average
    return False


def cell_style_dict(value: Any, field_def: dict[str, Any]) -> dict[str, Any]:
    """First matching ``cell_rules`` entry as a style dict ({} when none match).

    Rule form: ``{"gte": 1000, "lt": 5000, "color": "#C00000", "bold": True}``
    - all comparison operators in the rule must hold (AND); a rule with no
    comparison operator is a catch-all default. Column-relative keys ``max``,
    ``min`` and ``above_average`` compare against the field's computed
    ``value_domain`` (see ``layout``). Style keys are any of
    ``color``/``background``/``bold``/``italic``.
    """
    for rule in field_def.get("cell_rules", []) or []:
        if not isinstance(rule, dict):
            raise ValueError(f"Invalid cell rule (must be an object): {rule!r}")
        unknown = [k for k in rule if k not in CONDITION_OPS + STYLE_KEYS + RELATIVE_OPS]
        if unknown:
            raise ValueError(f"Invalid cell rule keys {unknown!r}: {rule!r}")
        relative = [k for k in rule if k in RELATIVE_OPS]
        if relative and not _relative_match(value, rule, field_def):
            continue
        plain = {k: v for k, v in rule.items() if k not in RELATIVE_OPS}
        if not any(k in CONDITION_OPS for k in plain) or match_rule(value, plain):
            return {k: rule[k] for k in STYLE_KEYS if k in rule}
    return {}


def cell_style(value: Any, field_def: dict[str, Any]) -> str:
    """First matching ``cell_rules`` entry as inline CSS ("" when none match).

    A ``color_scale`` gradient fill applies when no rule set a background and
    the field carries a computed ``color_domain``; a ``data_bar`` field with a
    ``data_domain`` gets an in-cell bar as a background gradient (XLSX keeps
    the native Excel data bars).
    """
    style = cell_style_dict(value, field_def)
    parts = []
    if style.get("color"):
        parts.append(f"color:{style['color']}")
    background = style.get("background") or scale_fill(value, field_def)
    if background:
        parts.append(f"background:{background}")
    elif (bar := data_bar_fill(value, field_def)) is not None:
        parts.append(f"background-image:{bar}")
    if style.get("bold"):
        parts.append("font-weight:bold")
    if style.get("italic"):
        parts.append("font-style:italic")
    return ";".join(parts)


def data_bar_fill(value: Any, field_def: dict[str, Any] | None) -> str | None:
    """In-cell bar gradient for ``data_bar`` fields with a ``data_domain`` (else None)."""
    if not isinstance(field_def, dict) or field_def.get("data_bar") is not True:
        return None
    domain = field_def.get("data_domain")
    if not isinstance(domain, (list, tuple)) or len(domain) != 2:
        return None
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    try:
        low, high = float(domain[0]), float(domain[1])
    except (TypeError, ValueError):
        return None
    span = high - low
    fraction = 0.0 if span <= 0 else min(max((number - low) / span, 0.0), 1.0)
    percent = round(fraction * 100)
    return f"linear-gradient(to right, #0A2F46 {percent}%, transparent {percent}%)"


TABLE_PART_LOCATIONS = ("header", "title", "subtitle", "summary")


def normalize_part_styles(style: Any, where: str = "meta.style") -> dict[str, dict[str, Any]]:
    """Validate location-based styles (``header``/``title``/``subtitle``/``summary``)."""
    if style is None:
        return {}
    if not isinstance(style, dict):
        raise ValueError(f"Invalid {where} (must be an object)")
    unknown = set(style) - set(TABLE_PART_LOCATIONS)
    if unknown:
        raise ValueError(f"Invalid {where} locations {sorted(unknown)!r} (expected {list(TABLE_PART_LOCATIONS)})")
    out: dict[str, dict[str, Any]] = {}
    for location, spec in style.items():
        if spec is None:
            continue
        if not isinstance(spec, dict):
            raise ValueError(f"Invalid {where}.{location} (must be an object)")
        unknown_keys = set(spec) - set(STYLE_KEYS)
        if unknown_keys:
            raise ValueError(f"Invalid {where}.{location} keys {sorted(unknown_keys)!r} (expected {list(STYLE_KEYS)})")
        normalized: dict[str, Any] = {}
        for key, value in spec.items():
            if key in ("color", "background"):
                if value is None:
                    continue
                red, green, blue = _parse_hex_color(value, f"{where}.{location}.{key}")
                normalized[key] = f"#{red:02x}{green:02x}{blue:02x}"
            else:
                if not isinstance(value, bool):
                    raise ValueError(f"Invalid {where}.{location}.{key} (must be a boolean)")
                normalized[key] = value
        out[location] = normalized
    return out


def part_style(styles: dict[str, dict[str, Any]] | None, location: str) -> str:
    """Inline CSS for one document location ("" when unset)."""
    spec = (styles or {}).get(location) or {}
    parts = []
    if spec.get("color"):
        parts.append(f"color:{spec['color']}")
    if spec.get("background"):
        parts.append(f"background:{spec['background']}")
    if spec.get("bold"):
        parts.append("font-weight:bold")
    if spec.get("italic"):
        parts.append("font-style:italic")
    return ";".join(parts)


def scale_fill(value: Any, field_def: dict[str, Any] | None) -> str | None:
    """Gradient fill for ``color_scale`` fields with a ``color_domain`` (else None)."""
    if not isinstance(field_def, dict):
        return None
    scale = field_def.get("color_scale")
    domain = field_def.get("color_domain")
    if not isinstance(scale, dict) or not isinstance(domain, (list, tuple)) or len(domain) != 2:
        return None
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    try:
        return color_scale_fill(number, float(domain[0]), float(domain[1]), scale["min"], scale["max"])
    except (TypeError, ValueError, KeyError):
        return None
