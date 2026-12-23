"""Layout converter tests."""

import pytest

from isis_report_lib.layout import (
    aggregate_values,
    build_report,
    convert_data,
    convert_layout,
    evaluate_condition,
    field_visible,
    filter_rows,
    infer_layout,
    is_template_format,
    sort_rows,
    template_header_layout,
)


def test_empty_layout():
    assert convert_layout({}) == {"groups": {"header": []}}


def test_format_field_missing_data_passthrough():
    from isis_report_lib.layout import format_field

    out = format_field("s", {"label": "S", "missing_text": "n/a", "substitutions": {"A": "Active"}})
    assert out["missing_text"] == "n/a"
    assert out["substitutions"] == {"A": "Active"}
    plain = format_field("s", {"label": "S"})
    assert "missing_text" not in plain and "substitutions" not in plain


def test_build_report_empty_detail_list_needs_empty_text():
    layout = {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
        },
    }
    dataset, _ = build_report([{"company": "ACME", "orders": []}], layout)
    assert "details" not in dataset["groups"][0]
    layout_empty = {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "empty_text": "No orders in the period",
        },
    }
    dataset, _ = build_report([{"company": "ACME", "orders": []}], layout_empty)
    table = dataset["groups"][0]["details"]["orders"]
    assert table["rows"] == [] and table["empty_text"] == "No orders in the period"


def test_simple_fields():
    result = convert_layout(
        {
            "name": {"label": "Name", "format_mask": "str", "alignment": "left"},
            "age": {"label": "Age", "format_mask": "int", "alignment": "right"},
        }
    )
    assert len(result["groups"]["header"]) == 2
    assert result["groups"]["header"][0]["name"] == "name"


def test_single_group():
    result = convert_layout(
        {
            "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
            "orders": {
                "order": {"label": "Order", "format_mask": "int", "alignment": "right"},
                "total": {"label": "Total", "format_mask": "float", "alignment": "right"},
            },
        }
    )
    assert result["groups"]["header"][0]["name"] == "company"
    assert result["groups"]["groups"]["header"][0]["name"] == "order"


def test_group_with_detail():
    result = convert_layout(
        {
            "title": {"label": "Title", "format_mask": "str", "alignment": "left"},
            "group": {
                "field": {"label": "Field", "format_mask": "str", "alignment": "left"},
                "details": {
                    "sub1": {"label": "Sub 1", "format_mask": "str", "alignment": "left"},
                    "sub2": {"label": "Sub 2", "format_mask": "int", "alignment": "right"},
                },
            },
        }
    )
    groups = result["groups"]["groups"]
    assert groups["header"][0]["name"] == "field"
    assert groups["detail"][0]["name"] == "sub1"


def test_convert_data_template_format_passthrough():
    data = [{"fields": {"name": "John"}, "groups": []}]
    assert convert_data(data, {}) == {"groups": data}


def test_convert_data_with_group_and_detail():
    data = [{"title": "A", "group": [{"field": "x", "details": [{"sub": 1}, {"sub": 2}]}]}]
    layout = {
        "title": {"label": "Title", "format_mask": "str", "alignment": "left"},
        "group": {
            "field": {"label": "Field", "format_mask": "str", "alignment": "left"},
            "details": {"sub": {"label": "Sub", "format_mask": "int", "alignment": "right"}},
        },
    }
    result = convert_data(data, layout)
    subgroup = result["groups"][0]["groups"][0]
    assert subgroup["fields"] == {"field": "x"}
    assert subgroup["detail"] == [{"sub": 1}, {"sub": 2}]


def test_top_level_record_must_be_object():
    """Regression (found by fuzzing): a scalar row with a declared layout must
    raise ValueError naming the index, not AttributeError mid-traversal."""
    layout = {"a": {"label": "A", "format_mask": "int"}}
    for bad in (5, "x", None, True):
        with pytest.raises(ValueError, match="Invalid data record at index 0"):
            build_report([bad], layout)


def test_nested_group_field_with_scalar_value_fails_closed():
    """Regression (found by fuzzing): a scalar where the layout expects rows must
    raise ValueError, not TypeError from deep inside traversal."""
    layout = {
        "company": {"label": "Company", "format_mask": "str"},
        "orders": {"order": {"label": "Order", "format_mask": "int"}},
    }
    for bad in (5, "x", {"order": 1}, True):
        with pytest.raises(ValueError, match="Group field 'orders' must be a list of records"):
            build_report([{"company": "ACME", "orders": bad}], layout)


def test_nested_group_field_absent_or_none_renders_empty():
    layout = {
        "company": {"label": "Company", "format_mask": "str"},
        "orders": {"order": {"label": "Order", "format_mask": "int"}},
    }
    for missing in ({}, {"orders": None}, {"orders": []}):
        dataset, _ = build_report([{"company": "ACME", **missing}], layout)
        # No rows means no detail table (existing behaviour); the point is that
        # absent/None/empty are accepted, not rejected as a bad shape.
        assert dataset["groups"][0]["fields"] == {"company": "ACME"}
        assert "details" not in dataset["groups"][0]


def test_nested_group_field_skips_non_dict_rows():
    layout = {
        "company": {"label": "Company", "format_mask": "str"},
        "orders": {"order": {"label": "Order", "format_mask": "int"}},
    }
    dataset, _ = build_report([{"company": "ACME", "orders": [{"order": 1}, "junk", 2, None]}], layout)
    assert dataset["groups"][0]["details"]["orders"]["rows"] == [{"order": 1}]


def test_infer_layout_types():
    result = infer_layout([{"name": "John", "age": 30, "price": 9.9, "active": True, "items": [1]}])
    by_name = {f["name"]: f for f in result["groups"]["header"]}
    assert set(by_name) == {"name", "age", "price", "active"}
    assert by_name["age"]["format_mask"] == "int"
    assert by_name["price"]["format_mask"] == "float"
    assert by_name["active"]["format_mask"] == "str"


def test_is_template_format():
    assert is_template_format([]) is False
    assert is_template_format([{"fields": {}}]) is True
    assert is_template_format([{"name": 1}]) is False


AGG_LAYOUT = {
    "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
    "orders": {
        "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
        "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
        "items": {
            "qty": {"label": "Qty", "format_mask": "int", "alignment": "right", "aggregate": "sum"},
            "unit_price": {"label": "Unit", "format_mask": "float", "alignment": "right"},
        },
    },
}

AGG_DATA = [
    {
        "company": "ACME",
        "orders": [
            {
                "order": 1,
                "total": 4000,
                "items": [
                    {"qty": 1, "unit_price": 1500},
                    {"qty": 2, "unit_price": 1250},
                ],
            },
            {"order": 2, "total": 2000, "items": [{"qty": 4, "unit_price": 500}]},
        ],
    }
]


def test_evaluate_condition_operators():
    row = {"status": "paid", "total": 100, "note": None}
    assert evaluate_condition(row, {"field": "status", "equals": "paid"}) is True
    assert evaluate_condition(row, {"field": "status", "not_equals": "paid"}) is False
    assert evaluate_condition(row, {"field": "status", "in": ["paid", "open"]}) is True
    assert evaluate_condition(row, {"field": "status", "not_in": ["paid"]}) is False
    assert evaluate_condition(row, {"field": "total", "gt": 50}) is True
    assert evaluate_condition(row, {"field": "total", "gte": 100}) is True
    assert evaluate_condition(row, {"field": "total", "lt": 50}) is False
    assert evaluate_condition(row, {"field": "total", "lte": 100}) is True
    assert evaluate_condition(row, {"field": "note", "is_null": True}) is True
    assert evaluate_condition(row, {"field": "total", "not_null": True}) is True
    assert evaluate_condition(row, {"field": "total", "gt": "x"}) is False
    with pytest.raises(ValueError, match="no known operator"):
        evaluate_condition(row, {"field": "total", "approx": 100})
    with pytest.raises(ValueError, match="needs a field name"):
        evaluate_condition(row, {"equals": 1})


def test_filter_rows():
    rows = [{"s": "paid"}, {"s": "cancelled"}]
    assert filter_rows(rows, {"field": "s", "equals": "paid"}) == [{"s": "paid"}]
    assert filter_rows(rows, None) == rows
    with pytest.raises(ValueError, match="Invalid \\$print_when"):
        filter_rows(rows, {"equals": "paid"})


def test_sort_rows():
    rows = [{"o": 2}, {"o": 1}, {"o": None}]
    assert [r["o"] for r in sort_rows(rows, [{"field": "o", "direction": "asc"}])] == [1, 2, None]
    assert [r["o"] for r in sort_rows(rows, "-o")] == [2, 1, None]
    assert sort_rows(rows, None) == rows
    with pytest.raises(ValueError, match="Invalid sort direction"):
        sort_rows(rows, [{"field": "o", "direction": "sideways"}])
    with pytest.raises(ValueError, match="Invalid \\$order_by spec"):
        sort_rows(rows, [42])
    with pytest.raises(ValueError, match="needs a field name"):
        sort_rows(rows, [{"direction": "desc"}])


def test_sort_rows_mixed_types_fall_back_to_str():
    rows = [{"o": 10}, {"o": "b"}, {"o": "a"}]
    assert [r["o"] for r in sort_rows(rows, "o")] == [10, "a", "b"]


def test_apply_running_balance():
    from isis_report_lib.layout import _apply_running_balance

    rows = [{"amount": 100}, {"amount": -30}, {"amount": "x"}, {"other": 1}]
    field_defs = {"balance": {"label": "Balance", "running_balance": "amount"}}
    result = _apply_running_balance(rows, field_defs)
    assert [r["balance"] for r in result] == [100, 70, 70, 70]
    assert rows[0].get("balance") is None  # input rows are not mutated
    assert _apply_running_balance([], field_defs) == []
    assert _apply_running_balance(rows, {}) == rows
    assert _apply_running_balance(["not-a-dict"], field_defs)[0] == "not-a-dict"


def test_apply_running_balance_with_start_and_validation():
    from isis_report_lib.layout import _apply_running_balance

    field_defs = {"balance": {"label": "Balance", "running_balance": {"of": "amount", "start": 1000}}}
    result = _apply_running_balance([{"amount": 100}, {"amount": -30}], field_defs)
    assert [r["balance"] for r in result] == [1100, 1070]
    with pytest.raises(ValueError, match="Invalid running_balance start"):
        _apply_running_balance([{"amount": 1}], {"balance": {"running_balance": {"of": "amount", "start": "x"}}})
    with pytest.raises(ValueError, match="Invalid running_balance spec"):
        _apply_running_balance([{"amount": 1}], {"balance": {"running_balance": 42}})


def test_field_visible():
    assert field_visible({"label": "A"}, [{"x": 1}]) is True
    assert field_visible({"label": "A", "visible": False}, [{"x": 1}]) is False
    assert field_visible({"label": "A", "visible_when": {"field": "x", "equals": 1}}, [{"x": 1}]) is True
    assert field_visible({"label": "A", "visible_when": {"field": "x", "equals": 1}}, [{"x": 2}]) is False
    cond = {"field": "x", "not_null": True, "scope": "all"}
    assert field_visible({"label": "A", "visible_when": cond}, [{"x": 1}]) is True
    assert field_visible({"label": "A", "visible_when": cond}, [{"x": 1}, {}]) is False
    with pytest.raises(ValueError, match="Invalid visible_when condition"):
        field_visible({"label": "A", "visible_when": {"equals": 1}}, [{"x": 1}])
    with pytest.raises(ValueError, match="Invalid visible_when scope"):
        field_visible({"label": "A", "visible_when": {"field": "x", "equals": 1, "scope": "many"}}, [{"x": 1}])


def test_visible_fields_combines_conditions():
    from isis_report_lib.layout import _visible_fields

    fields = {
        "any": {"label": "Any", "visible_when": {"field": "a", "equals": 1}},
        "all": {"label": "All", "visible_when": {"field": "b", "not_null": True, "scope": "all"}},
        "hidden": {"label": "Hidden", "visible": False, "visible_when": {"field": "x", "equals": 1}},
        "always": {"label": "Always"},
    }
    assert _visible_fields(fields, [{"a": 0, "b": 1}, {"a": 1, "b": None}, {"a": 0, "b": 2}]) == ["any", "always"]
    assert _visible_fields(fields, []) == ["all", "always"]
    assert _visible_fields(fields, [{"a": 0, "b": 1}, "not-a-row"]) == ["all", "always"]


def test_visible_fields_validation_and_errors():
    from isis_report_lib.layout import _visible_fields

    non_str = {"v": {"label": "V", "visible_when": {"field": 1, "equals": 1}}}
    assert _visible_fields(non_str, []) == []
    with pytest.raises(ValueError, match="Condition needs a field name"):
        _visible_fields(non_str, [{"v": 1}])
    invalid_rule = {"v": {"label": "V", "visible_when": {"field": "v"}}}
    assert _visible_fields(invalid_rule, []) == []
    with pytest.raises(ValueError, match="no known operator"):
        _visible_fields(invalid_rule, [{"v": 1}])


def test_aggregate_fields_matches_aggregate_values():
    from decimal import Decimal

    from isis_report_lib.layout.build import _aggregate_fields

    rows = [
        {"a": 0.1, "b": 1, "c": "x", "d": 4},
        {"a": 0.2, "b": 2, "c": "y", "d": 1},
        {"a": "bad", "b": 3, "c": "x", "d": 2},
        {"b": 4, "d": 3},
        "not-a-dict",
    ]
    specs = {
        "a": ("sum", True),
        "b": ("avg", False),
        "c": ("distinct", False),
        "d": ("median", False),
        "n": ("count", False),
    }
    results = _aggregate_fields(rows, specs)
    assert results == {"a": Decimal("0.3"), "b": 2.5, "c": 2, "d": 2.5, "n": 4}
    for field, (func, decimal_mode) in specs.items():
        assert results[field] == aggregate_values(rows, field, func, decimal_mode)


def test_aggregate_values():
    rows = [{"v": 10}, {"v": 20}, {"v": None}, {"x": 1}]
    assert aggregate_values(rows, "v", "sum") == 30
    assert aggregate_values(rows, "v", "count") == 4
    assert aggregate_values(rows, "v", "avg") == 15
    assert aggregate_values(rows, "v", "min") == 10
    assert aggregate_values(rows, "v", "max") == 20
    assert aggregate_values(rows, "v", "median") == 15
    assert aggregate_values([{"v": "a"}, {"v": "a"}, {"v": "b"}, {"v": None}, {"x": 1}], "v", "distinct") == 2
    assert aggregate_values([], "v", "median") == ""
    assert aggregate_values([], "v", "distinct") == 0
    assert aggregate_values([], "v", "sum") == ""
    assert aggregate_values([{"x": 1}], "v", "sum") == ""
    assert aggregate_values([{"v": 10}, "not-a-dict", 42], "v", "sum") == 10
    with pytest.raises(ValueError, match="Unknown aggregate"):
        aggregate_values(rows, "v", "mode")


def test_build_report_footers_and_summary():
    dataset, layout = build_report(AGG_DATA, AGG_LAYOUT)
    company = dataset["groups"][0]
    assert company["footer"] == {"total": 6000}
    first, second = company["groups"]
    assert first["details"]["items"]["footer"] == {"qty": 3}
    assert second["details"]["items"]["footer"] == {"qty": 4}
    assert [f["name"] for f in layout["groups"]["groups"]["details"]["items"]] == ["qty", "unit_price"]
    assert dataset["summary"] == {"total": 6000, "qty": 7}
    assert [f["name"] for f in layout["groups"]["footer"]] == ["total"]
    assert [f["name"] for f in layout["summary"]] == ["total", "qty"]


def test_build_report_print_when_and_order_by():
    layout = {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "$print_when": {"field": "status", "not_equals": "cancelled"},
            "$order_by": "-order",
        },
    }
    data = [
        {
            "company": "ACME",
            "orders": [
                {"order": 1, "status": "paid"},
                {"order": 3, "status": "cancelled"},
                {"order": 2, "status": "paid"},
            ],
        }
    ]
    dataset, _layout = build_report(data, layout)
    table = dataset["groups"][0]["details"]["orders"]
    assert [r["order"] for r in table["rows"]] == [2, 1]


def test_template_header_layout_ignores_non_dict_fields():
    assert template_header_layout([{"fields": [1, 2]}]) == {"groups": {"header": []}}
    assert template_header_layout([]) == {"groups": {"header": []}}


def test_build_report_visible_false_drops_column():
    layout = {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "secret": {"label": "Secret", "format_mask": "str", "alignment": "left", "visible": False},
    }
    dataset, result = build_report([{"company": "ACME", "secret": "shh"}], layout)
    assert [f["name"] for f in result["groups"]["header"]] == ["company"]
    assert dataset["groups"][0]["fields"] == {"company": "ACME", "secret": "shh"}


def test_build_report_multiple_detail_tables():
    layout = {
        "company": {"label": "Company", "format_mask": "str", "alignment": "left"},
        "orders": {
            "order": {"label": "Code", "format_mask": "int", "alignment": "right"},
            "total": {"label": "Total", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
            "items": {
                "qty": {"label": "Qty", "format_mask": "int", "alignment": "right", "aggregate": "sum"},
            },
            "fees": {
                "kind": {"label": "Fee", "format_mask": "str", "alignment": "left"},
                "amount": {"label": "Amount", "format_mask": "float", "alignment": "right", "aggregate": "sum"},
            },
        },
    }
    data = [
        {
            "company": "ACME",
            "orders": [
                {
                    "order": 1,
                    "total": 4000,
                    "items": [{"qty": 1}, {"qty": 2}],
                    "fees": [{"kind": "Service", "amount": 5.00}, {"kind": "Tax", "amount": 4.01}],
                }
            ],
        }
    ]
    dataset, result = build_report(data, layout)
    order = dataset["groups"][0]["groups"][0]
    assert set(order["details"]) == {"items", "fees"}
    assert order["details"]["items"]["footer"] == {"qty": 3}
    assert order["details"]["fees"]["footer"] == {"amount": 9.01}
    assert "footer" not in order  # table totals live in tfoot; no redundant recap
    assert dataset["groups"][0]["footer"] == {"total": 4000}
    assert [f["name"] for f in result["groups"]["groups"]["details"]["fees"]] == ["kind", "amount"]
    assert dataset["summary"] == {"total": 4000, "qty": 3, "amount": 9.01}


def test_data_bar_domain_is_computed():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report([{"v": 1}, {"v": 5}], {"v": {"label": "V", "data_bar": True}})
    assert layout["groups"]["header"][0]["data_domain"] == [1.0, 5.0]


def test_data_bar_domain_skipped_without_numbers():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report([{"v": "x"}], {"v": {"label": "V", "data_bar": True}})
    assert "data_domain" not in layout["groups"]["header"][0]


def test_value_domain_is_computed():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report(
        [{"v": 1}, {"v": 5}, {"v": 3}],
        {"v": {"label": "V", "cell_rules": [{"max": True, "background": "#ff0000"}]}},
    )
    assert layout["groups"]["header"][0]["value_domain"] == [1.0, 5.0, 3.0]


@pytest.mark.parametrize(
    ("spec", "message"),
    [
        ("nope", "must be an object"),
        ({"type": "date"}, "expected list\\|number"),
        ({"type": "list", "values": []}, "non-empty"),
        ({"type": "list", "values": ["a,b"]}, "no commas"),
        ({"type": "list", "values": ["a"], "bad": 1}, "keys"),
        ({"type": "number"}, "needs min or max"),
        ({"type": "number", "min": 5, "max": 1}, "min must be"),
        ({"type": "number", "min": "x"}, "must be a number"),
    ],
)
def test_invalid_validation_specs(spec, message):
    from isis_report_lib.layout import build_report

    with pytest.raises(ValueError, match=message):
        build_report([{"v": 1}], {"v": {"label": "V", "validation": spec}})


def test_spanner_groups_columns():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report(
        [{"qty": 1, "price": 2, "total": 3}],
        {
            "qty": {"label": "Qty", "spanner": "Amounts"},
            "price": {"label": "Price", "spanner": "Amounts"},
            "total": {"label": "Total"},
        },
    )
    header = layout["groups"]["header"]
    assert header[0]["spanner_span"] == 2
    assert header[1]["spanner_continue"] is True
    assert "spanner_span" not in header[2]


def test_invalid_spanner_rejected():
    from isis_report_lib.layout import build_report

    with pytest.raises(ValueError, match="spanner"):
        build_report([{"v": 1}], {"v": {"label": "V", "spanner": ""}})


def test_column_width_option():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report([{"v": 1, "w": 2}], {"v": {"label": "V", "width": 20}, "w": {"label": "W", "width": "12ch"}})
    header = layout["groups"]["header"]
    assert header[0]["width"] == "20%"
    assert header[1]["width"] == "12ch"
    with pytest.raises(ValueError, match="width"):
        build_report([{"v": 1}], {"v": {"label": "V", "width": 0}})
    with pytest.raises(ValueError, match="width"):
        build_report([{"v": 1}], {"v": {"label": "V", "width": "wide"}})


def test_page_break_option():
    from isis_report_lib.layout import build_report

    layout_def = {
        "orders": {
            "$page_break": "before",
            "order": {"label": "Code", "format_mask": "int"},
            "items": {"qty": {"label": "Qty", "format_mask": "int"}},
        }
    }
    data = [{"orders": [{"order": 1, "items": [{"qty": 1}]}, {"order": 2, "items": [{"qty": 2}]}]}]
    _dataset, layout = build_report(data, layout_def)

    def find(node, key):
        if isinstance(node, dict):
            if key in node:
                return node[key]
            for value in node.values():
                found = find(value, key)
                if found is not None:
                    return found
        return None

    assert find(layout, "page_break") == "before"
    with pytest.raises(ValueError, match="page_break"):
        build_report(data, {"orders": {**layout_def["orders"], "$page_break": "middle"}})


def test_hide_if_missing_option_is_normalized():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report([{"v": 1}], {"v": {"label": "V", "hide_if_missing": True}})
    assert layout["groups"]["header"][0]["hide_if_missing"] is True
    with pytest.raises(ValueError, match="hide_if_missing"):
        build_report([{"v": 1}], {"v": {"label": "V", "hide_if_missing": "yes"}})


def test_rounding_option_is_normalized():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report([{"v": 1.5}], {"v": {"label": "V", "format_mask": "float", "rounding": "half_up"}})
    assert layout["groups"]["header"][0]["rounding"] == "half_up"
    with pytest.raises(ValueError, match="rounding"):
        build_report([{"v": 1}], {"v": {"label": "V", "rounding": "nearest"}})


def test_timezone_option_is_normalized():
    from isis_report_lib.errors import LayoutError
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report(
        [{"v": "2024-12-01T15:04:05"}],
        {"v": {"label": "V", "format_mask": "datetime", "timezone": " UTC "}},
    )
    assert layout["groups"]["header"][0]["timezone"] == "UTC"
    with pytest.raises(LayoutError) as excinfo:
        build_report([{"v": "2024-12-01T15:04:05"}], {"v": {"label": "V", "timezone": "Nope/Zone"}})
    assert excinfo.value.field == "layout.v.timezone"
    assert "Unknown timezone" in str(excinfo.value)
    with pytest.raises(LayoutError) as excinfo:
        build_report([{"v": "2024-12-01T15:04:05"}], {"v": {"label": "V", "timezone": ""}})
    assert excinfo.value.field == "layout.v.timezone"
    assert "Invalid timezone" in str(excinfo.value)


def test_decimal_aggregates_and_running_balance():
    from decimal import Decimal

    from isis_report_lib.layout import _apply_running_balance, aggregate_values

    rows = [{"v": 0.1}, {"v": 0.2}]
    assert aggregate_values(rows, "v", "sum") == 0.30000000000000004
    assert aggregate_values(rows, "v", "sum", True) == Decimal("0.3")
    assert aggregate_values(rows, "v", "avg", True) == Decimal("0.15")
    assert aggregate_values([], "v", "sum", True) == ""
    result = _apply_running_balance(rows, {"balance": {"running_balance": "v", "decimal": True}})
    assert [row["balance"] for row in result] == [Decimal("0.1"), Decimal("0.3")]
    start = _apply_running_balance(
        [{"v": 0.1}],
        {"balance": {"running_balance": {"of": "v", "start": 1}, "decimal": True}},
    )
    assert start[0]["balance"] == Decimal("1.1")


def test_decimal_option_is_normalized():
    from isis_report_lib.layout import build_report

    _dataset, layout = build_report([{"v": 1}], {"v": {"label": "V", "aggregate": "sum", "decimal": True}})
    assert layout["groups"]["header"][0]["decimal"] is True
    with pytest.raises(ValueError, match="decimal"):
        build_report([{"v": 1}], {"v": {"label": "V", "decimal": "yes"}})


def test_row_rules_validation():
    from isis_report_lib.layout import build_report

    data = [{"items": [{"v": 1}]}]
    fields = {"v": {"label": "V"}}
    with pytest.raises(ValueError, match="row_rules"):
        build_report(data, {"items": {**fields, "$row_rules": "nope"}})
    with pytest.raises(ValueError, match="row_rules"):
        build_report(data, {"items": {**fields, "$row_rules": [{"field": "v", "equals": 1}]}})
    with pytest.raises(ValueError, match="row_rules"):
        build_report(data, {"items": {**fields, "$row_rules": [{"equals": 1, "bold": True}]}})
    with pytest.raises(ValueError, match="row_rules"):
        build_report(data, {"items": {**fields, "$row_rules": [{"field": "v", "equals": 1, "background": "red"}]}})


def test_image_option_validation():
    from isis_report_lib.layout import build_report
    from isis_report_lib.layout.fields import validate_image_fields

    validate_image_fields({}, [{"v": 1}])
    validate_image_fields({"photo": {"image": True}}, ["not-a-dict", {"photo": None}])
    with pytest.raises(ValueError, match="image"):
        build_report([{"v": 1}], {"v": {"label": "V", "image": "yes"}})
