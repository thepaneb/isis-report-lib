"""SVG chart builder tests (no browser needed)."""

import pytest

from isis_report_lib.charts import bar_chart, build_chart, line_chart


def test_bar_chart_structure():
    svg = bar_chart(["Jan", "Feb"], [10, 20])
    assert svg.startswith("<svg")
    assert svg.count("<rect") == 2
    assert "Jan" in svg and "Feb" in svg


def test_bar_chart_scales_to_max():
    svg = bar_chart(["A", "B"], [5, 10], width=200, height=100)
    assert 'height="48.0"' in svg  # max value fills the plot area (100-22-30)


def test_line_chart_structure():
    svg = line_chart(["Jan", "Feb", "Mar"], [1, 3, 2])
    assert "<polyline" in svg
    assert svg.count("<circle") == 3


def test_charts_escape_labels():
    svg = bar_chart(["<b>&"], [1])
    assert "&lt;b&gt;&amp;" in svg
    assert "<b>" not in svg.replace("<svg", "").replace("</svg>", "")


def test_charts_reject_bad_series():
    with pytest.raises(ValueError, match="non-empty"):
        bar_chart([], [])
    with pytest.raises(ValueError, match="must match"):
        line_chart(["a", "b"], [1])
    with pytest.raises(ValueError, match="numeric"):
        bar_chart(["a"], ["x"])


def test_build_chart_dispatch_and_options():
    svg = build_chart({"kind": "line", "labels": ["a"], "values": [1], "color": "#FF0000", "width": 400, "height": 200})
    assert 'width="400"' in svg and "#FF0000" in svg
    with pytest.raises(ValueError, match="Unknown chart kind"):
        build_chart({"kind": "sankey", "labels": ["a"], "values": [1]})
    with pytest.raises(ValueError, match="Unknown bar orientation"):
        build_chart({"kind": "bar", "labels": ["a"], "values": [1], "orientation": "diagonal"})


def test_horizontal_bar_chart():
    from isis_report_lib.charts import bar_chart

    svg = bar_chart(["A", "B"], [5, 10], orientation="horizontal")
    assert svg.count("<rect") == 2
    assert "A" in svg and "10" in svg


def test_pie_and_donut_charts():
    from isis_report_lib.charts import build_chart, pie_chart

    svg = pie_chart(["A", "B"], [30, 70])
    assert svg.count("<path") == 2
    assert "30%" in svg and "70%" in svg
    donut = build_chart({"kind": "donut", "labels": ["A", "B"], "values": [1, 1]})
    assert "<circle" in donut
    with pytest.raises(ValueError, match="positive total"):
        pie_chart(["A", "B"], [0, 0])


def test_area_chart_structure():
    from isis_report_lib.charts import area_chart

    svg = area_chart(["A", "B", "C"], [1, 3, 2])
    assert "<polygon" in svg and "<polyline" in svg
    assert svg.count("<circle") == 3


def test_scatter_chart_structure():
    from isis_report_lib.charts import scatter_chart

    svg = scatter_chart(["A", "B"], [5, 10])
    assert svg.count("<circle") == 2
    assert svg.count("<line") == 2


def test_gauge_chart_structure():
    from isis_report_lib.charts import gauge_chart

    svg = gauge_chart(75, minimum=0, maximum=100, label="SLA")
    assert svg.count("<path") == 2
    assert "75" in svg and "SLA" in svg
    with pytest.raises(ValueError, match="maximum"):
        gauge_chart(1, minimum=10, maximum=10)
    with pytest.raises(ValueError, match="numeric"):
        gauge_chart("x")


def test_stacked_bar_chart_structure():
    from isis_report_lib.charts import stacked_bar_chart

    svg = stacked_bar_chart(["A", "B"], [[1, 2], [3, 4]])
    assert svg.count("<rect") == 4
    with pytest.raises(ValueError, match="must match"):
        stacked_bar_chart(["A", "B"], [[1]])
    with pytest.raises(ValueError, match="non-empty"):
        stacked_bar_chart([], [])


@pytest.mark.parametrize("kind", ["bar", "line", "area", "scatter", "stacked", "pie", "donut"])
def test_build_chart_routes_kinds(kind):
    svg = build_chart({"kind": kind, "labels": ["A", "B"], "values": [1, 2]})
    assert svg.startswith("<svg")


def test_build_chart_gauge_and_unknown():
    assert "<path" in build_chart({"kind": "gauge", "values": [42]})
    with pytest.raises(ValueError, match="Unknown chart kind"):
        build_chart({"kind": "sankey", "labels": ["A"], "values": [1]})
    with pytest.raises(ValueError, match="Gauge chart needs a value"):
        build_chart({"kind": "gauge", "values": []})


def test_heatmap_chart_structure():
    from isis_report_lib.charts import heatmap_chart

    svg = heatmap_chart(["A", "B"], [[1, 2], [3, 4]], col_labels=["x", "y"])
    assert svg.count("<rect") == 4
    assert "A" in svg and "x" in svg
    with pytest.raises(ValueError, match="same"):
        heatmap_chart(["A"], [[1, 2], [3]])
    with pytest.raises(ValueError, match="numeric"):
        heatmap_chart(["A"], [["x"]])


def test_radar_chart_structure():
    from isis_report_lib.charts import radar_chart

    svg = radar_chart(["A", "B", "C"], [1, 3, 2])
    assert svg.count("<polygon") >= 2
    with pytest.raises(ValueError, match="three axes"):
        radar_chart(["A", "B"], [1, 2])


def test_waterfall_chart_structure():
    from isis_report_lib.charts import waterfall_chart

    svg = waterfall_chart(["Start", "Up", "Down"], [10, 5, -3])
    assert svg.count("<rect") == 3
    assert "+5" in svg and "-3" in svg


def test_build_chart_routes_new_kinds():
    from isis_report_lib.charts import build_chart

    assert "<rect" in build_chart({"kind": "heatmap", "labels": ["A"], "values": [[1, 2]]})
    assert "<polygon" in build_chart({"kind": "radar", "labels": ["A", "B", "C"], "values": [1, 2, 3]})
    assert "<rect" in build_chart({"kind": "waterfall", "labels": ["A", "B"], "values": [1, -2]})


def test_scatter_chart_with_numeric_x():
    import re

    from isis_report_lib.charts import scatter_chart

    svg = scatter_chart([], [10, 20, 15], x_values=[1, 2, 4])
    assert svg.count("<circle") == 3
    xs = [float(value) for value in re.findall(r'<circle cx="([0-9.]+)"', svg)]
    assert xs == sorted(xs)
    assert xs[2] - xs[1] > xs[1] - xs[0]  # 2 -> 4 is twice the 1 -> 2 step
    assert ">1</text>" in svg and ">4</text>" in svg
    labeled = scatter_chart(["A", "B"], [10, 20], x_values=[0, 3])
    assert ">A</text>" in labeled and ">B</text>" in labeled
    with pytest.raises(ValueError, match="non-empty"):
        scatter_chart([], [1], x_values=[])
    with pytest.raises(ValueError, match="x values must be numeric"):
        scatter_chart([], [1], x_values=["x"])
    with pytest.raises(ValueError, match="x values \\(1\\) and values \\(2\\)"):
        scatter_chart([], [1, 2], x_values=[1])
    with pytest.raises(ValueError, match="labels \\(1\\) and values \\(2\\)"):
        scatter_chart(["A"], [1, 2], x_values=[1, 2])


def test_build_chart_axis_title_validation():
    from isis_report_lib import PayloadError, render_html

    spec = {"kind": "bar", "labels": ["A"], "values": [1]}
    assert build_chart({**spec, "x_title": "Month", "y_title": "Sales"}).startswith("<svg")
    for key in ("x_title", "y_title"):
        with pytest.raises(PayloadError, match=key) as exc:
            build_chart({**spec, key: 123})
        assert exc.value.field == key
    with pytest.raises(PayloadError, match="x_title") as exc:
        render_html({"meta": {"title": "T"}, "sections": [{"type": "chart", "chart": {**spec, "x_title": 1}}]})
    assert exc.value.field == "sections.0.chart.x_title"


def test_build_chart_size_style_and_legend_validation():
    from isis_report_lib import PayloadError, render_html

    spec = {"kind": "bar", "labels": ["A"], "values": [1]}
    assert build_chart({**spec, "width": 800, "height": 400, "style": 48, "legend": False}).startswith("<svg")
    bad_values = {
        "width": (0, -1, 1.5, "600", True, False),
        "height": (0, 1.5, "tall", True),
        "style": (0, 49, 1.5, "42", True, False),
        "legend": (0, 1, "false", []),
    }
    for key, values in bad_values.items():
        for value in values:
            with pytest.raises(PayloadError, match=key) as exc:
                build_chart({**spec, key: value})
            assert exc.value.field == key
    with pytest.raises(PayloadError, match="style") as exc:
        render_html({"meta": {"title": "T"}, "sections": [{"type": "chart", "chart": {**spec, "style": 49}}]})
    assert exc.value.field == "sections.0.chart.style"


def test_build_chart_scatter_numeric_x_and_validation():
    svg = build_chart({"kind": "scatter", "x": [1, 2], "values": [3, 4]})
    assert svg.count("<circle") == 2
    with pytest.raises(ValueError, match="x values must be numeric"):
        build_chart({"kind": "scatter", "x": [1, "x"], "values": [3, 4]})
    with pytest.raises(ValueError, match="must be numeric"):
        build_chart({"kind": "scatter", "x": [1], "values": [True]})


def test_public_render_chart_wraps_build_chart_and_validates():
    from isis_report_lib import render_chart

    svg = render_chart({"kind": "bar", "labels": ["A", "B"], "values": [1, 2]})
    assert svg.startswith("<svg") and "<rect" in svg
    with pytest.raises(ValueError, match="must be an object"):
        render_chart(["not", "a", "spec"])
    with pytest.raises(ValueError, match="Unknown chart kind"):
        render_chart({"kind": "nope"})


def test_treemap_funnel_and_bullet_charts():
    from isis_report_lib.charts import build_chart, bullet_chart, funnel_chart, treemap_chart

    treemap = treemap_chart(["A", "B", "C"], [3, 2, 1])
    assert treemap.count("<rect") == 3
    assert 'aria-label="Treemap chart: A, B, C"' in treemap
    assert "<title>A: 3</title>" in treemap
    assert treemap_chart(["<A>"], [1]).count("&lt;A&gt;") >= 1
    with pytest.raises(ValueError, match="positive total"):
        treemap_chart(["A"], [0])
    with pytest.raises(ValueError, match="must match"):
        treemap_chart(["A", "B"], [1])

    funnel = funnel_chart(["Visit", "Signup", "Pay"], [100, 50, 25])
    assert funnel.count("<polygon") == 3
    assert 'aria-label="Funnel chart: Visit, Signup, Pay"' in funnel
    assert "100 (57%)" in funnel and "50 (29%)" in funnel
    with pytest.raises(ValueError, match="non-negative"):
        funnel_chart(["A"], [-1])
    with pytest.raises(ValueError, match="positive value"):
        funnel_chart(["A"], [0])

    bullet = bullet_chart(["Revenue"], [80], [100], color="#1B7A3D", target_color="#B03A3A")
    assert bullet.count("<rect") == 4  # three qualitative bands + the measure bar
    assert bullet.count("<line") == 1
    assert 'aria-label="Bullet chart: Revenue"' in bullet
    assert "#1B7A3D" in bullet and "#B03A3A" in bullet
    assert "<title>Revenue: 80</title>" in bullet and "<title>Target: 100</title>" in bullet
    with pytest.raises(ValueError, match="must match in length"):
        bullet_chart(["A"], [1, 2], [1])
    with pytest.raises(ValueError, match="targets must be numeric"):
        bullet_chart(["A"], [1], ["x"])
    with pytest.raises(ValueError, match="targets must be non-negative"):
        bullet_chart(["A"], [1], [-1])
    with pytest.raises(ValueError, match="values must be non-negative"):
        bullet_chart(["A"], [-1], [1])
    assert "<rect" in build_chart({"kind": "treemap", "labels": ["A"], "values": [1]})
    assert "<polygon" in build_chart({"kind": "funnel", "labels": ["A"], "values": [1]})
    assert "<line" in build_chart({"kind": "bullet", "labels": ["A"], "values": [1], "targets": [2]})
    with pytest.raises(ValueError, match="Bullet chart targets"):
        build_chart({"kind": "bullet", "labels": ["A"], "values": [1]})


def test_box_plot_stats_chart_and_validation():
    from isis_report_lib.charts import box_plot_chart, box_plot_stats, build_chart

    groups = box_plot_stats(["A", "B"], [[1, 2, 3, 4, 100], [10, 12, 14]])
    first, second = groups
    assert (first["name"], first["low"], first["q1"], first["median"], first["q3"], first["high"], first["outliers"]) == (
        "A",
        1.0,
        2.0,
        3.0,
        4.0,
        4.0,
        [100.0],
    )
    assert (second["name"], second["q1"], second["median"], second["q3"], second["outliers"]) == ("B", 11.0, 12.0, 13.0, [])
    flat = box_plot_stats([], [5, 5, 5])
    assert len(flat) == 1 and flat[0]["name"] == "All" and flat[0]["median"] == 5.0
    unnamed = box_plot_stats([], [[1], [2]])
    assert [group["name"] for group in unnamed] == ["Group 1", "Group 2"]

    svg = box_plot_chart(["<A>", "B"], [[1, 2, 3, 4, 100], [10, 12, 14]], outlier_color="#ff0000")
    assert svg.count("<rect") == 2
    assert svg.count("<circle") == 1
    assert "#ff0000" in svg and "&lt;A&gt;" in svg
    assert "<title>&lt;A&gt;: median 3, Q1 2, Q3 4</title>" in svg
    assert "<title>100</title>" in svg
    assert "Box plot chart: &lt;A&gt;, B" in svg
    assert build_chart({"kind": "box", "values": [1, 2, 3, 4, 100]}).count("<circle") == 1
    assert build_chart({"kind": "boxplot", "labels": ["A"], "values": [1, 2, 3]}).count("<rect") == 1
    with pytest.raises(ValueError, match="at least one value"):
        box_plot_chart([], [])
    with pytest.raises(ValueError, match="at least one value"):
        box_plot_chart(["A"], [[]])
    with pytest.raises(ValueError, match="all numbers or all groups"):
        box_plot_chart([], [1, [2]])
    with pytest.raises(ValueError, match="must match in length"):
        box_plot_chart(["A"], [[1], [2]])
    with pytest.raises(ValueError, match="must be numeric"):
        box_plot_chart([], ["x"])
    with pytest.raises(ValueError, match="must be finite"):
        box_plot_chart([], [float("nan")])
    with pytest.raises(ValueError, match="must be a list"):
        box_plot_chart([], "1,2,3")


def test_histogram_chart_bins_values_and_validation():
    from isis_report_lib import PayloadError
    from isis_report_lib.charts import build_chart, histogram_chart, histogram_stats

    assert histogram_stats([1, 2, 2, 3, 4], 2) == [
        {"low": 1.0, "high": 2.5, "count": 3},
        {"low": 2.5, "high": 4.0, "count": 2},
    ]
    svg = histogram_chart([1, 2, 2, 3, 4], bins=2)
    assert svg.count("<rect") == 2
    assert "Histogram chart: 5 values, 2 bins" in svg
    assert "<title>1 - 2.5: 3</title>" in svg and "<title>2.5 - 4: 2</title>" in svg
    assert build_chart({"kind": "histogram", "values": [1, 2, 3, 4]}).count("<rect") == 2
    assert histogram_chart([5], bins=3).count("<rect") == 1
    for values, kwargs, field, message in [
        ([], {}, "values", "at least one value"),
        ("1,2", {}, "values", "must be a list"),
        (["x"], {}, "values", "must be numeric"),
        ([True], {}, "values", "must be numeric"),
        ([float("nan")], {}, "values", "must be finite"),
        ([1], {"bins": 0}, "bins", "bins"),
        ([1], {"bins": True}, "bins", "bins"),
        ([1], {"bins": 1.5}, "bins", "bins"),
    ]:
        with pytest.raises(PayloadError, match=message) as exc:
            histogram_chart(values, **kwargs)
        assert exc.value.field == field
