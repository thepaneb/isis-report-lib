"""Value formatting tests."""

import pytest

from isis_report_lib.formatting import format_value


def test_none():
    assert format_value(None, "str") == ""


def test_int_valid():
    assert format_value(1234, "int") == "1.234"


def test_int_invalid():
    assert format_value("abc", "int") == "abc"


def test_float_valid():
    assert format_value(1234.5, "float") == "1.234,50"


def test_float_invalid():
    assert format_value("abc", "float") == "abc"


def test_date():
    assert format_value("2024-01-01", "date") == "2024-01-01"


def test_percent():
    assert format_value(0.091, "percent") == "9,10%"


def test_percent_invalid():
    assert format_value("abc", "percent") == "abc"


def test_currency():
    assert format_value(1234.5, "currency") == "R$\u00a01.234,50"


def test_currency_invalid():
    assert format_value("abc", "currency") == "abc"


def test_currency_en_us():
    assert format_value(1234.5, "currency", locale="en-US") == "$1,234.50"


def test_currency_override():
    assert format_value(1234.5, "currency", locale="pt-BR", currency="EUR") == "€\u00a01.234,50"


def test_formatting_patterns_are_cached_across_locales():
    # The locale/pattern cache must keep Babel's exact output, including
    # non-breaking/narrow spaces and currency-specific digits.
    assert format_value(1234.5, "currency", locale="de-DE") == "1.234,50\u00a0€"
    assert format_value(1234.5, "currency", locale="fr-FR") == "1\u202f234,50\u00a0€"
    assert format_value(1234.5, "currency", locale="ja-JP") == "￥1,234"
    assert format_value(1234.5, "float", locale="fr-FR") == "1\u202f234,50"
    assert format_value(1234.5, "float", locale="de-DE") == "1.234,50"


def test_float_en_us():
    assert format_value(1234.5, "float", locale="en-US") == "1,234.50"


def test_int_en_us():
    assert format_value(1234, "int", locale="en-US") == "1,234"


def test_percent_en_us():
    assert format_value(0.091, "percent", locale="en-US") == "9.10%"


def test_locale_hyphen_and_underscore_equivalent():
    assert format_value(1234.5, "float", locale="pt_BR") == format_value(1234.5, "float", locale="pt-BR")


def test_unknown_locale_raises():
    import pytest

    with pytest.raises(ValueError, match="Unknown locale"):
        format_value(1, "int", locale="xx-YY")


def test_default_currency_unknown_locale_raises():
    import pytest

    from isis_report_lib.formatting import default_currency

    with pytest.raises(ValueError, match="Unknown locale"):
        default_currency("xx_YY")


def test_match_rule_operators():
    from isis_report_lib.formatting import match_rule

    assert match_rule(5, {"gt": 3}) is True
    assert match_rule("a", {"in": ["a", "b"]}) is True
    assert match_rule(None, {"is_null": True}) is True
    assert match_rule(1, {"not_null": True, "gt": 0}) is True
    with pytest.raises(ValueError, match="no known operator"):
        match_rule(1, {"color": "red"})


def test_cell_style_first_match_wins():
    from isis_report_lib.formatting import cell_style, cell_style_dict

    field = {"cell_rules": [{"lt": 0, "color": "#C00000", "bold": True}, {"lt": 100, "italic": True}]}
    assert cell_style_dict(-5, field) == {"color": "#C00000", "bold": True}
    assert cell_style(-5, field) == "color:#C00000;font-weight:bold"
    assert cell_style_dict(50, field) == {"italic": True}
    assert cell_style(50, field) == "font-style:italic"
    assert cell_style(500, field) == ""
    assert cell_style(1, {}) == ""
    assert cell_style_dict(1, {"cell_rules": [{"background": "#EEE"}]}) == {"background": "#EEE"}
    assert cell_style(1, {"cell_rules": [{"background": "#EEE"}]}) == "background:#EEE"
    with pytest.raises(ValueError, match="Invalid cell rule keys"):
        cell_style_dict(1, {"cell_rules": [{"lt": 1, "blink": True}]})
    with pytest.raises(ValueError, match="must be an object"):
        cell_style_dict(1, {"cell_rules": ["nope"]})


def test_date_object_localized():
    import datetime

    assert format_value(datetime.date(2024, 12, 1), "date") == "1 de dez. de 2024"
    assert format_value(datetime.date(2024, 12, 1), "date", locale="en-US") == "Dec 1, 2024"


def test_date_string_passes_through():
    assert format_value("01/12/2024", "date", locale="en-US") == "01/12/2024"


def test_time_and_datetime_masks():
    import datetime

    dt = datetime.datetime(2024, 12, 1, 15, 4, 5)
    assert format_value(dt, "time", locale="pt-BR") == "15:04:05"
    assert format_value(dt, "time", locale="en-US") == "3:04:05\u202fPM"
    assert format_value(dt, "datetime", locale="pt-BR") == "1 de dez. de 2024 15:04:05"
    assert format_value(dt, "datetime", locale="en-US") == "Dec 1, 2024, 3:04:05\u202fPM"
    assert format_value(datetime.time(9, 5, 6), "time", locale="pt-BR") == "09:05:06"
    assert format_value(datetime.date(2024, 12, 1), "time") == "2024-12-01"
    assert format_value(datetime.date(2024, 12, 1), "datetime") == "2024-12-01"
    assert format_value("x", "time") == "x"
    assert format_value("x", "datetime") == "x"
    assert format_value(dt, "HH:mm", locale="pt-BR") == "15:04"
    assert format_value(dt, "HH:mm:ss", locale="en-US") == "15:04:05"
    assert format_value(dt.time(), "HH:mm", locale="pt-BR") == "15:04"
    assert format_value(dt, "MM/dd HH:mm", locale="en-US") == "12/01 15:04"
    assert format_value(datetime.date(2024, 12, 1), "HH:mm") == "2024-12-01"


def test_timezone_field_option():
    import datetime

    from isis_report_lib.errors import FormattingError

    aware = datetime.datetime(2024, 6, 1, 12, 0, 0, tzinfo=datetime.UTC)
    naive = datetime.datetime(2024, 6, 1, 12, 0, 0)
    field = {"name": "when", "timezone": "America/Sao_Paulo"}
    assert format_value(aware, "datetime", locale="en-US", field=field) == "Jun 1, 2024, 9:00:00\u202fAM"
    assert format_value(aware, "time", locale="en-US", field=field) == "9:00:00\u202fAM"
    assert format_value(aware, "date", locale="en-US", field=field) == "Jun 1, 2024"
    assert format_value(aware, "HH:mm", locale="en-US", field=field) == "09:00"
    assert format_value(naive, "time", locale="en-US", field=field) == "9:00:00\u202fAM"
    assert format_value(aware, "time", locale="en-US") == "12:00:00\u202fPM"
    assert format_value(datetime.time(12, 0), "time", locale="en-US", field=field) == "12:00:00\u202fPM"
    for value, location in [
        ("Bad/Zone", "layout.when.timezone"),
        ("", "layout.when.timezone"),
        (123, "layout.when.timezone"),
    ]:
        with pytest.raises(FormattingError) as excinfo:
            format_value(naive, "datetime", field={"name": "when", "timezone": value})
        assert excinfo.value.field == location
    with pytest.raises(FormattingError) as excinfo:
        format_value(naive, "datetime", field={"timezone": "Bad/Zone"})
    assert excinfo.value.field == "timezone"


_TEMPORAL_LOCALES = (
    "pt-BR",
    "en-US",
    "en-IN",
    "de-DE",
    "fr-FR",
    "ja-JP",
    "ar-SA",
    "it-IT",
    "nl-NL",
    "pl-PL",
    "tr-TR",
    "ko-KR",
    "zh-TW",
    "fr-CA",
    "es-MX",
    "de-AT",
    "sv-SE",
    "uk-UA",
    "th-TH",
    "fa-IR",
)
_TEMPORAL_GOLDEN = {
    "pt-BR": ("15:04:05", "1 de dez. de 2024 15:04:05"),
    "en-US": ("3:04:05\u202fPM", "Dec 1, 2024, 3:04:05\u202fPM"),
    "de-DE": ("15:04:05", "01.12.2024, 15:04:05"),
    "ja-JP": ("15:04:05", "2024/12/01 15:04:05"),
}


@pytest.mark.parametrize("locale", _TEMPORAL_LOCALES)
def test_time_datetime_locale_matrix(locale):
    import datetime

    from babel.dates import format_datetime, format_time

    dt = datetime.datetime(2024, 12, 1, 15, 4, 5)
    normalized = locale.replace("-", "_")
    assert format_value(dt, "time", locale=locale) == format_time(dt, locale=normalized)
    assert format_value(dt, "datetime", locale=locale) == format_datetime(dt, locale=normalized)
    if locale in _TEMPORAL_GOLDEN:
        time_text, datetime_text = _TEMPORAL_GOLDEN[locale]
        assert format_value(dt, "time", locale=locale) == time_text
        assert format_value(dt, "datetime", locale=locale) == datetime_text


def test_locale_cache_is_isolated():
    """Alternating locales must not leak cached patterns into each other."""
    pt = format_value(1234.5, "float", locale="pt-BR")
    en = format_value(1234.5, "float", locale="en-US")
    de = format_value(1234.5, "float", locale="de-DE")
    for _ in range(50):
        assert format_value(1234.5, "float", locale="pt-BR") == pt
        assert format_value(1234.5, "float", locale="en-US") == en
        assert format_value(1234.5, "float", locale="de-DE") == de


def test_data_bar_fill():
    from isis_report_lib.formatting import data_bar_fill

    field = {"data_bar": True, "data_domain": [0, 10]}
    assert data_bar_fill(5, field) == "linear-gradient(to right, #0A2F46 50%, transparent 50%)"
    assert data_bar_fill(-5, field).endswith("0%, transparent 0%)")
    assert data_bar_fill(20, field).endswith("100%, transparent 100%)")
    assert data_bar_fill(True, field) is None
    assert data_bar_fill("x", field) is None
    assert data_bar_fill(5, {"data_bar": False, "data_domain": [0, 10]}) is None
    assert data_bar_fill(5, {"data_bar": True}) is None
    assert data_bar_fill(5, {"data_bar": True, "data_domain": [0, 0]}).endswith("0%, transparent 0%)")
    assert data_bar_fill(5, {"data_bar": True, "data_domain": ["a", 10]}) is None


def test_cell_style_relative_rules():
    from isis_report_lib.formatting import cell_style_dict

    field = {"value_domain": [1, 10, 5], "cell_rules": [{"max": True, "bold": True}, {"min": True, "italic": True}]}
    assert cell_style_dict(10, field) == {"bold": True}
    assert cell_style_dict(1, field) == {"italic": True}
    assert cell_style_dict(5, field) == {}
    assert cell_style_dict(10, {"cell_rules": [{"max": True, "bold": True}]}) == {}
    assert cell_style_dict(True, field) == {}


def test_cell_style_above_average():
    from isis_report_lib.formatting import cell_style_dict

    field = {"value_domain": [0, 10, 4], "cell_rules": [{"above_average": True, "color": "#C00000"}]}
    assert cell_style_dict(5, field) == {"color": "#C00000"}
    assert cell_style_dict(4, field) == {}


def test_cell_style_rejects_unknown_rule_keys():
    from isis_report_lib.formatting import cell_style_dict

    with pytest.raises(ValueError, match="Invalid cell rule keys"):
        cell_style_dict(1, {"cell_rules": [{"median": True}]})


def test_normalize_part_styles_variants():
    from isis_report_lib.formatting import normalize_part_styles, part_style

    assert normalize_part_styles(None) == {}
    assert normalize_part_styles({"header": None}) == {}
    assert normalize_part_styles({"title": {"bold": True}}) == {"title": {"bold": True}}
    assert part_style({"title": {"bold": True, "italic": True}}, "title") == "font-weight:bold;font-style:italic"
    assert part_style(None, "header") == ""
    assert part_style({"header": {}}, "header") == ""


def test_markdown_cells_render_safely():
    from isis_report_lib.formatting import format_value

    field = {"markdown": True}
    assert (
        str(format_value("**bold** *it* `code`", "str", field=field, markdown=True))
        == "<strong>bold</strong> <em>it</em> <code>code</code>"
    )
    assert (
        str(format_value("<script>**x**</script>", "str", field=field, markdown=True)) == "&lt;script&gt;<strong>x</strong>&lt;/script&gt;"
    )
    # Without the HTML flag the raw text is kept (CSV/XLSX).
    assert format_value("**bold**", "str", field=field) == "**bold**"
    assert format_value("**bold**", "str", markdown=True) == "**bold**"


def test_invalid_markdown_option_rejected():
    from isis_report_lib.layout import build_report

    with pytest.raises(ValueError, match="markdown"):
        build_report([{"v": 1}], {"v": {"label": "V", "markdown": "yes"}})


def test_fast_number_edge_cases():
    from isis_report_lib.formatting import _FLOAT_PATTERN, _INT_PATTERN, _fast_number, format_value, normalize_locale

    normalized = normalize_locale("pt-BR")
    assert _fast_number(True, _INT_PATTERN, normalized) is None
    assert _fast_number(float("inf"), _FLOAT_PATTERN, normalized) is None
    assert _fast_number(float("nan"), _FLOAT_PATTERN, normalized) is None
    assert _fast_number(1e308, _FLOAT_PATTERN, normalized) is None
    assert format_value(float("inf"), "float") == "\u221e"
    assert format_value(float("-inf"), "percent") == "-\u221e%"
    assert format_value(float("nan"), "float") == "NaN,00"


def test_column_width_edge_cases():
    from isis_report_lib.formatting import normalize_column_width

    assert normalize_column_width(50, "w") == "50%"
    assert normalize_column_width(12.5, "w") == "12.5%"
    assert normalize_column_width("3.5ch", "w") == "3.5ch"
    for bad in (True, 0, 101, "0ch", "wide", None):
        with pytest.raises(ValueError):
            normalize_column_width(bad, "w")


def test_literal_patterns_and_rounding():
    import datetime
    from decimal import Decimal

    from isis_report_lib import FormattingError
    from isis_report_lib.formatting import format_value

    assert format_value(1234.5, "#,##0.00") == "1.234,50"
    assert format_value(Decimal("3.14159"), "0.000") == "3,142"
    assert format_value(datetime.date(2026, 12, 17), "MM/yy") == "12/26"
    assert format_value("text", "MM/yy") == "text"
    assert format_value(2.665, "float", field={"rounding": "half_up"}) == "2,67"
    assert format_value(2.665, "float") == "2,66"
    assert format_value(2.665, "#,##0.00", field={"rounding": "half_up"}) == "2,67"
    with pytest.raises(FormattingError, match="rounding"):
        format_value(1, "float", field={"rounding": "nearest"})


def test_bool_mask_is_localized():
    from isis_report_lib.formatting import format_value

    assert format_value(True, "bool", locale="pt-BR") == "Sim"
    assert format_value(False, "bool", locale="pt-BR") == "Não"
    assert format_value(True, "bool", locale="en-US") == "Yes"
    assert format_value("ja", "bool", locale="de-DE") == "Ja"
    assert format_value(True, "bool", locale="ja-JP") == "はい"
    assert format_value(False, "bool", locale="ja-JP") == "いいえ"
    assert format_value(0, "bool") == "Não"  # default locale pt-BR


def test_localized_label_fallbacks():
    from isis_report_lib.formatting import localized_label

    assert localized_label("xx-YY", "yes") == "Yes"  # unknown language
    assert localized_label(None, "value") == "Value"
    assert localized_label("pt-BR", "unknown-key") == "unknown-key"  # unknown key


@pytest.mark.parametrize(
    ("locale", "expected"),
    [
        ("pt-BR", ("Sim", "Não", "Resumo", "Item", "Valor", "Tabela", "Ref.", "Nota", "Meta")),
        ("en-US", ("Yes", "No", "Summary", "Item", "Value", "Table", "Ref", "Note", "Target")),
        ("en-IN", ("Yes", "No", "Summary", "Item", "Value", "Table", "Ref", "Note", "Target")),
        ("de-DE", ("Ja", "Nein", "Zusammenfassung", "Eintrag", "Wert", "Tabelle", "Ref.", "Hinweis", "Ziel")),
        ("fr-FR", ("Oui", "Non", "Résumé", "Élément", "Valeur", "Tableau", "Réf.", "Note", "Cible")),
        ("ja-JP", ("はい", "いいえ", "概要", "項目", "値", "表", "参照", "注記", "目標")),
        ("ar-SA", ("نعم", "لا", "ملخص", "عنصر", "قيمة", "جدول", "مرجع", "ملاحظة", "هدف")),
        ("it-IT", ("Sì", "No", "Riepilogo", "Voce", "Valore", "Tabella", "Rif.", "Nota", "Obiettivo")),
        ("nl-NL", ("Ja", "Nee", "Samenvatting", "Item", "Waarde", "Tabel", "Ref.", "Opmerking", "Doel")),
        ("pl-PL", ("Tak", "Nie", "Podsumowanie", "Pozycja", "Wartość", "Tabela", "Odn.", "Uwaga", "Cel")),
        ("tr-TR", ("Evet", "Hayır", "Özet", "Öğe", "Değer", "Tablo", "Ref.", "Not", "Hedef")),
        ("ko-KR", ("예", "아니요", "요약", "항목", "값", "표", "참조", "참고", "목표")),
        ("zh-TW", ("是", "否", "摘要", "項目", "數值", "表格", "參照", "備註", "目標")),
        ("fr-CA", ("Oui", "Non", "Résumé", "Élément", "Valeur", "Tableau", "Réf.", "Note", "Cible")),
        ("es-MX", ("Sí", "No", "Resumen", "Elemento", "Valor", "Tabla", "Ref.", "Nota", "Meta")),
        ("de-AT", ("Ja", "Nein", "Zusammenfassung", "Eintrag", "Wert", "Tabelle", "Ref.", "Hinweis", "Ziel")),
        ("sv-SE", ("Ja", "Nej", "Sammanfattning", "Post", "Värde", "Tabell", "Ref.", "Notering", "Mål")),
        ("uk-UA", ("Так", "Ні", "Підсумок", "Елемент", "Значення", "Таблиця", "Прим.", "Примітка", "Ціль")),
        ("th-TH", ("ใช่", "ไม่ใช่", "สรุป", "รายการ", "ค่า", "ตาราง", "อ้างอิง", "หมายเหตุ", "เป้าหมาย")),
        ("fa-IR", ("بله", "خیر", "خلاصه", "مورد", "مقدار", "جدول", "مرجع", "یادداشت", "هدف")),
    ],
)
def test_localized_labels_cover_the_20_locale_matrix(locale, expected):
    from isis_report_lib.formatting import localized_label

    keys = ("yes", "no", "summary", "item", "value", "table", "ref", "note", "target")
    assert tuple(localized_label(locale, key) for key in keys) == expected


def test_custom_mask_registration(monkeypatch):
    import isis_report_lib.formatting as formatting

    monkeypatch.setattr(formatting, "_plugins_loaded", True)
    calls = []

    def stars(value, field):
        calls.append(field)
        return "*" * int(value)

    monkeypatch.setitem(formatting._CUSTOM_MASKS, "stars", stars)
    assert format_value(3, "stars") == "***"
    assert format_value(2, "stars", field={"label": "S"}) == "**"
    assert calls[-1] == {"label": "S"}
    assert "stars" in formatting.available_masks()


def test_register_mask_validation(monkeypatch):
    import isis_report_lib.formatting as formatting

    monkeypatch.setattr(formatting, "_plugins_loaded", True)
    with pytest.raises(ValueError, match="non-empty string"):
        formatting.register_mask("", print)
    with pytest.raises(ValueError, match="built-in mask"):
        formatting.register_mask("int", print)
    with pytest.raises(ValueError, match="callable"):
        formatting.register_mask("custom", "nope")


def test_mask_entry_points_are_loaded(monkeypatch):
    import importlib.metadata

    import isis_report_lib.formatting as formatting

    class Entry:
        name = "shout"

        def load(self):
            return lambda value, field: str(value).upper()

    class Broken:
        name = "broken"

        def load(self):
            raise ImportError("missing")

    class Clashing:
        name = "int"

        def load(self):
            return lambda value, field: "clash"

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda group: [Entry(), Broken(), Clashing()])
    monkeypatch.setattr(formatting, "_plugins_loaded", False)
    monkeypatch.setattr(formatting, "_CUSTOM_MASKS", {})
    assert format_value("hi", "shout") == "HI"
    masks = formatting.available_masks()
    assert "shout" in masks and "broken" not in masks and "int" not in masks
