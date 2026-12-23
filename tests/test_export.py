"""XLSX/CSV export tests (no browser needed)."""

import io

import pytest

from isis_report_lib import (
    ExportError,
    agenerate_csv,
    agenerate_docx,
    agenerate_docx_from_toon,
    agenerate_xlsx,
    collect_tables,
    generate_csv,
    generate_csv_from_toon,
    generate_docx,
    generate_docx_from_toon,
    generate_xlsx,
    generate_xlsx_from_toon,
)
from isis_report_lib.service import prepare_report

PAYLOAD = {
    "meta": {"title": "Order", "mode": "exact"},
    "layout": {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
            "items": {
                "qty": {"label": "Qty", "format_mask": "int", "alignment": "right", "aggregate": "sum"},
                "unit_price": {"label": "Unit", "format_mask": "float", "alignment": "right"},
            },
        },
    },
    "data": [
        {
            "company": "ACME",
            "orders": [
                {"order": 1, "total": 4000, "items": [{"qty": 1, "unit_price": 1500}, {"qty": 2, "unit_price": 1250}]},
                {"order": 2, "total": 2000, "items": [{"qty": 4, "unit_price": 500}]},
            ],
        }
    ],
}


def _prepared():
    dataset, layout, meta = prepare_report(PAYLOAD)
    return collect_tables(dataset, layout)


def test_collect_tables_structure():
    tables, summaries = _prepared()
    assert [t.key for t in tables] == ["items"]
    items = tables[0]
    assert [c.label for c in items.columns] == ["Company", "Code", "Total", "Qty", "Unit"]
    assert len(items.rows) == 5  # 3 + 1 footer + 1 + 1 footer
    assert items.rows[0]["company"] == "ACME"
    assert items.rows[0]["order"] == 1
    assert items.rows[0]["qty"] == 1
    assert items.total_rows == {2, 4}
    assert items.rows[2] == {"qty": 3}
    assert items.rows[4] == {"qty": 4}
    labels = [label for label, _value, _mask in summaries]
    assert "ACME / Total" in labels
    assert "Total" in labels


def test_collect_tables_empty_dataset():
    tables, summaries = collect_tables({"groups": [], "summary": None}, {"groups": {"header": []}})
    assert tables == []
    assert summaries == []


def test_export_missing_text_and_substitutions():
    payload = {
        "meta": {"title": "T"},
        "layout": {
            "status": {
                "label": "Status",
                "format_mask": "str",
                "alignment": "left",
                "missing_text": "unknown",
                "substitutions": {"A": "Active"},
            },
        },
        "data": [{"status": None}, {"status": "A"}, {"status": "B"}],
    }
    csv_text = generate_csv(payload)
    assert "unknown" in csv_text
    assert "Active" in csv_text

    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(generate_xlsx(payload)))
    ws = wb["data"]
    values = [ws.cell(row=r, column=1).value for r in range(3, 6)]
    assert values == ["unknown", "Active", "B"]


def test_export_empty_table_note():
    payload = {
        "meta": {"title": "T"},
        "layout": {
            "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
            "orders": {
                "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
                "empty_text": "No orders in the period",
            },
        },
        "data": [{"company": "ACME", "orders": []}],
    }
    csv_text = generate_csv(payload)
    assert "# table: orders" in csv_text
    assert "# No orders in the period" in csv_text

    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(generate_xlsx(payload)))
    ws = wb["orders"]
    assert ws["A1"].value == "T"
    assert ws["A2"].value == "Company"
    assert ws["A3"].value == "No orders in the period"
    assert ws["A3"].font.italic is True


def test_generate_xlsx_bytes_and_sheets():
    from openpyxl import load_workbook

    blob = generate_xlsx(PAYLOAD)
    assert blob[:4] == b"PK\x03\x04"  # zip container
    wb = load_workbook(io.BytesIO(blob))
    assert set(wb.sheetnames) == {"items", "Summary"}
    ws = wb["items"]
    assert ws["A1"].value == "Order"
    assert ws["A2"].value == "Company"
    assert ws["A3"].value == "ACME"
    assert ws["B3"].value == 1
    assert ws["D3"].value == 1
    assert ws["D3"].number_format == "#,##0"
    assert ws["E3"].number_format == "#,##0.00"
    for row in ws.iter_rows():
        for cell in row:
            assert cell.value != "None"
    # per-order footer rows are bold with a top border (row 5: qty 3, row 7: qty 4)
    assert ws.cell(row=5, column=4).value == 3
    assert ws.cell(row=5, column=4).font.bold is True
    assert ws.cell(row=7, column=4).value == 4
    assert ws.cell(row=7, column=4).font.bold is True
    summary = wb["Summary"]
    assert summary["A1"].value == "Order"
    values = {summary.cell(row=r, column=1).value: summary.cell(row=r, column=2).value for r in range(2, summary.max_row + 1)}
    assert values["ACME / Total"] == 6000
    assert values["Total"] == 6000


def test_generate_xlsx_title_and_subtitle_rows():
    from openpyxl import load_workbook

    payload = {**PAYLOAD, "meta": {"title": "T", "sub_title": "S", "mode": "exact"}}
    wb = load_workbook(io.BytesIO(generate_xlsx(payload)))
    assert wb["items"]["A1"].value == "T"
    assert wb["items"]["A2"].value == "S"


def test_generate_xlsx_applies_cell_rules():
    from openpyxl import load_workbook

    payload = {
        "meta": {"title": "T", "mode": "exact"},
        "layout": {
            "total": {
                "label": "Total",
                "format_mask": "float",
                "alignment": "right",
                "cell_rules": [{"lt": 0, "color": "C00000", "bold": True, "background": "FFFF00"}],
            },
        },
        "data": [{"total": -5}, {"total": 10}],
    }
    wb = load_workbook(io.BytesIO(generate_xlsx(payload)))
    ws = wb["data"]
    assert ws["A2"].value == "Total"
    assert ws["A3"].font.color.rgb.endswith("C00000")
    assert ws["A3"].font.bold is True
    assert ws["A3"].fill.fgColor.rgb.endswith("FFFF00")
    assert ws["A4"].font.bold is not True


def test_generate_xlsx_print_setup():
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(generate_xlsx(PAYLOAD)))
    ws = wb["items"]
    assert ws.print_title_rows == "$2:$2"  # header row repeats on printed pages (openpyxl absolutizes)
    assert ws.freeze_panes == "A3"
    assert ws.auto_filter.ref is not None


def test_generate_xlsx_many_rows_keeps_columns_bounded():
    from openpyxl import load_workbook

    payload = {
        "meta": {"title": "Many"},
        "layout": {"n": {"label": "N", "format_mask": "int"}},
        "data": [{"n": i} for i in range(16500)],
    }
    wb = load_workbook(io.BytesIO(generate_xlsx(payload)))
    assert wb.active.max_row >= 16500


async def test_agenerate_xlsx_and_csv():
    assert (await agenerate_xlsx(PAYLOAD))[:4] == b"PK\x03\x04"
    assert "ACME" in await agenerate_csv(PAYLOAD)


def test_generate_xlsx_from_toon():
    assert generate_xlsx_from_toon("meta:\n  title: T\n  mode: exact\ndata[1]:\n  - a: 1")[:4] == b"PK\x03\x04"


def test_generate_csv_content_and_delimiter():
    text = generate_csv(PAYLOAD)
    lines = text.splitlines()
    assert lines[0] == "# Order"
    assert lines[1] == "# table: items"
    assert lines[2] == "Company,Code,Total,Qty,Unit"
    assert 'ACME,1,"4.000,00",1,"1.500,00"' in lines
    assert "# summary" in lines
    semi = generate_csv(PAYLOAD, delimiter=";")
    assert "Company;Code;Total;Qty;Unit" in semi.splitlines()


def test_generate_csv_from_toon():
    assert "Pen" in generate_csv_from_toon("meta:\n  title: T\n  mode: exact\ndata[1]:\n  - product: Pen")


def test_generate_csv_with_bom():
    from isis_report_lib import generate_csv

    assert generate_csv(PAYLOAD, bom=True).startswith("\ufeff# Order")
    assert not generate_csv(PAYLOAD).startswith("\ufeff")


def test_generate_csv_locale():
    payload = {"meta": {"title": "T", "locale": "en-US"}, "layout": PAYLOAD["layout"], "data": PAYLOAD["data"]}
    assert "4,000.00" in generate_csv(payload)


def test_missing_openpyxl_raises_helpful_error(monkeypatch):
    import sys

    from isis_report_lib import export

    monkeypatch.setitem(sys.modules, "openpyxl", None)
    monkeypatch.setitem(sys.modules, "openpyxl.styles", None)
    monkeypatch.setitem(sys.modules, "openpyxl.workbook", None)
    with pytest.raises(ImportError, match="pip install isis-report-lib\\[xlsx\\]"):
        export.build_workbook([], [], {})


def test_sheet_name_sanitized_and_deduped():
    from isis_report_lib.exporting.xlsx import _sheet_name

    used: set[str] = set()
    assert _sheet_name("a/b:c*d?e[f]g", used) == "a-b-c-d-e-f-g"
    assert _sheet_name("x" * 40, used) != ""
    assert len(_sheet_name("x" * 40, used)) <= 31
    assert _sheet_name("items", used) != _sheet_name("items", used)


def test_native_value_conversions():
    import datetime

    from isis_report_lib.exporting.values import _native_value, _number_format

    assert _native_value(None, "int") is None
    assert _native_value("abc", "int") == "abc"
    assert _native_value("abc", "float") == "abc"
    assert _native_value(True, "bool") == "Yes"
    assert _native_value(0, "bool") == "No"
    assert _native_value("no", "bool") == "No"
    assert _native_value(datetime.date(2024, 1, 1), "date") == datetime.date(2024, 1, 1)
    assert _native_value("hello", "str") == "hello"
    assert _number_format("percent") == "0.00%"
    assert _number_format("currency") == '"$"#,##0.00'
    assert _number_format("currency", "R$") == '"R$"#,##0.00'
    assert _number_format("date") == "yyyy-mm-dd"
    assert _number_format("str") is None
    assert _number_format("unknown") is None


def test_collect_tables_skips_non_dict_items():
    tables, _summaries = collect_tables(
        {"groups": ["nope", {"fields": {"a": 1}}], "summary": None},
        {"groups": {"header": [{"name": "a", "label": "A", "format_mask": "str", "alignment": "left"}]}},
    )
    assert len(tables) == 1
    assert tables[0].key == "data"


def test_collect_tables_skips_table_missing_from_data():
    """A layout table with no matching data rows is skipped (empty-table guard)."""
    tables, summaries = collect_tables(
        {
            "groups": [{"fields": {"company": "ACME"}, "groups": [{"fields": {"order": 1}}]}],
            "summary": None,
        },
        {
            "groups": {
                "header": [{"name": "company", "label": "Company", "format_mask": "str", "alignment": "left"}],
                "groups": {
                    "header": [{"name": "order", "label": "Code", "format_mask": "int", "alignment": "right"}],
                    "details": {"items": [{"name": "qty", "label": "Qty", "format_mask": "int", "alignment": "right"}]},
                },
            }
        },
    )
    # The missing "items" table is skipped; flat top-level fields fall back to a "data" sheet.
    assert [t.key for t in tables] == ["data"]
    assert summaries == []


def test_collect_tables_keeps_footer_only_table():
    tables, _summaries = collect_tables(
        {
            "groups": [
                {
                    "fields": {"company": "ACME"},
                    "groups": [{"fields": {"order": 1}, "details": {"items": {"rows": [], "footer": {"qty": 3}}}}],
                }
            ],
            "summary": None,
        },
        {
            "groups": {
                "header": [{"name": "company", "label": "Company", "format_mask": "str", "alignment": "left"}],
                "groups": {
                    "header": [{"name": "order", "label": "Code", "format_mask": "int", "alignment": "right"}],
                    "details": {"items": [{"name": "qty", "label": "Qty", "format_mask": "int", "alignment": "right"}]},
                },
            }
        },
    )
    assert [t.key for t in tables] == ["items"]
    assert tables[0].rows == [{"qty": 3}]


def test_merge_columns_dedupes():
    from isis_report_lib.exporting.tables import _merge_columns
    from isis_report_lib.models import Column

    cols = _merge_columns(
        [Column(key="a", label="A"), Column(key="b", label="B")],
        [{"name": "b", "label": "B2", "format_mask": "str"}, {"name": "c", "label": "C", "format_mask": "str"}],
    )
    assert [c.key for c in cols] == ["a", "b", "c"]
    assert cols[1].label == "B"


def test_build_workbook_empty():
    from openpyxl import load_workbook

    from isis_report_lib.export import build_workbook

    wb = load_workbook(io.BytesIO(build_workbook([], [], {"title": "T"})))
    assert wb.active["A1"].value == "T"
    wb = load_workbook(io.BytesIO(build_workbook([], [], {})))
    assert wb.active["A1"].value == "Report"


def test_currency_symbol_fallbacks():
    from isis_report_lib.exporting.values import _currency_symbol

    assert _currency_symbol({"locale": "xx-YY"}) == "$"
    assert _currency_symbol({"locale": "pt-BR"}) == "R$"
    # Unknown codes pass through as-is (visible user error, not silent).
    assert _currency_symbol({"locale": "pt-BR", "currency": "NOPE"}) == "NOPE"


def test_currency_symbol_lookup_failure_falls_back(monkeypatch):
    import babel.numbers

    from isis_report_lib.exporting.values import _currency_symbol

    def boom(*args, **kwargs):
        raise ValueError("lookup failed")

    monkeypatch.setattr(babel.numbers, "get_currency_symbol", boom)
    assert _currency_symbol({"locale": "en-US", "currency": "USD"}) == "$"


SECTIONS_EXPORT_PAYLOAD = {
    "meta": {"title": "Board Pack", "mode": "exact"},
    "sections": [
        {"type": "text", "title": "Intro", "paragraphs": ["Hello."]},
        {
            "type": "table",
            "title": "Sales",
            "layout": {"product": {"label": "Product", "format_mask": "str", "alignment": "left"}},
            "data": [{"product": "Pen"}],
        },
        {"type": "kpi", "title": "Totals", "items": [{"label": "Orders", "value": 42}]},
        {"type": "chart", "title": "Trend", "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [10, 20]}},
    ],
}


def test_collect_tables_with_sections():
    from isis_report_lib.service import prepare_report

    dataset, layout, _meta = prepare_report(SECTIONS_EXPORT_PAYLOAD)
    tables, summaries = collect_tables(dataset, layout)
    by_key = {t.key: t for t in tables}
    assert set(by_key) == {"Sales", "Intro", "Totals", "Trend"}
    assert by_key["Sales"].rows == [{"product": "Pen"}]
    assert by_key["Intro"].rows == [{"text": "Hello."}]
    assert by_key["Totals"].rows == [{"label": "Orders", "value": 42}]
    assert by_key["Trend"].chart == {
        "kind": "bar",
        "title": "Trend",
        "color": None,
        "orientation": None,
        "x_title": None,
        "y_title": None,
        "width": None,
        "height": None,
        "style": None,
        "legend": None,
    }


def test_collect_tables_chart_native_options():
    from isis_report_lib.service import prepare_report

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "chart",
                "title": "Trend",
                "chart": {
                    "kind": "bar",
                    "labels": ["Jan"],
                    "values": [1],
                    "color": "#1B7A3D",
                    "x_title": "Month",
                    "y_title": "Sales",
                    "width": 800,
                    "height": 400,
                    "style": 42,
                    "legend": False,
                },
            }
        ],
    }
    dataset, layout, meta = prepare_report(payload)
    tables, _summaries = collect_tables(dataset, layout, meta)
    assert tables[0].chart == {
        "kind": "bar",
        "title": "Trend",
        "color": "#1B7A3D",
        "orientation": None,
        "x_title": "Month",
        "y_title": "Sales",
        "width": 800,
        "height": 400,
        "style": 42,
        "legend": False,
    }


def test_generate_xlsx_from_sections():
    import io
    import zipfile

    from openpyxl import load_workbook

    from isis_report_lib import generate_xlsx

    raw = generate_xlsx(SECTIONS_EXPORT_PAYLOAD)
    wb = load_workbook(io.BytesIO(raw))
    assert wb.sheetnames == ["Intro", "Sales", "Totals", "Trend"]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert any(name.startswith("xl/charts/chart") for name in archive.namelist())


@pytest.mark.parametrize(
    ("kind", "chart_class"),
    [
        ("bar", "BarChart"),
        ("line", "LineChart"),
        ("area", "AreaChart"),
        ("stacked", "BarChart"),
        ("radar", "RadarChart"),
        ("pie", "PieChart"),
        ("donut", "DoughnutChart"),
    ],
)
def test_add_native_chart_matches_kind(kind: str, chart_class: str) -> None:
    import openpyxl.chart as charts
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    ws.append(["Feb", 20])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}, {"label": "Feb", "value": 20}],
        chart={"kind": kind, "title": "Trend"},
    )
    _add_native_chart(ws, 1, table)
    assert len(ws._charts) == 1
    assert isinstance(ws._charts[0], getattr(charts, chart_class))
    assert ws._charts[0].width == pytest.approx(600 * 2.54 / 96)
    assert ws._charts[0].height == pytest.approx(300 * 2.54 / 96)
    assert ws._charts[0].style == 10
    assert ws._charts[0].legend is not None


def test_add_native_chart_horizontal_bar() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}],
        chart={"kind": "bar", "orientation": "horizontal"},
    )
    _add_native_chart(ws, 1, table)
    assert ws._charts[0].type == "bar"


def test_add_native_chart_applies_series_color() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}],
        chart={"kind": "bar", "color": "#1B7A3D"},
    )
    _add_native_chart(ws, 1, table)
    assert ws._charts[0].series[0].graphicalProperties.solidFill.srgbClr == "FF1B7A3D"


def test_add_native_chart_applies_line_color() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}],
        chart={"kind": "line", "color": "#1B7A3D"},
    )
    _add_native_chart(ws, 1, table)
    assert ws._charts[0].series[0].graphicalProperties.line.solidFill.srgbClr == "FF1B7A3D"


@pytest.mark.parametrize("kind", ["bar", "line", "area", "radar", "stacked", "scatter"])
def test_add_native_chart_applies_axis_titles(kind: str) -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    if kind == "scatter":
        ws.append(["X", "Value"])
        ws.append([1, 10])
        rows = [{"x": 1, "value": 10}]
        columns = [Column("x", "X"), Column("value", "Value")]
        chart_spec = {"kind": kind, "numeric_x": True, "title": "Trend", "x_title": "Risk", "y_title": "Return"}
    else:
        ws.append(["Label", "Value"])
        ws.append(["Jan", 10])
        rows = [{"label": "Jan", "value": 10}]
        columns = [Column("label", "Label"), Column("value", "Value")]
        chart_spec = {"kind": kind, "title": "Trend", "x_title": "Month", "y_title": "Sales"}
    table = Table(key="Trend", columns=columns, rows=rows, chart=chart_spec)
    _add_native_chart(ws, 1, table)
    chart = ws._charts[0]
    assert chart.x_axis.title.tx.rich.p[0].r[0].t == chart_spec["x_title"]
    assert chart.y_axis.title.tx.rich.p[0].r[0].t == chart_spec["y_title"]


def test_add_native_chart_omits_empty_axis_titles() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}],
        chart={"kind": "bar", "title": "Trend", "x_title": "", "y_title": None},
    )
    _add_native_chart(ws, 1, table)
    assert ws._charts[0].x_axis.title is None
    assert ws._charts[0].y_axis.title is None


@pytest.mark.parametrize("kind", ["bar", "line", "area", "stacked", "radar", "pie", "donut", "scatter"])
def test_add_native_chart_applies_size_style_and_hides_legend(kind: str) -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    if kind == "scatter":
        ws.append(["X", "Value"])
        ws.append([1, 10])
        rows = [{"x": 1, "value": 10}]
        columns = [Column("x", "X"), Column("value", "Value")]
        chart_spec = {"kind": kind, "numeric_x": True, "title": "Trend"}
    else:
        ws.append(["Label", "Value"])
        ws.append(["Jan", 10])
        rows = [{"label": "Jan", "value": 10}]
        columns = [Column("label", "Label"), Column("value", "Value")]
        chart_spec = {"kind": kind, "title": "Trend"}
    chart_spec |= {"width": 800, "height": 400, "style": 42, "legend": False}
    table = Table(key="Trend", columns=columns, rows=rows, chart=chart_spec)
    _add_native_chart(ws, 1, table)
    chart = ws._charts[0]
    assert chart.width == pytest.approx(800 * 2.54 / 96)
    assert chart.height == pytest.approx(400 * 2.54 / 96)
    assert chart.style == 42
    assert chart.legend is None


@pytest.mark.parametrize("kind", ["bar", "area", "stacked"])
def test_add_native_chart_applies_fill_color(kind: str) -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}],
        chart={"kind": kind, "title": "Trend", "color": "#1B7A3D"},
    )
    _add_native_chart(ws, 1, table)
    assert ws._charts[0].series[0].graphicalProperties.solidFill.srgbClr == "FF1B7A3D"


@pytest.mark.parametrize("kind", ["line", "radar"])
def test_add_native_chart_applies_stroke_color(kind: str) -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["Jan", 10])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "Jan", "value": 10}],
        chart={"kind": kind, "title": "Trend", "color": "#1B7A3D"},
    )
    _add_native_chart(ws, 1, table)
    line = ws._charts[0].series[0].graphicalProperties.line
    assert line.solidFill.srgbClr == "FF1B7A3D"
    assert line.width == 22000


def test_add_native_chart_is_a_noop_without_data_or_chart_spec() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    columns = [Column("label", "Label"), Column("value", "Value")]
    _add_native_chart(ws, 1, Table(key="A", columns=columns, rows=[]))
    _add_native_chart(ws, 1, Table(key="B", columns=columns, rows=[{"label": "x", "value": 1}]))
    assert ws._charts == []


def test_collect_tables_with_toc_and_image_sections() -> None:
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    payload = {
        "meta": {"title": "T"},
        "sections": [
            {"type": "toc", "title": "Contents"},
            {"type": "text", "title": "Intro", "paragraphs": ["Hi"]},
            {"type": "image", "title": "Logo", "src": png, "alt": "ACME logo"},
        ],
    }
    dataset, layout, _meta = prepare_report(payload)
    tables, _summaries = collect_tables(dataset, layout)
    by_key = {table.key: table for table in tables}
    assert by_key["Contents"].rows == [{"section": "Intro"}, {"section": "Logo"}]
    assert by_key["Logo"].rows == [{"image": "ACME logo"}]
    text = generate_csv(payload)
    assert "# table: Contents" in text and "Intro" in text
    assert "# table: Logo" in text and "ACME logo" in text


def test_collect_tables_dedupes_toc_and_image_titles() -> None:
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    payload = {
        "meta": {"title": "T"},
        "sections": [
            {"type": "toc", "title": "Contents"},
            {"type": "text", "title": "Intro", "paragraphs": ["Hi"]},
            {"type": "image", "title": "Logo", "src": png, "alt": "one"},
            {"type": "image", "title": "Logo", "src": png, "alt": "two"},
            {"type": "toc", "title": "Contents"},
        ],
    }
    dataset, layout, _meta = prepare_report(payload)
    tables, _summaries = collect_tables(dataset, layout)
    keys = {table.key for table in tables}
    assert {"Contents", "Contents_2", "Logo", "Logo_2"} <= keys


def test_generate_csv_from_sections():
    from isis_report_lib import generate_csv

    text = generate_csv(SECTIONS_EXPORT_PAYLOAD)
    assert "# table: Sales" in text
    assert "Pen" in text
    assert "# table: Intro" in text


def test_collect_tables_skips_non_dict_sections():
    tables, summaries = collect_tables({"groups": [], "summary": None, "sections": ["nope", 42]}, {"groups": {"header": []}})
    assert tables == []
    assert summaries == []


def test_collect_tables_dedupes_section_table_names():
    from isis_report_lib.service import prepare_report

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {"type": "table", "layout": {"a": {"label": "A"}}, "data": [{"a": 1}]},
            {"type": "table", "layout": {"a": {"label": "A"}}, "data": [{"a": 2}]},
        ],
    }
    dataset, layout, _meta = prepare_report(payload)
    tables, _summaries = collect_tables(dataset, layout)
    assert sorted(t.key for t in tables) == ["table", "table_2"]
    assert tables[1].rows == [{"a": 2}]


def test_collect_tables_section_with_summary():
    from isis_report_lib.service import prepare_report

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "table",
                "title": "S",
                "layout": {"v": {"label": "V", "format_mask": "int", "alignment": "right", "aggregate": "sum"}},
                "data": [{"v": 1}, {"v": 2}],
            }
        ],
    }
    dataset, layout, _meta = prepare_report(payload)
    tables, summaries = collect_tables(dataset, layout)
    assert [t.key for t in tables] == ["S"]
    assert ("S / V", 3, "int") in summaries


def test_chart_section_with_non_dict_spec_raises():
    from isis_report_lib import render_html

    with pytest.raises(ValueError, match="non-empty"):
        render_html({"meta": {"title": "T"}, "sections": [{"type": "chart", "chart": "nope"}]})


def _workbook_cells(pdf_bytes: bytes) -> dict:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(pdf_bytes))
    return {sheet.title: [[(cell.value, cell.number_format) for cell in row] for row in sheet.iter_rows()] for sheet in workbook.worksheets}


def test_native_xlsx_matches_openpyxl(monkeypatch):
    import isis_report_lib.exporting.xlsx as export

    if export._native_xlsx() is None:
        pytest.skip("native XLSX core is not built")
    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout)
    native = _workbook_cells(export.build_workbook(tables, summaries, meta))
    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    reference = _workbook_cells(export.build_workbook(tables, summaries, meta))
    assert native.keys() == reference.keys()
    for name in reference:
        assert len(native[name]) == len(reference[name]), name
        for row, (left, right) in enumerate(zip(native[name], reference[name], strict=False)):
            assert left == right, (name, row + 1)


class _NativeStub:
    supports_workbook_properties = True

    def __init__(self):
        self.calls = []
        self.property_calls = []

    def write_workbook(self, sheets, properties=None):
        self.calls.append(sheets)
        self.property_calls.append(properties)
        return b"native"


def test_native_xlsx_used_for_simple_tables():
    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    stub = _NativeStub()
    table = Table(key="t", columns=[Column(key="v", label="Value", mask="int")], rows=[{"v": 1}, {"v": 2}])
    assert export._native_workbook(stub, [table], [("Total", 3, "int")], {"title": "T", "company": "ACME"}) == b"native"
    assert stub.property_calls == [{"title": "T", "author": "ACME"}]
    assert len(stub.calls) == 1
    sheets = stub.calls[0]
    assert [sheet["name"] for sheet in sheets] == ["t", "Summary"]
    assert sheets[0]["rows"] == [[1], [2]]
    assert sheets[1]["cell_formats"] == [[0, 1, "#,##0"]]


def test_native_xlsx_falls_back_for_legacy_core_with_document_properties():
    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    class Legacy:
        def write_workbook(self, sheets):
            return b"legacy"

    table = Table(key="t", columns=[Column(key="v", label="V")], rows=[{"v": 1}])
    assert export._native_workbook(Legacy(), [table], [], {"title": "T"}) is None
    assert export._native_workbook(Legacy(), [table], [], {}) == b"legacy"


def test_native_xlsx_footer_needs_the_capability():
    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    table = Table(key="t", columns=[Column(key="v", label="V")], rows=[{"v": 1}])
    meta = {"footer": {"lines": ["Page 1"]}}
    assert export._native_workbook(_NativeStub(), [table], [], meta) is None

    class WithFooter(_NativeStub):
        supports_print_footer = True

    stub = WithFooter()
    assert export._native_workbook(stub, [table], [], meta) == b"native"
    assert [sheet["footer"] for sheet in stub.calls[0]] == ["Page 1"]


def test_native_xlsx_writes_the_print_footer():
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    if export._native_xlsx() is None:
        pytest.skip("native XLSX core is not built")

    table = Table(key="t", columns=[Column(key="v", label="V")], rows=[{"v": 1}])
    data = export.build_workbook([table], [], {"footer": {"lines": ["Page 1", "Confidential"]}})
    sheet = load_workbook(io.BytesIO(data)).worksheets[0]
    assert sheet.oddFooter.center.text == "Page 1 | Confidential"


def test_native_xlsx_falls_back_for_unsupported_features():
    import datetime

    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    stub = _NativeStub()
    plain = Column(key="v", label="Value", mask="int")
    assert export._native_workbook(stub, [Table(key="t", columns=[plain], rows=[{"v": 1}], chart={"kind": "bar"})], [], {}) is None
    assert (
        export._native_workbook(stub, [Table(key="t", columns=[Column(key="v", label="V", rules=[{"gte": 1}])], rows=[{"v": 1}])], [], {})
        is None
    )
    assert export._native_workbook(stub, [Table(key="t", columns=[plain], rows=[{"v": datetime.date(2026, 1, 1)}])], [], {}) is None
    assert (
        export._native_workbook(
            stub, [Table(key="t", columns=[Column(key="v", label="V", field={"data_bar": True})], rows=[{"v": 1}])], [], {}
        )
        is None
    )
    assert export._native_workbook(stub, [], [], {}) is None
    assert stub.calls == []


def test_native_xlsx_absent(monkeypatch):
    import sys

    import isis_report_lib.exporting.xlsx as export

    monkeypatch.setitem(sys.modules, "isis_report_core", None)
    assert export._native_xlsx() is None


def test_native_xlsx_imports_the_extension(monkeypatch):
    import sys
    import types

    import isis_report_lib.exporting.xlsx as export

    fake = types.SimpleNamespace(write_workbook=lambda sheets: b"x")
    monkeypatch.setitem(sys.modules, "isis_report_core", fake)
    assert export._native_xlsx() is fake


def test_native_xlsx_writes_notes_sheet():
    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    stub = _NativeStub()
    table = Table(key="t", columns=[Column(key="v", label="V")], rows=[{"v": 1}], notes=[("1", "see")])
    assert export._native_workbook(stub, [table], [], {"source_note": "src"}) == b"native"
    notes = stub.calls[0][-1]
    assert notes["name"] == "Notes"
    assert notes["rows"] == [["", "source", "src"], ["t", "1", "see"]]


def test_native_xlsx_falls_back_on_writer_error():
    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    class Failing:
        def write_workbook(self, sheets):
            raise ValueError("unsupported")

    table = Table(key="t", columns=[Column(key="v", label="V", mask="int")], rows=[{"v": 1}])
    assert export._native_workbook(Failing(), [table], [], {}) is None


def test_build_workbook_returns_native_bytes(monkeypatch):
    import isis_report_lib.exporting.xlsx as export
    from isis_report_lib.models import Column, Table

    stub = _NativeStub()
    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: stub)
    table = Table(key="t", columns=[Column(key="v", label="V")], rows=[{"v": "x"}])
    assert export.build_workbook([table], [], {}) == b"native"
    assert len(stub.calls) == 1


def test_write_csv_streams_the_same_text():
    from isis_report_lib.exporting import render_csv, write_csv

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    stream = io.StringIO()
    write_csv(tables, summaries, meta, stream)
    assert stream.getvalue() == render_csv(tables, summaries, meta)


def test_write_jsonl_streams_the_same_text():
    from isis_report_lib.exporting import render_jsonl, write_jsonl

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    stream = io.StringIO()
    write_jsonl(tables, summaries, meta, stream)
    assert stream.getvalue() == render_jsonl(tables, summaries, meta)


def test_write_workbook_streams_the_same_workbook():
    from isis_report_lib.exporting import build_workbook, write_workbook

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    stream = io.BytesIO()
    write_workbook(tables, summaries, meta, stream)
    # The XLSX zip embeds timestamps, so compare the workbook content.
    assert _workbook_cells(stream.getvalue()) == _workbook_cells(build_workbook(tables, summaries, meta))


def test_api_write_helpers_match_the_generators():
    from isis_report_lib import generate_csv, generate_xlsx, write_csv, write_xlsx

    csv_stream = io.StringIO()
    write_csv(PAYLOAD, csv_stream)
    assert csv_stream.getvalue() == generate_csv(PAYLOAD)
    xlsx_stream = io.BytesIO()
    write_xlsx(PAYLOAD, xlsx_stream)
    assert _workbook_cells(xlsx_stream.getvalue()) == _workbook_cells(generate_xlsx(PAYLOAD))
    bom = io.StringIO()
    write_csv(PAYLOAD, bom, bom=True)
    assert bom.getvalue().startswith("\ufeff")


def test_write_helpers_require_a_stream():
    from isis_report_lib.exporting import write_csv, write_workbook

    with pytest.raises(ValueError, match="stream"):
        write_csv([], [], {}, None)
    with pytest.raises(ValueError, match="stream"):
        write_workbook([], [], {}, None)


def _workbook_layout(data: bytes) -> dict:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(data))
    return {
        sheet.title: {
            "widths": [sheet.column_dimensions[letter].width for letter in "ABCD"],
            "freeze": sheet.freeze_panes,
            "filter": sheet.auto_filter.ref,
            "print_titles": sheet.print_title_rows,
            "merged": sorted(str(entry) for entry in sheet.merged_cells.ranges),
            "cells": [[(cell.value, cell.number_format, cell.font.b, cell.fill.fgColor.rgb) for cell in row] for row in sheet.iter_rows()],
        }
        for sheet in workbook.worksheets
    }


def test_write_only_matches_random_access(monkeypatch):
    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    random_access = io.BytesIO()
    xlsx._write_random_access(tables, summaries, meta, random_access)
    write_only = io.BytesIO()
    xlsx._write_only(tables, summaries, meta, write_only)
    assert _workbook_layout(random_access.getvalue()) == _workbook_layout(write_only.getvalue())


def test_xlsx_options_validation():
    from isis_report_lib import ExportError
    from isis_report_lib.exporting.xlsx import _normalize_xlsx_options

    assert _normalize_xlsx_options(None) == {}
    assert _normalize_xlsx_options({"excel_table": True}) == {"excel_table": True}
    with pytest.raises(ExportError, match="Unsupported XLSX options"):
        _normalize_xlsx_options({"bad": 1})
    with pytest.raises(ExportError, match="boolean"):
        _normalize_xlsx_options({"excel_table": "yes"})
    with pytest.raises(ExportError, match="must be an object"):
        _normalize_xlsx_options("nope")


def test_xlsx_unique_headers_and_table_names():
    from isis_report_lib.exporting.xlsx import _table_name, _unique_headers

    assert _unique_headers(["A", "A", "B", ""]) == ["A", "A (2)", "B", "Column"]
    used: set[str] = set()
    assert _table_name("items", used) == "items"
    assert _table_name("items", used) == "items_2"
    assert _table_name("1 weird name", used) == "T_1_weird_name"


def test_excel_table_in_both_writers(monkeypatch):
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    for writer in (xlsx._write_only, xlsx._write_random_access):
        buffer = io.BytesIO()
        writer(tables, summaries, meta, buffer, {"excel_table": True})
        workbook = load_workbook(io.BytesIO(buffer.getvalue()))
        first = workbook.worksheets[0]
        assert first.tables, writer.__name__
        table = next(iter(first.tables.values()))
        headers = [column.name for column in table.tableColumns]
        assert [first.cell(row=2, column=index + 1).value for index in range(len(headers))] == headers
        assert first.auto_filter.ref is None


def test_xlsx_header_style_from_meta(monkeypatch):
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    data = xlsx.build_workbook(
        *collect_tables(
            *prepare_report(
                {
                    "meta": {
                        "title": "T",
                        "style": {"header": {"background": "#123456", "color": "#00ff00"}, "title": {"color": "#123456", "italic": True}},
                    },
                    "layout": {"v": {"label": "V", "format_mask": "int"}},
                    "data": [{"v": 1}],
                }
            )[:2]
        ),
        {"title": "T", "style": {"header": {"background": "#123456", "color": "#00ff00"}, "title": {"color": "#123456", "italic": True}}},
    )
    sheet = load_workbook(io.BytesIO(data)).active
    header = sheet.cell(row=2, column=1)
    assert header.value == "V"
    assert header.fill.fgColor.rgb == "FF123456"
    assert header.font.color.rgb == "FF00ff00"
    title = sheet.cell(row=1, column=1)
    assert title.value == "T"
    assert title.font.color.rgb == "FF123456"
    assert title.font.i is True


def test_xlsx_totals_formula(monkeypatch):
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    data = xlsx.build_workbook(tables, summaries, {"title": "T"}, {"totals_formula": True})
    sheet = load_workbook(io.BytesIO(data)).active
    formulas = [
        cell.value for row in sheet.iter_rows() for cell in row if isinstance(cell.value, str) and cell.value.startswith("=SUBTOTAL")
    ]
    assert formulas
    assert any("=SUBTOTAL(109," in formula for formula in formulas)


def test_xlsx_data_validation(monkeypatch):
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    payload = {
        "meta": {"title": "T"},
        "layout": {
            "status": {"label": "Status", "validation": {"type": "list", "values": ["ok", "bad"]}},
            "qty": {"label": "Qty", "format_mask": "int", "validation": {"type": "number", "min": 0, "max": 10}},
        },
        "data": [{"status": "ok", "qty": 1}, {"status": "bad", "qty": 2}],
    }
    dataset, layout, meta = prepare_report(payload)
    tables, summaries = collect_tables(dataset, layout, meta)
    data = xlsx.build_workbook(tables, summaries, meta)
    sheet = load_workbook(io.BytesIO(data)).active
    validations = {str(item.sqref): item for item in sheet.data_validations.dataValidation}
    assert validations["A3:A4"].type == "list"
    assert validations["A3:A4"].formula1 == '"ok,bad"'
    assert validations["B3:B4"].type == "decimal"
    assert validations["B3:B4"].operator == "between"


def test_native_unsupported_options():
    from isis_report_lib.exporting.xlsx import _native_unsupported
    from isis_report_lib.models import Column, Table

    plain = [Table(key="t", columns=[Column("v", "V")], rows=[{"v": 1}])]
    assert not _native_unsupported(plain, {})
    assert _native_unsupported(plain, {"excel_table": True})
    assert _native_unsupported(plain, {"totals_formula": True})
    validated = [Table(key="t", columns=[Column("v", "V", field={"validation": {"type": "list", "values": ["a"]}})])]
    assert _native_unsupported(validated, {})


@pytest.mark.parametrize(
    ("spec", "operator"),
    [({"type": "number", "min": 1}, "greaterThanOrEqual"), ({"type": "number", "max": 9}, "lessThanOrEqual")],
)
def test_xlsx_data_validation_single_sided(monkeypatch, spec, operator):
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    payload = {"meta": {"title": "T"}, "layout": {"v": {"label": "V", "validation": spec}}, "data": [{"v": 1}]}
    dataset, layout, meta = prepare_report(payload)
    tables, summaries = collect_tables(dataset, layout, meta)
    sheet = load_workbook(io.BytesIO(xlsx.build_workbook(tables, summaries, meta))).active
    assert sheet.data_validations.dataValidation[0].operator == operator


def test_subtotal_formula_edge_cases():
    from isis_report_lib.exporting.xlsx import _subtotal_formula
    from isis_report_lib.models import Column

    assert _subtotal_formula(Column("v", "V"), 0, 1, 0) is None
    assert _subtotal_formula(Column("v", "V", field={"aggregate": "median"}), 0, 1, 5) is None
    assert _subtotal_formula(Column("v", "V", field={"aggregate": "sum"}), 0, 1, 2) == "=SUBTOTAL(109,A2:A3)"


def test_xlsx_spanner_row_is_merged(monkeypatch):
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    payload = {
        "meta": {"title": "T"},
        "layout": {
            "qty": {"label": "Qty", "spanner": "Amounts"},
            "price": {"label": "Price", "spanner": "Amounts"},
        },
        "data": [{"qty": 1, "price": 2}],
    }
    dataset, layout, meta = prepare_report(payload)
    tables, summaries = collect_tables(dataset, layout, meta)
    assert xlsx._needs_random_access(tables)
    sheet = load_workbook(io.BytesIO(xlsx.build_workbook(tables, summaries, meta))).active
    assert "A2:B2" in [str(rng) for rng in sheet.merged_cells.ranges]
    assert sheet["A2"].value == "Amounts"
    assert sheet["A3"].value == "Qty"


def test_render_markdown_tables_and_summary():
    from isis_report_lib.exporting import render_markdown

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    tables[0].rows[0]["company"] = "ACME | Ltd"
    text = render_markdown(tables, summaries, {"title": "T", "sub_title": "S", "source_note": "Source"})
    assert text.startswith("# T\n")
    assert "_S_" in text
    assert "> Source" in text
    assert f"## {tables[0].key}" in text
    assert "| --- |" in text
    assert "ACME \\| Ltd" in text
    assert "## Summary" in text


def test_render_json_document():
    import json as json_module

    from isis_report_lib.exporting import render_json

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    document = json_module.loads(render_json(tables, summaries, {"title": "T", "locale": "en-US"}))
    assert document["meta"] == {"title": "T", "locale": "en-US"}
    assert document["tables"][0]["key"] == tables[0].key
    assert document["tables"][0]["columns"][0]["label"] == "Company"
    assert document["tables"][0]["rows"]
    assert document["tables"][0]["totals"] == sorted(tables[0].total_rows)
    assert document["summary"][0]["mask"]


def test_write_parquet_roundtrip():
    pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq

    from isis_report_lib.exporting import write_parquet

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, _summaries = collect_tables(dataset, layout, meta)
    stream = io.BytesIO()
    write_parquet(tables, stream, table=tables[0].key)
    arrow_table = pq.read_table(io.BytesIO(stream.getvalue()))
    assert arrow_table.num_rows == len(tables[0].rows)
    assert "qty" in arrow_table.column_names
    with pytest.raises(ValueError, match="Unknown table"):
        write_parquet(tables, io.BytesIO(), table="nope")
    with pytest.raises(ValueError, match="at least one table"):
        write_parquet([], io.BytesIO())
    with pytest.raises(ValueError, match="stream"):
        write_parquet(tables, None)


def test_xlsx_reproducible_output():
    import zipfile

    payload = {
        "meta": {"title": "T"},
        "layout": {"v": {"label": "V", "format_mask": "int"}},
        "data": [{"v": 1}, {"v": 2}],
    }
    first = generate_xlsx(
        {"meta": payload["meta"], "layout": payload["layout"], "data": payload["data"]}, xlsx_options={"reproducible": True}
    )
    second = generate_xlsx(
        {"meta": payload["meta"], "layout": payload["layout"], "data": payload["data"]}, xlsx_options={"reproducible": True}
    )
    assert first == second
    with zipfile.ZipFile(io.BytesIO(first)) as archive:
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        core = archive.read("docProps/core.xml").decode("utf-8")
        assert "1970-01-01T00:00:00Z" in core


def test_xlsx_document_properties():
    import zipfile

    from openpyxl import load_workbook

    from isis_report_lib.exporting.values import _document_properties

    payload = {
        "meta": {
            "title": "Board",
            "sub_title": "Q1",
            "company": "ACME",
            "source_note": "ERP export",
            "locale": "en-US",
        },
        "layout": {"v": {"label": "V", "format_mask": "int"}},
        "data": [{"v": 1}],
    }
    assert _document_properties({"title": "T", "sub_title": "", "company": "ACME", "source_note": "  ", "locale": None}) == {
        "title": "T",
        "author": "ACME",
    }
    from isis_report_lib.exporting.xlsx import native as native_xlsx

    native_available = native_xlsx._native_xlsx() is not None
    for options in ({}, {"merge_title": True}, {"reproducible": True}):
        data = generate_xlsx(payload, xlsx_options=options)
        properties = load_workbook(io.BytesIO(data)).properties
        assert properties.title == "Board"
        assert properties.subject == "Q1"
        assert properties.creator == "ACME"
        assert properties.description == "ERP export"
        # merge_title forces the openpyxl writer; the native core has no
        # document language slot yet, so only openpyxl writes dc:language.
        if native_available and not options.get("merge_title"):
            assert properties.language is None
        else:
            assert properties.language == "en-US"
        if options.get("reproducible"):
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
                core = archive.read("docProps/core.xml").decode("utf-8")
                assert "1970-01-01T00:00:00Z" in core
                assert ">Board</dc:title>" in core


def test_docx_core_properties():
    import zipfile

    docx = pytest.importorskip("docx")
    payload = {
        "meta": {
            "title": "Board",
            "sub_title": "Q1",
            "company": "ACME",
            "source_note": "ERP export",
            "locale": "en-US",
        },
        "layout": {"v": {"label": "V", "format_mask": "int"}},
        "data": [{"v": 1}],
    }
    data = generate_docx(payload, docx_options={"reproducible": True})
    properties = docx.Document(io.BytesIO(data)).core_properties
    assert properties.title == "Board"
    assert properties.subject == "Q1"
    assert properties.author == "ACME"
    assert properties.comments == "ERP export"
    assert properties.language == "en-US"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        core = archive.read("docProps/core.xml").decode("utf-8")
        assert "1970-01-01T00:00:00Z" in core
        assert "<dc:title>Board</dc:title>" in core


def test_xlsx_explicit_column_width():
    from openpyxl import load_workbook

    payload = {
        "meta": {"title": "T"},
        "layout": {"v": {"label": "V", "format_mask": "int", "width": "14ch"}},
        "data": [{"v": 1}],
    }
    sheet = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    # rust_xlsxwriter stores Excel's internal width encoding for 14 characters.
    assert abs(sheet.column_dimensions["A"].width - 14) < 1


def test_explicit_width_variants():
    from isis_report_lib.exporting.xlsx.styles import _explicit_width
    from isis_report_lib.models import Column

    assert _explicit_width(Column("v", "V"), 10) == 10
    assert _explicit_width(Column("v", "V", field={"width": "12ch"}), 10) == 12
    assert _explicit_width(Column("v", "V", field={"width": "50%"}), 10) == 5
    assert _explicit_width(Column("v", "V", field={"width": "12px"}), 10) == 10


def test_native_matches_openpyxl_styles(monkeypatch):
    import datetime

    import isis_report_lib.exporting.xlsx as xlsx

    if xlsx._native_xlsx() is None:
        pytest.skip("native XLSX core is not built")
    payload = {
        "meta": {"title": "Styled"},
        "layout": {
            "status": {"label": "Status", "cell_rules": [{"equals": "ok", "color": "#00AA00", "bold": True}]},
            "value": {"label": "Value", "format_mask": "float", "color_scale": {"min": "#ffffff", "max": "#ff0000"}},
            "when": {"label": "When", "format_mask": "date"},
            "stamp": {"label": "Stamp", "format_mask": "date"},
            "measure": {"label": "Measure", "format_mask": "float", "data_bar": True},
            "group_a": {"label": "A", "spanner": "Totals", "width": "14ch"},
            "group_b": {"label": "B", "spanner": "Totals"},
        },
        "data": [
            {
                "status": "ok",
                "value": 1.5,
                "when": datetime.date(2026, 12, 17),
                "stamp": datetime.datetime(2026, 12, 17, 10, 30),
                "measure": 1.0,
                "group_a": 1,
                "group_b": 2,
            },
            {
                "status": "bad",
                "value": 2.5,
                "when": datetime.date(2026, 12, 18),
                "stamp": datetime.datetime(2026, 12, 18, 11, 45),
                "measure": 4.0,
                "group_a": 3,
                "group_b": 4,
            },
        ],
    }
    dataset, layout, meta = prepare_report(payload)
    tables, summaries = collect_tables(dataset, layout, meta)
    native_bytes = xlsx.build_workbook(tables, summaries, meta)
    native = _workbook_layout(native_bytes)
    monkeypatch.setattr("isis_report_lib.exporting.xlsx.native._native_xlsx", lambda: None)
    reference_bytes = xlsx.build_workbook(tables, summaries, meta)
    reference = _workbook_layout(reference_bytes)
    # Column widths differ slightly between the writers (cosmetic); compare
    # everything else: values, number formats, font weight and fills.
    for layout in (native, reference):
        for sheet in layout.values():
            sheet.pop("widths")
    assert native == reference
    # The rule's font color is applied (A3 is the first data cell of "status").
    from openpyxl import load_workbook

    native_sheet = load_workbook(io.BytesIO(native_bytes)).active
    reference_sheet = load_workbook(io.BytesIO(reference_bytes)).active
    assert native_sheet["A3"].font.color.rgb == reference_sheet["A3"].font.color.rgb
    # The data bar conditional format covers the same range in both writers.
    native_bars = sorted(str(entry.sqref) for entry in native_sheet.conditional_formatting)
    reference_bars = sorted(str(entry.sqref) for entry in reference_sheet.conditional_formatting)
    assert native_bars
    assert native_bars == reference_bars
    # The explicit column width is applied by both writers (rust_xlsxwriter
    # stores Excel's internal width encoding, so the raw values differ slightly).
    assert abs(native_sheet.column_dimensions["F"].width - reference_sheet.column_dimensions["F"].width) < 1


def test_native_workbook_writes_cell_styles():
    from isis_report_lib.exporting.xlsx import native as native_module
    from isis_report_lib.models import Column, Table

    seen = {}

    class Stub:
        supports_cell_styles = True

        def write_workbook(self, sheets):
            seen["sheets"] = sheets
            return b"native"

    table = Table(
        key="t",
        columns=[
            Column(
                "status",
                "Status",
                rules=[{"equals": "ok", "color": "#00AA00", "bold": True}],
                field={"cell_rules": [{"equals": "ok", "color": "#00AA00", "bold": True}]},
            ),
            Column(
                "value",
                "Value",
                mask="float",
                field={"color_scale": {"min": "#ffffff", "max": "#ff0000"}, "color_domain": [1.0, 2.0]},
            ),
        ],
        rows=[{"status": "ok", "value": 1.0}, {"status": "bad", "value": 2.0}],
    )
    assert native_module._native_workbook(Stub(), [table], [], {}) == b"native"
    sheet = seen["sheets"][0]
    assert sheet["cell_styles"]
    assert sheet["style_overrides"]
    style = sheet["cell_styles"][sheet["style_overrides"][0][2]]
    assert style["bold"] is True and style["color"] == "#00AA00"

    class OldCore:
        def write_workbook(self, sheets):
            raise AssertionError("an old core must not receive style data")

    assert native_module._native_workbook(OldCore(), [table], [], {}) is None


def test_native_workbook_writes_date_cells():
    import datetime

    from isis_report_lib.exporting.xlsx import native as native_module
    from isis_report_lib.models import Column, Table

    seen = {}

    class Stub:
        supports_cell_styles = True
        supports_date_cells = True

        def write_workbook(self, sheets):
            seen["sheets"] = sheets
            return b"native"

    table = Table(
        key="t",
        columns=[Column("when", "When", mask="date"), Column("stamp", "Stamp", mask="date")],
        rows=[{"when": datetime.date(2026, 12, 17), "stamp": datetime.datetime(2026, 12, 17, 10, 30)}],
    )
    assert native_module._native_workbook(Stub(), [table], [], {}) == b"native"
    sheet = seen["sheets"][0]
    assert sheet["number_formats"] == ["yyyy-mm-dd", "yyyy-mm-dd h:mm:ss"]
    assert sheet["rows"][0][0] == datetime.date(2026, 12, 17)

    class OldCore:
        def write_workbook(self, sheets):
            raise AssertionError("an old core must not receive dates")

    assert native_module._native_workbook(OldCore(), [table], [], {}) is None


def test_native_number_format_date_fallback(monkeypatch):
    import datetime

    from isis_report_lib.exporting.xlsx import native as native_module
    from isis_report_lib.models import Column

    monkeypatch.setattr(native_module, "_number_format", lambda mask, symbol: None)
    column = Column("when", "When", mask="date")
    assert native_module._native_number_format(column, [{"when": datetime.date(2026, 1, 1)}], None) == "yyyy-mm-dd"


def test_native_workbook_writes_data_bars():
    from isis_report_lib.exporting.xlsx import native as native_module
    from isis_report_lib.models import Column, Table

    seen = {}

    class Stub:
        supports_cell_styles = True
        supports_date_cells = True
        supports_data_bars = True

        def write_workbook(self, sheets):
            seen["sheets"] = sheets
            return b"native"

    table = Table(key="t", columns=[Column("v", "V", field={"data_bar": True})], rows=[{"v": 1}, {"v": "x"}, {"v": 5}])
    assert native_module._native_workbook(Stub(), [table], [], {}) == b"native"
    assert seen["sheets"][0]["data_bars"] == [[0, 0, 2, 1.0, 5.0]]

    equal = Table(key="t", columns=[Column("v", "V", field={"data_bar": True})], rows=[{"v": 2}, {"v": 2}])
    assert native_module._native_workbook(Stub(), [equal], [], {}) == b"native"
    assert seen["sheets"][0]["data_bars"] == []

    class OldCore:
        def write_workbook(self, sheets):
            raise AssertionError("an old core must not receive data bars")

    assert native_module._native_workbook(OldCore(), [table], [], {}) is None


def test_native_workbook_writes_widths_and_spanners():
    from isis_report_lib.exporting.xlsx import native as native_module
    from isis_report_lib.models import Column, Table

    seen = {}

    class Stub:
        supports_cell_styles = True
        supports_date_cells = True
        supports_data_bars = True
        supports_width_specs = True
        supports_spanners = True

        def write_workbook(self, sheets):
            seen["sheets"] = sheets
            return b"native"

    columns = [
        Column("a", "A", field={"spanner": "Group", "spanner_span": 2, "width": "12ch"}),
        Column("b", "B", field={"spanner": "Group", "spanner_continue": True}),
    ]
    table = Table(key="t", columns=columns, rows=[{"a": 1, "b": 2}])
    assert native_module._native_workbook(Stub(), [table], [], {}) == b"native"
    sheet = seen["sheets"][0]
    assert sheet["width_specs"] == ["12ch", None]
    assert sheet["spanners"] == [[0, 2, "Group"]]

    class OldCore:
        def write_workbook(self, sheets):
            raise AssertionError("an old core must not receive the new data")

    spanner = Table(key="t", columns=[Column("a", "A", field={"spanner": "Group", "spanner_span": 2})], rows=[{"a": 1}])
    assert native_module._native_workbook(OldCore(), [spanner], [], {}) is None
    width = Table(key="t", columns=[Column("a", "A", field={"width": "12ch"})], rows=[{"a": 1}])
    assert native_module._native_workbook(OldCore(), [width], [], {}) is None


def test_render_jsonl_lines():
    import json as json_module

    from isis_report_lib.exporting import render_jsonl

    dataset, layout, meta = prepare_report(PAYLOAD)
    tables, summaries = collect_tables(dataset, layout, meta)
    lines = [json_module.loads(line) for line in render_jsonl(tables, summaries, {"title": "T"}).splitlines()]
    assert lines[0] == {"meta": {"title": "T"}}
    rows = [line for line in lines if "table" in line]
    assert len(rows) == sum(len(table.rows) for table in tables)
    assert rows[0]["table"] == tables[0].key
    summary_lines = [line for line in lines if "summary" in line]
    assert len(summary_lines) == len(summaries)
    assert render_jsonl([], [], {}) == ""


def test_xlsx_labels_follow_locale():
    from openpyxl import load_workbook

    import isis_report_lib.exporting.xlsx as xlsx

    payload = {
        "meta": {"title": "T", "locale": "en-US", "source_note": "src"},
        "layout": {"v": {"label": "V", "aggregate": "sum"}},
        "data": [{"v": 1}],
    }
    for locale, item, value, table in (
        ("en-US", "Item", "Value", "Table"),
        ("pt-BR", "Item", "Valor", "Tabela"),
        ("ja-JP", "項目", "値", "表"),
    ):
        payload["meta"]["locale"] = locale
        dataset, layout, meta = prepare_report(payload)
        tables, summaries = collect_tables(dataset, layout, meta)
        for writer in (xlsx._write_only, xlsx._write_random_access):
            buffer = io.BytesIO()
            writer(tables, summaries, meta, buffer)
            workbook = load_workbook(io.BytesIO(buffer.getvalue()))
            assert workbook["Summary"].cell(row=2, column=1).value == item, writer.__name__
            assert workbook["Summary"].cell(row=2, column=2).value == value, writer.__name__
            assert workbook["Notes"].cell(row=1, column=1).value == table, writer.__name__


def test_native_workbook_localizes_sheet_headers():
    from isis_report_lib.exporting.xlsx import native as native_module
    from isis_report_lib.models import Column, Table

    seen = {}

    class Stub:
        supports_cell_styles = True
        supports_date_cells = True
        supports_data_bars = True
        supports_width_specs = True
        supports_spanners = True
        supports_workbook_properties = True

        def write_workbook(self, sheets, properties=None):
            seen["sheets"] = sheets
            seen["properties"] = properties
            return b"native"

    table = Table(key="t", columns=[Column("v", "V")], rows=[{"v": 1}], notes=[("1", "note")])
    assert native_module._native_workbook(Stub(), [table], [("Total", 2, "int")], {"locale": "pt-BR"}) == b"native"
    assert seen["properties"] == {"language": "pt-BR"}
    sheets = {sheet["name"]: sheet for sheet in seen["sheets"]}
    assert sheets["Summary"]["header"] == ["Item", "Valor"]
    assert sheets["Notes"]["header"] == ["Tabela", "Ref.", "Nota"]


def test_xlsx_merge_title_option():
    from openpyxl import load_workbook

    payload = {
        "meta": {"title": "T", "sub_title": "S"},
        "layout": {"a": {"label": "A"}, "b": {"label": "B"}},
        "data": [{"a": 1, "b": 2}],
    }
    plain = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert not list(plain.merged_cells.ranges)
    merged = load_workbook(io.BytesIO(generate_xlsx(payload, xlsx_options={"merge_title": True}))).active
    ranges = [str(entry) for entry in merged.merged_cells.ranges]
    assert "A1:B1" in ranges
    assert "A2:B2" in ranges


def test_xlsx_native_sparklines():
    import zipfile

    from openpyxl import load_workbook

    payload = {
        "meta": {"title": "T"},
        "layout": {"v": {"label": "V"}, "trend": {"label": "Trend", "format_mask": "sparkline"}},
        "data": [{"v": 1, "trend": [1, 3, 2]}, {"v": 2, "trend": [4, 2, 5]}],
    }
    plain = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert plain.cell(row=3, column=2).value  # block-art fallback
    data = generate_xlsx(payload, xlsx_options={"native_sparklines": True})
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        sheet = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "x14:sparklineGroups" in sheet
    assert "<xm:sqref>B3</xm:sqref>" in sheet
    assert "<xm:f>data!C3:E3</xm:f>" in sheet
    workbook = load_workbook(io.BytesIO(data))
    assert workbook.active["B3"].value is None
    assert workbook.active.column_dimensions["C"].hidden is True


def test_row_rules_html_and_xlsx():
    from openpyxl import load_workbook

    from isis_report_lib import generate_xlsx, render_html

    payload = {
        "meta": {"title": "T"},
        "layout": {
            "items": {
                "$row_rules": [{"field": "status", "equals": "late", "background": "#ffeeee", "bold": True}],
                "status": {"label": "Status"},
                "qty": {"label": "Qty", "format_mask": "int"},
            }
        },
        "data": [{"items": [{"status": "ok", "qty": 1}, {"status": "late", "qty": 2}]}],
    }
    html = render_html(payload)
    assert html.count('style="background:#ffeeee;font-weight:bold"') == 1
    sheet = load_workbook(io.BytesIO(generate_xlsx(payload))).worksheets[0]
    assert sheet.cell(row=4, column=1).fill.fgColor.rgb.upper() == "FFFFEEEE"
    assert sheet.cell(row=3, column=1).fill.fgColor.rgb.upper() != "FFFFEEEE"


def test_generate_docx():
    docx = pytest.importorskip("docx")

    payload = {
        "meta": {"title": "Board", "sub_title": "Q1", "locale": "en-US"},
        "layout": {"name": {"label": "Name"}, "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"}},
        "data": [{"name": "Pen", "qty": 2}, {"name": "Book", "qty": 3}],
    }
    data = generate_docx(payload)
    assert data[:2] == b"PK"
    document = docx.Document(io.BytesIO(data))
    texts = [paragraph.text for paragraph in document.paragraphs]
    assert "Board" in texts and "Q1" in texts
    assert len(document.tables) == 2
    assert [cell.text for cell in document.tables[0].rows[0].cells] == ["Name", "Qty"]
    assert document.tables[0].rows[1].cells[0].text == "Pen"


def test_docx_styles_table_layout_and_summary():
    docx = pytest.importorskip("docx")
    from docx.oxml.ns import qn

    payload = {
        "meta": {
            "title": "Board",
            "sub_title": "Q1",
            "locale": "en-US",
            "theme": "forest",
            "style": {
                "title": {"color": "#123456", "bold": False, "italic": True, "background": "#ffeeee"},
                "subtitle": {"color": "#654321", "italic": True},
                "header": {"background": "#224466", "color": "#00ff00", "bold": False, "italic": True},
                "summary": {"background": "#f0f0f0", "color": "#112233", "bold": True, "italic": True},
            },
        },
        "layout": {
            "product": {"label": "Product", "format_mask": "str", "width": "30%"},
            "total": {"label": "Total", "format_mask": "int", "aggregate": "sum", "width": "12ch"},
            "note": {"label": "Note", "format_mask": "str"},
        },
        "data": [{"product": "Pen", "total": 2, "note": "x"}],
    }
    document = docx.Document(io.BytesIO(generate_docx(payload)))
    title_run = document.paragraphs[0].runs[0]
    assert document.paragraphs[0].text == "Board"
    assert str(title_run.font.color.rgb) == "123456"
    assert title_run.bold is False and title_run.italic is True
    title_shading = document.paragraphs[0]._p.pPr.find(qn("w:shd"))
    assert title_shading is not None and title_shading.get(qn("w:fill")) == "FFEEEE"
    subtitle_run = next(paragraph.runs[0] for paragraph in document.paragraphs if paragraph.text == "Q1")
    assert str(subtitle_run.font.color.rgb) == "654321"
    assert subtitle_run.italic is True

    data_table = document.tables[0]
    header_row = data_table.rows[0]
    assert header_row._tr.trPr.find(qn("w:tblHeader")) is not None
    header_cell = header_row.cells[0]
    assert header_cell._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")) == "224466"
    header_run = header_cell.paragraphs[0].runs[0]
    assert str(header_run.font.color.rgb) == "00FF00"
    assert header_run.bold is False and header_run.italic is True
    specs = header_row._tr.trPr
    assert specs is not None
    section = document.sections[-1]
    usable = (section.page_width - section.left_margin - section.right_margin) / 914400
    widths = [column.width.inches for column in data_table.columns]
    assert abs(widths[0] - 0.30 * usable) < 0.01
    assert abs(widths[1] - 1.2) < 0.01
    assert abs(widths[2] - (usable - widths[0] - widths[1])) < 0.01

    summary_table = document.tables[1]
    summary_header = summary_table.rows[0]
    assert summary_header._tr.trPr.find(qn("w:tblHeader")) is not None
    assert summary_header.cells[0]._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")) == "224466"
    summary_cell = summary_table.rows[1].cells[0]
    assert summary_cell._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")) == "F0F0F0"
    summary_run = summary_cell.paragraphs[0].runs[0]
    assert str(summary_run.font.color.rgb) == "112233"
    assert summary_run.bold is True and summary_run.italic is True


def test_docx_theme_brand_color_reaches_theme_headings_and_headers():
    docx = pytest.importorskip("docx")
    from docx.oxml.ns import qn

    payload = {
        "meta": {"title": "Brand", "theme": "forest", "locale": "en-US"},
        "layout": {"v": {"label": "V", "format_mask": "int"}},
        "data": [{"v": 1}],
    }
    document = docx.Document(io.BytesIO(generate_docx(payload)))
    assert str(document.paragraphs[0].runs[0].font.color.rgb) == "1B7A3D"
    section_heading = next(paragraph for paragraph in document.paragraphs if paragraph.text == "data")
    assert str(section_heading.runs[0].font.color.rgb) == "1B7A3D"
    header_cell = document.tables[0].rows[0].cells[0]
    assert header_cell._tc.tcPr.find(qn("w:shd")).get(qn("w:fill")) == "1B7A3D"
    header_run = header_cell.paragraphs[0].runs[0]
    assert str(header_run.font.color.rgb) == "FFFFFF"
    assert header_run.bold is True


def test_docx_missing_extra(monkeypatch):
    import sys

    from isis_report_lib.exporting.docx import _require_docx

    monkeypatch.setitem(sys.modules, "docx", None)
    with pytest.raises(ImportError, match="docx"):
        _require_docx()


async def test_agenerate_docx_and_docx_options():
    import zipfile

    docx = pytest.importorskip("docx")
    payload = {
        "meta": {"title": "Board", "sub_title": "Q1", "locale": "en-US"},
        "layout": {"name": {"label": "Name"}, "qty": {"label": "Qty", "format_mask": "int", "aggregate": "sum"}},
        "data": [{"name": "Pen", "qty": 2}, {"name": "Book", "qty": 3}],
    }
    data = await agenerate_docx(payload, docx_options={"reproducible": True})
    assert data == generate_docx(payload, docx_options={"reproducible": True})
    assert data != generate_docx(payload)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in archive.infolist())
        assert b"1970-01-01T00:00:00Z" in archive.read("docProps/core.xml")
    toon = "meta:\n  title: T\n  mode: exact\ndata[1]:\n  - product: Pen\n"
    async_toon = await agenerate_docx_from_toon(toon)
    sync_toon = generate_docx_from_toon(toon)
    assert docx.Document(io.BytesIO(async_toon)).paragraphs[0].text == docx.Document(io.BytesIO(sync_toon)).paragraphs[0].text
    reproducible = {"reproducible": True}
    assert generate_docx_from_toon(toon, docx_options=reproducible) == await agenerate_docx_from_toon(toon, docx_options=reproducible)
    for options, field in [
        ([], "docx_options"),
        ({"other": True}, "docx_options.other"),
        ({"reproducible": "yes"}, "docx_options.reproducible"),
    ]:
        with pytest.raises(ExportError) as excinfo:
            generate_docx(payload, docx_options=options)  # type: ignore[arg-type]
        assert excinfo.value.field == field


def test_generate_docx_edges():
    docx = pytest.importorskip("docx")

    from isis_report_lib.exporting.docx import write_docx

    toon = "meta:\n  title: T\n  source_note: src\ndata[1]:\n  - v: 1\n"
    data = generate_docx_from_toon(toon)
    document = docx.Document(io.BytesIO(data))
    texts = [paragraph.text for paragraph in document.paragraphs]
    assert any("src" in text for text in texts)
    with pytest.raises(ValueError, match="stream"):
        write_docx([], [], {}, None)


def test_add_native_chart_scatter_uses_numeric_x_column() -> None:
    from openpyxl import Workbook
    from openpyxl.chart import ScatterChart

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["X", "Value"])
    ws.append([1, 10])
    ws.append([2, 20])
    table = Table(
        key="Trend",
        columns=[Column("x", "X"), Column("value", "Value")],
        rows=[{"x": 1, "value": 10}, {"x": 2, "value": 20}],
        chart={"kind": "scatter", "numeric_x": True, "title": "Trend", "color": "#1B7A3D"},
    )
    _add_native_chart(ws, 1, table)
    assert isinstance(ws._charts[0], ScatterChart)
    series = ws._charts[0].series[0]
    assert series.xVal.numRef.f.endswith("$A$2:$A$3")
    assert series.yVal.numRef.f.endswith("$B$2:$B$3")
    assert series.marker.symbol == "circle"
    assert series.marker.graphicalProperties.solidFill.srgbClr == "FF1B7A3D"
    assert series.graphicalProperties.line.solidFill.srgbClr == "FF1B7A3D"
    assert series.graphicalProperties.line.width == 22000


def test_add_native_chart_categorical_scatter_is_a_noop() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    wb = Workbook()
    ws = wb.active
    ws.append(["Label", "Value"])
    ws.append(["A", 1])
    table = Table(
        key="Trend",
        columns=[Column("label", "Label"), Column("value", "Value")],
        rows=[{"label": "A", "value": 1}],
        chart={"kind": "scatter", "title": "Trend"},
    )
    _add_native_chart(ws, 1, table)
    assert ws._charts == []


def test_generate_xlsx_scatter_with_numeric_x() -> None:
    import io

    from openpyxl import load_workbook
    from openpyxl.chart import ScatterChart

    from isis_report_lib import generate_csv, generate_xlsx

    payload = {
        "meta": {"title": "T", "locale": "en-US"},
        "sections": [
            {
                "type": "chart",
                "title": "Risk vs return",
                "chart": {"kind": "scatter", "x": [1, 2, 3], "values": [10, 20, 15], "color": "#1B7A3D"},
            }
        ],
    }
    raw = generate_xlsx(payload)
    wb = load_workbook(io.BytesIO(raw))
    ws = wb.active
    assert [cell.value for cell in ws[2]] == ["X", "Value"]
    assert [cell.value for cell in ws[3]][:2] == [1, 10]
    assert isinstance(ws._charts[0], ScatterChart)
    series = ws._charts[0].series[0]
    assert series.xVal.numRef.f.endswith("$A$3:$A$5")
    assert series.yVal.numRef.f.endswith("$B$3:$B$5")
    assert series.marker.graphicalProperties.solidFill.srgbClr == "FF1B7A3D"
    assert series.graphicalProperties.line.solidFill.srgbClr == "FF1B7A3D"
    csv = generate_csv(payload)
    assert "X,Value\n1,10\n2,20\n3,15\n" in csv


def test_generate_xlsx_native_chart_axis_titles_and_hex_color():
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_xlsx

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "chart",
                "title": "Trend",
                "chart": {
                    "kind": "bar",
                    "labels": ["Jan", "Feb"],
                    "values": [10, 20],
                    "color": "#abc",
                    "x_title": "Month",
                    "y_title": "Sales",
                },
            }
        ],
    }
    raw = generate_xlsx(payload)
    chart = load_workbook(io.BytesIO(raw)).active._charts[0]
    assert chart.x_axis.title.tx.rich.p[0].r[0].t == "Month"
    assert chart.y_axis.title.tx.rich.p[0].r[0].t == "Sales"
    assert chart.series[0].graphicalProperties.solidFill.srgbClr == "FFaabbcc"


def test_generate_xlsx_native_chart_style_and_legend_options():
    import zipfile

    from isis_report_lib import generate_xlsx

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "chart",
                "title": "Trend",
                "chart": {
                    "kind": "bar",
                    "labels": ["Jan", "Feb"],
                    "values": [10, 20],
                    "width": 400,
                    "height": 200,
                    "style": 42,
                    "legend": False,
                },
            }
        ],
    }
    raw = generate_xlsx(payload)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        chart_xml = archive.read("xl/charts/chart1.xml").decode("utf-8")
    assert '<style val="42"/>' in chart_xml
    assert "<legend>" not in chart_xml


def test_svg_only_chart_kinds_have_no_native_excel_chart() -> None:
    from openpyxl import Workbook

    from isis_report_lib.exporting.xlsx import _add_native_chart
    from isis_report_lib.models import Column, Table

    for kind in ("gauge", "heatmap", "waterfall", "treemap", "funnel", "bullet", "boxplot", "box", "histogram"):
        wb = Workbook()
        ws = wb.active
        ws.append(["Label", "Value"])
        ws.append(["A", 1])
        table = Table(
            key="Chart",
            columns=[Column("label", "Label"), Column("value", "Value")],
            rows=[{"label": "A", "value": 1}],
            chart={"kind": kind, "title": "Chart"},
        )
        _add_native_chart(ws, 1, table)
        assert ws._charts == [], kind


def test_bullet_chart_flattens_targets_in_csv_and_xlsx() -> None:
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_csv, generate_xlsx

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "chart",
                "title": "Revenue",
                "chart": {"kind": "bullet", "labels": ["Revenue"], "values": [80], "targets": [100]},
            }
        ],
    }
    csv = generate_csv(payload)
    assert "Label,Value,Target\nRevenue,80,100\n" in csv
    ws = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert [cell.value for cell in ws[2]] == ["Label", "Value", "Target"]
    assert ws._charts == []


def test_generate_docx_composed_sections_and_images():

    docx = pytest.importorskip("docx")
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    payload = {
        "meta": {
            "title": "Board",
            "company": "ACME",
            "locale": "en-US",
            "source_note": "ERP export",
            "logo": png,
        },
        "sections": [
            {"type": "toc", "title": "Contents"},
            {"type": "text", "title": "Intro", "paragraphs": ["Hello.", "World."], "source": "Notes"},
            {
                "type": "table",
                "title": "Sales",
                "layout": {
                    "product": {"label": "Product"},
                    "total": {"label": "Total", "format_mask": "currency", "aggregate": "sum"},
                },
                "data": [{"product": "Pen", "total": 5.5}, {"product": "Book", "total": 10}],
            },
            {
                "type": "kpi",
                "title": "Totals",
                "items": [{"label": "Orders", "value": 42, "format_mask": "int", "footnote": "Counted."}],
            },
            {
                "type": "image",
                "title": "Figure",
                "src": png,
                "alt": "Company mark",
                "caption": "Company logo",
                "width": 96,
            },
            {"type": "chart", "title": "Trend", "chart": {"kind": "bar", "labels": ["Jan", "Feb"], "values": [1, 2]}},
            {
                "type": "chart",
                "title": "Targets",
                "chart": {"kind": "bullet", "labels": ["Revenue"], "values": [80], "targets": [100]},
            },
            {
                "type": "chart",
                "title": "Scores",
                "chart": {"kind": "boxplot", "labels": ["A"], "values": [[1, 2, 3, 4, 100]]},
            },
            {
                "type": "crosstab",
                "title": "Regions",
                "data": [{"region": "N", "q": "Q1", "total": 10}, {"region": "S", "q": "Q2", "total": 5}],
                "rows": "region",
                "columns": "q",
                "measure": "total",
                "function": "sum",
            },
            {"type": "html", "title": "Note", "html": "<p>Safe <b>note</b></p><script>alert(1)</script>"},
        ],
    }
    raw = generate_docx(payload)
    assert raw[:2] == b"PK"
    document = docx.Document(io.BytesIO(raw))
    texts = [paragraph.text for paragraph in document.paragraphs]
    assert "Board" in texts and "Contents" in texts and "Intro" in texts
    assert "Hello." in texts and "World." in texts and "Company logo" in texts
    assert "Safe note" in texts and "alert(1)" not in texts
    assert any(text == "[source] ERP export" for text in texts)
    assert any(text == "[source] Notes" for text in texts)
    assert any(text == "[*] Counted." or text.startswith("[") and "Counted." in text for text in texts)
    assert len(document.inline_shapes) == 2
    descriptions = [shape._inline.docPr.get("descr") for shape in document.inline_shapes]
    assert descriptions == ["ACME", "Company mark"]
    headers = [[cell.text for cell in table.rows[0].cells] for table in document.tables]
    assert ["Product", "Total"] in headers
    assert ["Item", "Value"] in headers
    assert ["Label", "Value"] in headers
    assert ["Label", "Value", "Target"] in headers
    bullet_rows = next(table for table in document.tables if len(table.rows[0].cells) == 3 and table.rows[0].cells[2].text == "Target")
    assert [cell.text for cell in bullet_rows.rows[1].cells] == ["Revenue", "80", "100"]
    assert ["Label", "Low", "Q1", "Median", "Q3", "High", "Outliers"] in headers
    box_rows = next(table for table in document.tables if len(table.rows[0].cells) == 7)
    assert [cell.text for cell in box_rows.rows[1].cells] == ["A", "1.0", "2.0", "3.0", "4.0", "4.0", "100"]


def test_boxplot_chart_flattens_stats_in_csv_and_xlsx() -> None:
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_csv, generate_xlsx

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "chart",
                "title": "Scores",
                "chart": {"kind": "boxplot", "labels": ["A", "B"], "values": [[1, 2, 3, 4, 100], [10, 12, 14]]},
            }
        ],
    }
    csv = generate_csv(payload)
    assert "Label,Low,Q1,Median,Q3,High,Outliers\nA,1.0,2.0,3.0,4.0,4.0,100\nB,10.0,11.0,12.0,13.0,14.0,\n" in csv
    ws = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert [cell.value for cell in ws[2]] == ["Label", "Low", "Q1", "Median", "Q3", "High", "Outliers"]
    assert [cell.value for cell in ws[3]][:7] == ["A", 1, 2, 3, 4, 4, "100"]
    assert ws._charts == []


@pytest.mark.parametrize(("locale", "target"), [("en-US", "Target"), ("pt-BR", "Meta"), ("ja-JP", "目標")])
def test_bullet_chart_target_header_follows_locale(locale: str, target: str) -> None:
    from openpyxl import load_workbook

    payload = {
        "meta": {"title": "T", "locale": locale},
        "sections": [
            {
                "type": "chart",
                "title": "Revenue",
                "chart": {"kind": "bullet", "labels": ["Revenue"], "values": [80], "targets": [100]},
            }
        ],
    }
    assert f"Label,Value,{target}\nRevenue,80,100\n" in generate_csv(payload)
    ws = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert [cell.value for cell in ws[2]] == ["Label", "Value", target]


def test_docx_bullet_target_header_follows_locale() -> None:
    docx = pytest.importorskip("docx")
    payload = {
        "meta": {"title": "T", "locale": "ja-JP"},
        "sections": [
            {
                "type": "chart",
                "title": "Revenue",
                "chart": {"kind": "bullet", "labels": ["Revenue"], "values": [80], "targets": [100]},
            }
        ],
    }
    document = docx.Document(io.BytesIO(generate_docx(payload)))
    headers = [[cell.text for cell in table.rows[0].cells] for table in document.tables]
    assert ["Label", "Value", "目標"] in headers


def test_generate_parquet_public_helpers():
    pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq

    from isis_report_lib import generate_parquet, write_parquet

    payload = {
        "meta": {"title": "T"},
        "layout": {"a": {"label": "A", "format_mask": "int"}},
        "data": [{"a": 1}, {"a": 2}],
    }
    raw = generate_parquet(payload)
    assert raw[:4] == b"PAR1"
    table = pq.read_table(io.BytesIO(raw))
    assert table.column_names == ["a"] and table.num_rows == 2
    stream = io.BytesIO()
    write_parquet(payload, stream)
    assert pq.read_table(io.BytesIO(stream.getvalue())).to_pylist() == table.to_pylist()
    with pytest.raises(ValueError, match="Unknown table"):
        generate_parquet(payload, table="missing")
    with pytest.raises(ValueError, match="binary stream"):
        write_parquet(payload, None)


async def test_agenerate_parquet_selection_and_limits():
    pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq

    from isis_report_lib import QuotaExceededError, agenerate_parquet, generate_parquet

    payload = {
        "meta": {"title": "T"},
        "layout": {"items": {"name": {"label": "Name"}, "qty": {"label": "Qty", "format_mask": "int"}}},
        "data": [{"items": [{"name": "Pen", "qty": 1}]}],
    }
    raw = await agenerate_parquet(payload, table="items")
    assert pq.read_table(io.BytesIO(raw)).to_pylist() == [{"name": "Pen", "qty": 1}]
    with pytest.raises(QuotaExceededError):
        generate_parquet(payload, limits={"max_bytes": 1})


def test_histogram_chart_flattens_bins_in_csv_and_xlsx() -> None:
    import io

    from openpyxl import load_workbook

    from isis_report_lib import generate_csv, generate_xlsx

    payload = {
        "meta": {"title": "T"},
        "sections": [
            {
                "type": "chart",
                "title": "Scores",
                "chart": {"kind": "histogram", "values": [1, 2, 2, 3, 4], "bins": 2},
            }
        ],
    }
    csv = generate_csv(payload)
    assert "Bin,Count\n1 - 2.5,3\n2.5 - 4,2\n" in csv
    ws = load_workbook(io.BytesIO(generate_xlsx(payload))).active
    assert [cell.value for cell in ws[2]] == ["Bin", "Count"]
    assert [cell.value for cell in ws[3]][:2] == ["1 - 2.5", 3]
    assert ws._charts == []


def test_docx_histogram_chart_flattens_bins() -> None:
    docx = pytest.importorskip("docx")
    payload = {
        "meta": {"title": "T", "locale": "en-US"},
        "sections": [
            {
                "type": "chart",
                "title": "Scores",
                "chart": {"kind": "histogram", "values": [1, 2, 2, 3, 4], "bins": 2},
            }
        ],
    }
    document = docx.Document(io.BytesIO(generate_docx(payload)))
    headers = [[cell.text for cell in table.rows[0].cells] for table in document.tables]
    assert ["Bin", "Count"] in headers
    table = next(table for table in document.tables if [cell.text for cell in table.rows[0].cells] == ["Bin", "Count"])
    assert [cell.text for cell in table.rows[1].cells] == ["1 - 2.5", "3"]
    assert [cell.text for cell in table.rows[2].cells] == ["2.5 - 4", "2"]


def test_generate_docx_page_footer_from_meta() -> None:
    from datetime import date

    docx = pytest.importorskip("docx")
    payload = {
        "meta": {
            "title": "Delivery receipt",
            "locale": "en-US",
            "footer": {
                "text": "Delivery date: {value}\nSignature: ____________________",
                "field": "delivery_date",
            },
        },
        "layout": {"delivery_date": {"label": "Delivery date", "format_mask": "dd/MM/yyyy"}},
        "data": [{"delivery_date": date(2026, 12, 21)}],
    }
    document = docx.Document(io.BytesIO(generate_docx(payload)))
    texts = [paragraph.text for section in document.sections for paragraph in section.footer.paragraphs]
    assert "Delivery date: 21/12/2026" in texts
    assert "Signature: ____________________" in texts


def test_generate_docx_without_footer_keeps_default_footer_empty() -> None:
    docx = pytest.importorskip("docx")
    payload = {"meta": {"title": "T"}, "layout": {"name": {"label": "Name"}}, "data": [{"name": "A"}]}
    document = docx.Document(io.BytesIO(generate_docx(payload)))
    texts = [paragraph.text for section in document.sections for paragraph in section.footer.paragraphs]
    assert all(not text for text in texts)


def test_xlsx_print_footer_from_meta() -> None:
    from datetime import date

    pytest.importorskip("openpyxl")
    from openpyxl import load_workbook

    payload = {
        "meta": {
            "title": "Delivery receipt",
            "locale": "en-US",
            "footer": {"text": "Delivery date: {value}\nSignature: ____", "field": "delivery_date"},
        },
        "layout": {"delivery_date": {"label": "Delivery date", "format_mask": "dd/MM/yyyy"}},
        "data": [{"delivery_date": date(2026, 12, 21)}],
    }
    workbook = load_workbook(io.BytesIO(generate_xlsx(payload)))
    ws = workbook.active
    assert ws.oddFooter.center.text == "Delivery date: 21/12/2026 | Signature: ____"
