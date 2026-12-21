"""Payload builder tests (pandas/CSV/JSON/JSONL/schema)."""

import io
import json

import pytest


def test_from_dataframe_converts_and_cleans():
    pd = pytest.importorskip("pandas")
    import datetime

    from isis_report_lib.inputs import from_dataframe

    df = pd.DataFrame(
        {
            "product": ["Pen", None],
            "total": [10.5, float("nan")],
            "when": [pd.Timestamp("2024-01-01"), pd.NaT],
            "active": [True, False],
        }
    )
    payload = from_dataframe(df, meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    rows = payload["data"]
    assert rows[0]["product"] == "Pen"
    assert rows[1]["product"] is None
    assert rows[1]["total"] is None
    assert rows[0]["when"] == datetime.datetime(2024, 1, 1)
    assert rows[1]["when"] is None
    assert "layout" not in payload
    payload = from_dataframe(df, layout={"product": {"label": "Product"}})
    assert payload["layout"]["product"]["label"] == "Product"


def test_from_dataframe_missing_pandas(monkeypatch):
    import sys

    from isis_report_lib import inputs

    monkeypatch.setitem(sys.modules, "pandas", None)
    with pytest.raises(ImportError, match="pip install isis-report-lib\\[pandas\\]"):
        inputs.from_dataframe(object())


def test_from_polars_converts_and_cleans():
    pl = pytest.importorskip("polars")
    import datetime

    from isis_report_lib.inputs import from_polars

    df = pl.DataFrame(
        {
            "product": ["Pen", None],
            "total": [10.5, float("nan")],
            "when": [datetime.date(2024, 1, 1), None],
            "active": [True, False],
        }
    )
    payload = from_polars(df, meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    rows = payload["data"]
    assert rows[0]["product"] == "Pen"
    assert rows[1]["product"] is None
    assert rows[1]["total"] is None
    assert rows[0]["when"] == datetime.date(2024, 1, 1)
    assert rows[1]["when"] is None
    assert "layout" not in payload
    payload = from_polars(df, layout={"product": {"label": "Product"}})
    assert payload["layout"]["product"]["label"] == "Product"


def test_from_polars_missing_polars(monkeypatch):
    import sys

    from isis_report_lib import inputs

    monkeypatch.setitem(sys.modules, "polars", None)
    with pytest.raises(ImportError, match="pip install isis-report-lib\\[polars\\]"):
        inputs.from_polars(object())


def test_from_polars_with_stub_dataframe(monkeypatch):
    import sys
    import types

    from isis_report_lib.inputs import from_polars

    monkeypatch.setitem(sys.modules, "polars", types.ModuleType("polars"))

    class Frame:
        def to_dicts(self):
            return [{"total": 1.0}, {"total": float("nan")}, {"total": None}]

    payload = from_polars(Frame())
    assert payload["data"] == [{"total": 1.0}, {"total": None}, {"total": None}]


def test_from_arrow_converts_and_cleans():
    pa = pytest.importorskip("pyarrow")
    import datetime

    from isis_report_lib.inputs import from_arrow

    table = pa.table(
        {
            "product": ["Pen", None],
            "total": pa.array([10.5, float("nan")], type=pa.float64()),
            "when": [datetime.date(2024, 1, 1), None],
        }
    )
    payload = from_arrow(table, meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    rows = payload["data"]
    assert rows[0]["product"] == "Pen"
    assert rows[1]["product"] is None
    assert rows[1]["total"] is None
    assert rows[0]["when"] == datetime.date(2024, 1, 1)
    assert rows[1]["when"] is None
    assert from_arrow(table.to_batches()[0])["data"] == rows
    assert from_arrow(table, layout={"product": {"label": "Product"}})["layout"]["product"]["label"] == "Product"


def test_from_arrow_missing_arrow(monkeypatch):
    import sys

    from isis_report_lib import inputs

    monkeypatch.setitem(sys.modules, "pyarrow", None)
    with pytest.raises(ImportError, match="pip install isis-report-lib\\[arrow\\]"):
        inputs.from_arrow(object())


def test_from_arrow_with_stub_table(monkeypatch):
    import sys
    import types

    from isis_report_lib.inputs import from_arrow

    monkeypatch.setitem(sys.modules, "pyarrow", types.ModuleType("pyarrow"))

    class Table:
        def to_pylist(self):
            return [{"total": 1.0}, {"total": float("nan")}, {"total": None}]

    payload = from_arrow(Table())
    assert payload["data"] == [{"total": 1.0}, {"total": None}, {"total": None}]
    with pytest.raises(ValueError, match="pyarrow Table or RecordBatch"):
        from_arrow(object())


def test_from_duckdb_connection_and_relation():
    duckdb = pytest.importorskip("duckdb")

    from isis_report_lib.inputs import from_duckdb

    conn = duckdb.connect()
    try:
        conn.execute("CREATE TABLE sales(product VARCHAR, total DOUBLE)")
        conn.execute("INSERT INTO sales VALUES ('Pen', 10.5), (NULL, 'NaN'::DOUBLE)")
        payload = from_duckdb(conn, "SELECT product, total FROM sales ORDER BY total NULLS LAST", meta={"title": "T"})
        assert payload["meta"] == {"title": "T"}
        assert payload["data"] == [{"product": "Pen", "total": 10.5}, {"product": None, "total": None}]
        relation = conn.sql("SELECT product, total FROM sales ORDER BY total NULLS LAST")
        assert from_duckdb(relation)["data"] == payload["data"]
        assert from_duckdb(relation, layout={"product": {"label": "Product"}})["layout"]["product"]["label"] == "Product"
    finally:
        conn.close()


def test_from_duckdb_missing_duckdb(monkeypatch):
    import sys

    from isis_report_lib import inputs

    monkeypatch.setitem(sys.modules, "duckdb", None)
    with pytest.raises(ImportError, match="pip install isis-report-lib\\[duckdb\\]"):
        inputs.from_duckdb(object())


def test_from_duckdb_stub_connection_and_relation(monkeypatch):
    import sys
    import types

    from isis_report_lib.inputs import from_duckdb

    monkeypatch.setitem(sys.modules, "duckdb", types.ModuleType("duckdb"))

    class Result:
        description = [("product",), ("total",)]

        def fetchall(self):
            return [("Pen", 10.5), (None, float("nan"))]

    class Connection:
        def execute(self, query):
            assert query == "SELECT product, total FROM sales"
            return Result()

    payload = from_duckdb(Connection(), "SELECT product, total FROM sales")
    assert payload["data"] == [{"product": "Pen", "total": 10.5}, {"product": None, "total": None}]

    class Relation:
        columns = ["total"]

        def fetchall(self):
            return [(1.0,), (float("nan"),), (None,)]

    assert from_duckdb(Relation())["data"] == [{"total": 1.0}, {"total": None}, {"total": None}]
    with pytest.raises(ValueError, match="non-empty SQL"):
        from_duckdb(Connection(), "  ")
    with pytest.raises(ValueError, match="DuckDB connection"):
        from_duckdb(Relation(), "SELECT 1")
    with pytest.raises(ValueError, match="column metadata"):
        from_duckdb(object())

    class BadRows:
        description = [("a",)]

        def fetchall(self):
            return [(1, 2)]

    with pytest.raises(ValueError, match="row width"):
        from_duckdb(BadRows())


def test_from_dbapi_connection_and_cursor():
    import sqlite3

    from isis_report_lib.inputs import from_dbapi

    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE sales(product TEXT, total REAL)")
        conn.executemany("INSERT INTO sales VALUES (?, ?)", [("Pen", 10.5), (None, None)])
        payload = from_dbapi(conn, "SELECT product, total FROM sales ORDER BY total", meta={"title": "T"})
        assert payload["meta"] == {"title": "T"}
        assert payload["data"] == [{"product": None, "total": None}, {"product": "Pen", "total": 10.5}]
        named = from_dbapi(conn, "SELECT product, total FROM sales WHERE product = :product", {"product": "Pen"})
        assert named["data"] == [{"product": "Pen", "total": 10.5}]
        cursor = conn.cursor()
        cursor.execute("SELECT product, total FROM sales WHERE product = ?", ("Pen",))
        assert from_dbapi(cursor)["data"] == [{"product": "Pen", "total": 10.5}]
        cursor.execute("SELECT 1")
        assert cursor.fetchone() == (1,)
        cursor.close()
        layout = from_dbapi(conn, "SELECT product, total FROM sales ORDER BY total", layout={"product": {"label": "Product"}})
        assert layout["layout"]["product"]["label"] == "Product"
    finally:
        conn.close()


def test_from_dbapi_stub_and_errors():
    from isis_report_lib.inputs import from_dbapi

    class Cursor:
        description = [("product",), ("total",)]
        closed = False

        def execute(self, query, parameters=None):
            self.query = query
            self.parameters = parameters

        def fetchall(self):
            return [("Pen", 10.5), (None, float("nan"))]

        def close(self):
            self.closed = True

    class Empty(Cursor):
        description = None

    class Connection:
        def __init__(self):
            self.cursor_obj = Cursor()

        def cursor(self):
            return self.cursor_obj

    conn = Connection()
    assert from_dbapi(conn, "SELECT product, total FROM sales")["data"] == [
        {"product": "Pen", "total": 10.5},
        {"product": None, "total": None},
    ]
    assert conn.cursor_obj.closed

    cursor = Cursor()
    assert from_dbapi(cursor)["data"] == [{"product": "Pen", "total": 10.5}, {"product": None, "total": None}]
    assert not cursor.closed

    with pytest.raises(ValueError, match="non-empty SQL"):
        from_dbapi(cursor, "  ")
    with pytest.raises(ValueError, match="sequence or mapping"):
        from_dbapi(cursor, "SELECT 1", "not-parameters")
    with pytest.raises(ValueError, match="connection or cursor"):
        from_dbapi(object())
    with pytest.raises(ValueError, match="no result"):
        from_dbapi(Empty())
    with pytest.raises(ValueError, match="row width"):
        from_dbapi(type("Bad", (), {"description": [("a",)], "execute": lambda self, q: None, "fetchall": lambda self: [(1, 2)]})())


def test_from_csv_file_and_handle(tmp_path):
    from isis_report_lib.inputs import from_csv

    src = tmp_path / "in.csv"
    src.write_text("product,total,active\nPen,10.5,true\nPencil,2,\n", encoding="utf-8")
    payload = from_csv(src)
    assert payload["data"] == [
        {"product": "Pen", "total": 10.5, "active": True},
        {"product": "Pencil", "total": 2, "active": ""},
    ]
    with open(src, encoding="utf-8") as handle:
        assert from_csv(handle, meta={"title": "T"}, delimiter=",")["meta"] == {"title": "T"}
    semi = tmp_path / "semi.csv"
    semi.write_text("a;b\n1;2\n", encoding="utf-8")
    assert from_csv(semi, delimiter=";")["data"] == [{"a": 1, "b": 2}]


def test_from_json_list_dict_and_errors(tmp_path):
    from isis_report_lib.inputs import from_json

    src = tmp_path / "in.json"
    src.write_text('[{"a": 1}]', encoding="utf-8")
    assert from_json(src) == {"data": [{"a": 1}]}
    assert from_json(src, meta={"title": "T"})["meta"] == {"title": "T"}
    full = tmp_path / "full.json"
    full.write_text(json.dumps({"meta": {"title": "A"}, "data": [{"a": 1}]}), encoding="utf-8")
    assert from_json(full)["meta"] == {"title": "A"}
    assert from_json(full, meta={"title": "B"})["meta"] == {"title": "B"}
    assert from_json([{"a": 1}]) == {"data": [{"a": 1}]}
    assert from_json({"meta": {"title": "A"}}, layout={"x": {}})["layout"] == {"x": {}}
    bad = tmp_path / "bad.json"
    bad.write_text("42", encoding="utf-8")
    with pytest.raises(ValueError, match="list or a payload object"):
        from_json(bad)


def test_payload_schema_shape():
    from isis_report_lib import payload_schema

    schema = payload_schema()
    assert schema["title"] == "ReportPayload"
    assert set(schema["$defs"]) >= {"MetaInfo"}
    assert "meta" in schema["properties"] and "data" in schema["properties"]


def test_payload_schema_examples():
    from isis_report_lib import payload_schema, validate_payload

    schema = payload_schema()
    json.dumps(schema)
    examples = schema["examples"]
    assert len(examples) == 2
    assert "layout" in examples[0] and "sections" in examples[1]
    for example in examples:
        validate_payload(example)
    props = schema["properties"]
    assert props["meta"]["examples"][0]["title"] == "Sales Order"
    assert props["layout"]["examples"][0]["product"]["label"] == "Product"
    assert props["layout"]["anyOf"][0]["examples"][0]["total"]["aggregate"] == "sum"
    assert props["layout"]["anyOf"][0]["examples"][0]["when"]["format_mask"] == "datetime"
    assert props["layout"]["anyOf"][0]["examples"][0]["when"]["timezone"] == "UTC"
    assert props["data"]["examples"][0][0]["product"] == "Pen"
    assert props["sections"]["examples"][0][0]["type"] == "text"
    assert {item["type"] for item in props["sections"]["anyOf"][0]["items"]["examples"]} == {
        "text",
        "table",
        "kpi",
        "chart",
    }
    meta_props = schema["$defs"]["MetaInfo"]["properties"]
    assert "pt-BR" in meta_props["locale"]["examples"]
    assert meta_props["limits"]["examples"][0]["max_rows"] == 1000
    assert meta_props["footer"]["examples"][0]["field"] == "delivery_date"
    assert "examples" not in meta_props["direction"]  # the enum is its completion list
    # Each call returns an independent schema (no shared mutable example dicts).
    schema["examples"][0]["meta"]["title"] = "changed"
    assert payload_schema()["examples"][0]["meta"]["title"] == "Sales Order"


def test_clean_value_edge_cases():
    pd = pytest.importorskip("pandas")

    from isis_report_lib.inputs import _clean_value

    assert _clean_value([1, 2], pd) == [1, 2]  # pd.isna() unusable -> passthrough
    assert _clean_value("x", pd) == "x"


def test_from_json_file_handle():
    from isis_report_lib.inputs import from_json

    assert from_json(io.StringIO('[{"a": 1}]')) == {"data": [{"a": 1}]}


def test_from_jsonl_valid_file_path(tmp_path):
    from isis_report_lib.inputs import from_jsonl

    src = tmp_path / "data.jsonl"
    src.write_text('{"x": 10}\n{"y": 20}\n', encoding="utf-8")
    payload = from_jsonl(src)
    assert payload["data"] == [{"x": 10}, {"y": 20}]


def test_from_jsonl_valid_file_handle():
    from isis_report_lib.inputs import from_jsonl

    handle = io.StringIO('{"a": 1}\n{"b": 2}\n')
    payload = from_jsonl(handle)
    assert payload["data"] == [{"a": 1}, {"b": 2}]


def test_from_jsonl_skips_blank_lines():
    from isis_report_lib.inputs import from_jsonl

    content = '{"a": 1}\n\n{"b": 2}\n   \n{"c": 3}\n'
    payload = from_jsonl(io.StringIO(content))
    assert payload["data"] == [{"a": 1}, {"b": 2}, {"c": 3}]


def test_from_jsonl_meta_merged(tmp_path):
    from isis_report_lib.inputs import from_jsonl

    src = tmp_path / "data.jsonl"
    src.write_text('{"x": 10}\n', encoding="utf-8")
    payload = from_jsonl(src, meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    assert payload["data"] == [{"x": 10}]


def test_from_jsonl_layout_merged(tmp_path):
    from isis_report_lib.inputs import from_jsonl

    src = tmp_path / "data.jsonl"
    src.write_text('{"x": 10}\n', encoding="utf-8")
    payload = from_jsonl(src, layout={"x": {"label": "X"}})
    assert payload["layout"] == {"x": {"label": "X"}}
    assert payload["data"] == [{"x": 10}]


def test_from_jsonl_malformed_json_raises_with_line_number():
    from isis_report_lib.inputs import from_jsonl

    bad = io.StringIO('{"a": 1}\n{invalid}\n')
    with pytest.raises(ValueError, match="Malformed JSON on line 2"):
        from_jsonl(bad)


def test_from_jsonl_non_object_raises_with_line_number():
    from isis_report_lib.inputs import from_jsonl

    with pytest.raises(ValueError, match="JSON value on line 1 is not an object"):
        from_jsonl(io.StringIO("[1, 2]\n"))


def test_from_jsonl_does_not_close_caller_handle():
    from isis_report_lib.inputs import from_jsonl

    handle = io.StringIO('{"a": 1}\n')
    from_jsonl(handle)
    assert not handle.closed


def test_from_jsonl_recursion_error_raises_with_line_number(monkeypatch):
    import isis_report_lib.inputs as inputs

    def deeply_nested(_line: str) -> None:
        raise RecursionError

    monkeypatch.setattr(inputs.json, "loads", deeply_nested)
    with pytest.raises(ValueError, match="nested too deeply"):
        inputs.from_jsonl(io.StringIO('{"a": 1}\n'))


def test_from_excel(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from datetime import date

    from isis_report_lib.inputs import from_excel

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Sales"
    sheet.append(["Name", "Qty", "Price", "When"])
    sheet.append(["Pen", 2, 1.5, date(2026, 1, 1)])
    sheet.append([None, None, None, None])
    sheet.append(["Book", 1, 9.0, date(2026, 2, 2)])
    other = workbook.create_sheet("Other")
    other.append(["Name"])
    other.append(["Only"])
    path = tmp_path / "data.xlsx"
    workbook.save(path)

    payload = from_excel(path)
    assert [row["Name"] for row in payload["data"]] == ["Pen", "Book"]
    assert payload["data"][0]["Qty"] == 2
    assert payload["data"][0]["Price"] == 1.5
    assert str(payload["data"][0]["When"]).startswith("2026-01-01")
    assert from_excel(path, sheet="Other")["data"] == [{"Name": "Only"}]
    assert from_excel(path, sheet=1)["data"] == [{"Name": "Only"}]
    assert len(from_excel(path, limit=1)["data"]) == 1
    with open(path, "rb") as handle:
        assert from_excel(handle)["data"][0]["Name"] == "Pen"


def test_from_excel_header_row_and_duplicate_names(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")

    from isis_report_lib.inputs import from_excel

    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Report title"])
    sheet.append(["Name", "Name", None])
    sheet.append(["a", "b", "c"])
    path = tmp_path / "second.xlsx"
    workbook.save(path)

    payload = from_excel(path, header_row=2)
    assert payload["data"] == [{"Name": "a", "Name (2)": "b", "column_3": "c"}]


def test_from_excel_errors(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")

    from isis_report_lib import InputError
    from isis_report_lib.inputs import from_excel

    path = tmp_path / "data.xlsx"
    workbook = openpyxl.Workbook()
    workbook.active.append(["A"])
    workbook.save(path)
    with pytest.raises(InputError, match="header_row"):
        from_excel(path, header_row=0)
    with pytest.raises(InputError, match="limit"):
        from_excel(path, limit=0)
    with pytest.raises(InputError, match="sheet"):
        from_excel(path, sheet=[])
    with pytest.raises(InputError, match="Sheet not found"):
        from_excel(path, sheet="Nope")
    with pytest.raises(InputError, match="out of range"):
        from_excel(path, sheet=9)
    corrupt = tmp_path / "bad.xlsx"
    corrupt.write_bytes(b"not a zip")
    with pytest.raises(InputError, match="Cannot read"):
        from_excel(corrupt)


def test_from_parquet(tmp_path):
    pytest.importorskip("pyarrow")
    import pyarrow as pa
    import pyarrow.parquet as pq

    from isis_report_lib.inputs import from_parquet

    rows = [{"name": "Pen", "qty": 2, "price": 1.5}, {"name": "Book", "qty": None, "price": 9.0}]
    path = tmp_path / "data.parquet"
    pq.write_table(pa.Table.from_pylist(rows), path)
    payload = from_parquet(path, meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    assert payload["data"][0] == {"name": "Pen", "qty": 2, "price": 1.5}
    with open(path, "rb") as handle:
        assert from_parquet(handle)["data"][1]["name"] == "Book"


def test_from_parquet_without_pyarrow(monkeypatch):
    import sys

    from isis_report_lib.inputs import from_parquet

    monkeypatch.setitem(sys.modules, "pyarrow.parquet", None)
    with pytest.raises(ImportError, match="arrow"):
        from_parquet("data.parquet")


def test_from_markdown_tables(tmp_path):
    from isis_report_lib.inputs import from_markdown

    text = (
        "# Report\n\n"
        "| Name | Qty | Note |\n"
        "| --- | ---: | :---: |\n"
        "| Pen | 2 | ok |\n"
        "| Book | 3 | a \\| b |\n\n"
        "Second table:\n\n"
        "| Code | Value |\n"
        "| --- | --- |\n"
        "| X | 1.5 |\n"
    )
    payload = from_markdown(text.splitlines() and _markdown_file(tmp_path, text))
    assert payload["data"] == [
        {"Name": "Pen", "Qty": 2, "Note": "ok"},
        {"Name": "Book", "Qty": 3, "Note": "a | b"},
    ]
    second = from_markdown(tmp_path / "table.md", table=1)
    assert second["data"] == [{"Code": "X", "Value": 1.5}]
    plain = from_markdown(tmp_path / "table.md", coerce=False)
    assert plain["data"][0]["Qty"] == "2"


def _markdown_file(tmp_path, text):
    path = tmp_path / "table.md"
    path.write_text(text, encoding="utf-8")
    return path


def test_from_markdown_errors(tmp_path):
    from isis_report_lib import InputError
    from isis_report_lib.inputs import from_markdown

    path = _markdown_file(tmp_path, "no tables here\n")
    with pytest.raises(InputError, match="No Markdown table"):
        from_markdown(path)
    with pytest.raises(InputError, match="out of range"):
        from_markdown(_markdown_file(tmp_path, "| A |\n| --- |\n| x |\n"), table=3)
    with pytest.raises(InputError, match="table index"):
        from_markdown(path, table=-1)
    with pytest.raises(InputError, match="Markdown source"):
        from_markdown(42)


def test_from_rows():
    from isis_report_lib.inputs import from_rows

    payload = from_rows([(1, "Pen"), (2, "Book")], columns=["qty", "name"], meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    assert payload["data"] == [{"qty": 1, "name": "Pen"}, {"qty": 2, "name": "Book"}]
    dicts = from_rows([{"b": 2, "a": 1}], columns=["a"])
    assert dicts["data"] == [{"a": 1}]
    assert from_rows([{"b": 2, "a": 1}])["data"] == [{"b": 2, "a": 1}]
    short = from_rows([(1,), (2, "x")], columns=["a", "b"])
    assert short["data"] == [{"a": 1, "b": None}, {"a": 2, "b": "x"}]
    nan = from_rows([(float("nan"),)], columns=["a"])
    assert nan["data"] == [{"a": None}]


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (("text",), "iterable of rows"),
        (([(1, 2)],), "pass columns"),
        (([(1, 2)], ["a"]), "values for"),
        (([{"a": 1}], ["a", "a"]), "unique"),
        (([{"a": 1}], [""]), "unique"),
        (([42], ["a"]), "Invalid row"),
    ],
)
def test_from_rows_errors(args, message):
    from isis_report_lib.inputs import from_rows

    with pytest.raises(ValueError, match=message):
        from_rows(*args)


def test_from_xml():
    from isis_report_lib.inputs import from_xml

    document = (
        "<report>"
        '<row id="1"><name>Pen</name><qty>2</qty><price><v>1.5</v></price></row>'
        '<row id="2"><name>Book</name><qty>1</qty><price><v>9.0</v></price></row>'
        "</report>"
    )
    payload = from_xml(document.splitlines() and _write_text(document), meta={"title": "T"})
    assert payload["meta"] == {"title": "T"}
    assert payload["data"] == [
        {"@id": 1, "name": "Pen", "qty": 2, "price": 1.5},
        {"@id": 2, "name": "Book", "qty": 1, "price": 9.0},
    ]
    plain = from_xml(_write_text(document), coerce=False)
    assert plain["data"][0]["qty"] == "2"


def _write_text(document):
    import tempfile
    from pathlib import Path

    path = Path(tempfile.mkdtemp()) / "data.xml"
    path.write_text(document, encoding="utf-8")
    return path


def test_from_xml_record_tag_and_errors():
    import io

    from isis_report_lib import InputError
    from isis_report_lib.inputs import from_xml

    document = "<report><row><a>1</a></row><other><b>2</b></other></report>"
    assert from_xml(io.StringIO(document), record_tag="row")["data"] == [{"a": 1}]
    assert len(from_xml(io.StringIO(document))["data"]) == 2
    with pytest.raises(InputError, match="DOCTYPE"):
        from_xml(io.StringIO('<!DOCTYPE x [<!ENTITY a "b">]><x><y>&a;</y></x>'))
    with pytest.raises(InputError, match="Invalid XML"):
        from_xml(io.StringIO("<report><row>"))
    with pytest.raises(InputError, match="XML source"):
        from_xml(42)
