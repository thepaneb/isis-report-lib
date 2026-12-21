"""dependency-free SVG charts for the ``chart`` section type."""

import math
from typing import Any
from xml.sax.saxutils import escape

from markupsafe import Markup

from isis_report_lib.errors import PayloadError

DEFAULT_COLORS = ["#0A2F46", "#1B7A3D", "#B8860B", "#8B3A3A", "#4A6FA5", "#6B4A8B"]


def _svg_attr(value: Any) -> str:
    """Escape a value interpolated into a double-quoted SVG attribute."""
    return escape(str(value), {'"': "&quot;"})


def _svg(parts: list[str]) -> Markup:
    """Assemble a pre-built SVG fragment (all interpolations escaped or numeric)."""
    return Markup("".join(parts))  # noqa: S704 - pre-built SVG only (STANDARDS §3.2); nosemgrep: explicit-unescape-with-markup


def _svg_open(width: int, height: int, label: str) -> str:
    """Opening ``<svg>`` tag with an accessible name (WCAG 1.1.1)."""
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}"'
        f' xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{_svg_attr(label)}">'
    )


def _check_series(labels: list[str], values: list[float]) -> list[float]:
    if not labels or not values:
        field_name = "labels" if not labels else "values"
        raise PayloadError("Chart needs non-empty labels and values.", field=field_name)
    if len(labels) != len(values):
        raise PayloadError(
            f"Chart labels ({len(labels)}) and values ({len(values)}) must match in length.",
            field="values",
        )
    try:
        return [float(v) for v in values]
    except (TypeError, ValueError):
        raise PayloadError("Chart values must be numeric", field="values") from None


def _numeric_list(items: Any, label: str, *, field: str = "values") -> list[float]:
    """Coerce a non-empty numeric list (bools and non-numbers rejected)."""
    if not isinstance(items, (list, tuple)) or not items:
        raise PayloadError(f"{label} must be a non-empty list of numbers.", field=field)
    numbers: list[float] = []
    for item in items:
        if isinstance(item, bool):
            raise PayloadError(f"{label} must be numeric", field=field)
        try:
            numbers.append(float(item))
        except (TypeError, ValueError):
            raise PayloadError(f"{label} must be numeric", field=field) from None
    return numbers


def scatter_xy(spec: dict[str, Any]) -> tuple[list[Any], list[Any]]:
    """Validate a numeric scatter chart spec (``x`` and ``values``)."""
    raw_x: Any = spec.get("x")
    raw_values: Any = spec.get("values")
    xs = _numeric_list(raw_x, "Chart x values", field="x")
    numbers = _numeric_list(raw_values, "Chart values", field="values")
    if len(xs) != len(numbers):
        raise PayloadError(f"Chart x values ({len(xs)}) and values ({len(numbers)}) must match in length.", field="x")
    labels = spec.get("labels")
    if labels:
        label_count = len(labels) if isinstance(labels, (list, tuple)) else "invalid"
        if not isinstance(labels, (list, tuple)) or len(labels) != len(numbers):
            raise PayloadError(f"Chart labels ({label_count}) and values ({len(numbers)}) must match in length.", field="labels")
    clean_x = [
        item if isinstance(item, (int, float)) and not isinstance(item, bool) else number for item, number in zip(raw_x, xs, strict=True)
    ]
    clean_values = [
        item if isinstance(item, (int, float)) and not isinstance(item, bool) else number
        for item, number in zip(raw_values, numbers, strict=True)
    ]
    return clean_x, clean_values


def bar_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
    orientation: str = "vertical",
) -> str:
    """Bar chart as an inline SVG string (``orientation``: vertical or horizontal)."""
    if orientation not in ("vertical", "horizontal"):
        raise PayloadError(f"Unknown bar orientation: {orientation!r} (expected vertical|horizontal)", field="orientation")
    color = _svg_attr(color)
    if orientation == "horizontal":
        return _horizontal_bar_chart(labels, values, width, height, color)
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    top, bottom = 22, height - 30
    span = max(numbers) if max(numbers) > 0 else 1
    n = len(numbers)
    slot = width / n
    bar_w = min(slot * 0.6, 60)
    parts = [_svg_open(width, height, f"Bar chart: {', '.join(labels[:6])}")]
    for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
        bar_h = max((value / span) * (bottom - top), 2 if value else 0)
        x = slot * i + (slot - bar_w) / 2
        y = bottom - bar_h
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{color}"/>')
        if value:
            parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{y - 4:.1f}" text-anchor="middle" font-size="11">{value:g}</text>')
        parts.append(f'<text x="{slot * i + slot / 2:.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    parts.append(f'<line x1="0" y1="{bottom}" x2="{width}" y2="{bottom}" stroke="#999"/>')
    parts.append("</svg>")
    return _svg(parts)


def line_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
) -> str:
    """Line chart with dots as an inline SVG string."""
    color = _svg_attr(color)
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    top, bottom, left, right = 22, height - 30, 40, width - 10
    lo, hi = min(0, min(numbers)), max(numbers)
    span = (hi - lo) or 1
    n = len(numbers)
    step = (right - left) / (n - 1) if n > 1 else 0

    def x(i: int) -> float:
        return left + step * i

    def y(v: float) -> float:
        return bottom - (v - lo) / span * (bottom - top)

    parts = [_svg_open(width, height, f"Line chart: {', '.join(labels[:6])}")]
    points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(numbers))
    parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
    for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
        parts.append(f'<circle cx="{x(i):.1f}" cy="{y(value):.1f}" r="3" fill="{color}"/>')
        parts.append(f'<text x="{x(i):.1f}" y="{y(value) - 8:.1f}" text-anchor="middle" font-size="11">{value:g}</text>')
        parts.append(f'<text x="{x(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#999"/>')
    parts.append("</svg>")
    return _svg(parts)


def _horizontal_bar_chart(labels: list[str], values: list[Any], width: int, height: int, color: str) -> str:
    """Horizontal bar chart as an inline SVG string."""
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    left, right, row_h, gap = 120, 10, 26, 10
    plot_w = width - left - right
    span = max(numbers) if max(numbers) > 0 else 1
    plot_h = len(numbers) * (row_h + gap)
    total_h = max(height, plot_h + 20)
    parts = [_svg_open(width, total_h, f"Bar chart: {', '.join(labels[:6])}")]
    for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
        y = 10 + i * (row_h + gap)
        bar_w = max((value / span) * plot_w, 2 if value else 0)
        parts.append(f'<rect x="{left}" y="{y}" width="{bar_w:.1f}" height="{row_h}" fill="{color}"/>')
        if value:
            parts.append(f'<text x="{left + bar_w + 4:.1f}" y="{y + 17}" font-size="11">{value:g}</text>')
        parts.append(f'<text x="{left - 6}" y="{y + 17}" text-anchor="end" font-size="11">{escape(label)}</text>')
    parts.append("</svg>")
    return _svg(parts)


def _spark_numbers(value: Any) -> list[float]:
    """Coerce a sparkline value to numbers (scalar becomes one point; junk is skipped)."""
    items = list(value) if isinstance(value, (list, tuple)) else [value]
    numbers: list[float] = []
    for item in items:
        if item is None or isinstance(item, bool):
            continue
        try:
            numbers.append(float(item))
        except (TypeError, ValueError):
            continue
    return numbers


def sparkline(
    values: Any,
    kind: str = "line",
    width: int = 96,
    height: int = 28,
    color: str = "#0A2F46",
) -> str:
    """Inline SVG nanoplot (``kind``: line or bar); ``""`` when there is no data."""
    if kind not in ("line", "bar"):
        raise PayloadError(f"Unknown sparkline kind: {kind!r} (expected line|bar)", field="kind")
    color = _svg_attr(color)
    numbers = _spark_numbers(values)
    if not numbers:
        return ""
    lo, hi = min(numbers), max(numbers)
    span = (hi - lo) or 1.0
    pad = 2.0
    n = len(numbers)
    parts = [_svg_open(width, height, "Sparkline")]
    if kind == "line":
        step = (width - 2 * pad) / (n - 1) if n > 1 else 0.0

        def point(i: int, v: float) -> str:
            x = pad if n == 1 else pad + step * i
            y = height - pad - (v - lo) / span * (height - 2 * pad)
            return f"{x:.1f},{y:.1f}"

        if n == 1:
            parts.append(f'<circle cx="{width / 2:.1f}" cy="{height / 2:.1f}" r="2.5" fill="{color}"/>')
        else:
            parts.append(
                f'<polyline points="{" ".join(point(i, v) for i, v in enumerate(numbers))}"'
                f' fill="none" stroke="{color}" stroke-width="1.5"/>'
            )
            last = point(n - 1, numbers[-1])
            x, y = last.split(",")
            parts.append(f'<circle cx="{x}" cy="{y}" r="2" fill="{color}"/>')
    else:
        slot = (width - 2 * pad) / n
        bar_w = max(slot * 0.7, 1.0)
        for i, v in enumerate(numbers):
            bar_h = max((v - lo) / span * (height - 2 * pad), 1.0 if v != lo or hi == lo else 0.0)
            left = pad + slot * i + (slot - bar_w) / 2
            parts.append(f'<rect x="{left:.1f}" y="{height - pad - bar_h:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{color}"/>')
    parts.append("</svg>")
    return _svg(parts)


def pie_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    colors: list[str] | None = None,
    donut: bool = False,
) -> str:
    """Pie (or donut) chart with legend as an inline SVG string."""
    colors = [_svg_attr(c) for c in (colors or DEFAULT_COLORS)]
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    total = sum(numbers)
    if total <= 0:
        raise PayloadError("Pie chart needs a positive total.", field="values")
    cx, cy, radius = 150, height // 2, min(140, height // 2 - 10)
    legend_x = 320
    parts = [_svg_open(width, height, f"Pie chart: {', '.join(labels[:6])}")]
    angle = -90.0
    for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
        frac = value / total
        sweep = frac * 360.0
        large = 1 if sweep > 180 else 0
        x1, y1 = cx + radius * math.cos(math.radians(angle)), cy + radius * math.sin(math.radians(angle))
        x2, y2 = cx + radius * math.cos(math.radians(angle + sweep)), cy + radius * math.sin(math.radians(angle + sweep))
        color = colors[i % len(colors)]
        parts.append(f'<path d="M {cx},{cy} L {x1:.1f},{y1:.1f} A {radius},{radius} 0 {large},1 {x2:.1f},{y2:.1f} Z" fill="{color}"/>')
        ly = 30 + i * 24
        parts.append(f'<rect x="{legend_x}" y="{ly - 12}" width="12" height="12" fill="{color}"/>')
        parts.append(f'<text x="{legend_x + 18}" y="{ly}" font-size="12">{escape(label)} ({frac:.0%})</text>')
        angle += sweep
    if donut:
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{radius // 2}" fill="white"/>')
    parts.append("</svg>")
    return _svg(parts)


def area_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
) -> str:
    """Filled area chart as an inline SVG string."""
    color = _svg_attr(color)
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    top, bottom, left, right = 22, height - 30, 40, width - 10
    lo, hi = min(0, min(numbers)), max(numbers)
    span = (hi - lo) or 1
    n = len(numbers)
    step = (right - left) / (n - 1) if n > 1 else 0

    def x(i: int) -> float:
        return left + step * i

    def y(v: float) -> float:
        return bottom - (v - lo) / span * (bottom - top)

    parts = [_svg_open(width, height, f"Area chart: {', '.join(labels[:6])}")]
    points = [(x(i), y(v)) for i, v in enumerate(numbers)]
    line = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
    baseline = y(lo)
    parts.append(
        f'<polygon points="{points[0][0]:.1f},{baseline:.1f} {line} {points[-1][0]:.1f},{baseline:.1f}"'
        f' fill="{color}" fill-opacity="0.25"/>'
    )
    parts.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2"/>')
    for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
        parts.append(f'<circle cx="{x(i):.1f}" cy="{y(value):.1f}" r="3" fill="{color}"/>')
        parts.append(f'<text x="{x(i):.1f}" y="{y(value) - 8:.1f}" text-anchor="middle" font-size="11">{value:g}</text>')
        parts.append(f'<text x="{x(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#999"/>')
    parts.append("</svg>")
    return _svg(parts)


def scatter_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
    x_values: list[Any] | None = None,
) -> str:
    """Scatter chart with axes as an inline SVG string.

    With ``x_values`` (numeric, same length as ``values``) points are placed on
    a numeric x axis; ``labels`` are optional point names. Without it, the
    labels are evenly spaced x categories (legacy behavior).
    """
    color = _svg_attr(color)
    top, bottom, left, right = 22, height - 30, 40, width - 10
    if x_values is None:
        numbers = _check_series([str(label) for label in labels], values)
        labels = [str(label) for label in labels]
        lo, hi = min(0, min(numbers)), max(numbers)
        span = (hi - lo) or 1
        n = len(numbers)
        step = (right - left) / (n - 1) if n > 1 else 0

        def x(i: int) -> float:
            return left + step * i

        def y(v: float) -> float:
            return bottom - (v - lo) / span * (bottom - top)

        parts = [_svg_open(width, height, f"Scatter chart: {', '.join(labels[:6])}")]
        parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#999"/>')
        parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#999"/>')
        for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
            parts.append(f'<circle cx="{x(i):.1f}" cy="{y(value):.1f}" r="4" fill="{color}"/>')
            parts.append(f'<text x="{x(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
        parts.append("</svg>")
        return _svg(parts)

    xs = _numeric_list(x_values, "Chart x values", field="x")
    numbers = _numeric_list(values, "Chart values", field="values")
    if len(xs) != len(numbers):
        raise PayloadError(f"Chart x values ({len(xs)}) and values ({len(numbers)}) must match in length.", field="x")
    point_labels: list[str] = []
    if labels:
        label_count = len(labels) if isinstance(labels, (list, tuple)) else "invalid"
        if not isinstance(labels, (list, tuple)) or len(labels) != len(numbers):
            raise PayloadError(f"Chart labels ({label_count}) and values ({len(numbers)}) must match in length.", field="labels")
        point_labels = [str(label) for label in labels]
    x_lo, x_hi = min(xs), max(xs)
    x_span = x_hi - x_lo
    y_lo, y_hi = min(0.0, min(numbers)), max(numbers)
    y_span = (y_hi - y_lo) or 1

    def x_pos(value: float) -> float:
        if x_span == 0:
            return (left + right) / 2
        return left + (value - x_lo) / x_span * (right - left)

    def y_pos(value: float) -> float:
        return bottom - (value - y_lo) / y_span * (bottom - top)

    accessible = ", ".join(point_labels[:6]) if point_labels else ", ".join(f"{value:g}" for value in xs[:6])
    parts = [_svg_open(width, height, f"Scatter chart: {accessible}")]
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#999"/>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#999"/>')
    for value, number, label in zip(xs, numbers, point_labels or [f"{x:g}" for x in xs], strict=True):
        cx = x_pos(value)
        parts.append(f'<circle cx="{cx:.1f}" cy="{y_pos(number):.1f}" r="4" fill="{color}"/>')
        parts.append(f'<text x="{cx:.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    parts.append("</svg>")
    return _svg(parts)


def gauge_chart(
    value: Any,
    minimum: float = 0.0,
    maximum: float = 100.0,
    label: str = "",
    width: int = 300,
    height: int = 170,
    color: str = "#0A2F46",
) -> str:
    """Half-donut gauge for a single value as an inline SVG string."""
    color = _svg_attr(color)
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise PayloadError("Gauge value must be numeric", field="values") from None
    lo, hi = float(minimum), float(maximum)
    if hi <= lo:
        raise PayloadError("Gauge maximum must be greater than minimum", field="maximum")
    fraction = min(max((number - lo) / (hi - lo), 0.0), 1.0)
    cx, cy = width / 2, height - 20
    radius = min(width / 2 - 20, height - 40)

    def arc(part: float) -> str:
        angle = math.pi * (1 - part)
        end_x = cx + radius * math.cos(angle)
        end_y = cy - radius * math.sin(angle)
        return f"M {cx - radius:.1f},{cy:.1f} A {radius:.1f},{radius:.1f} 0 0,1 {end_x:.1f},{end_y:.1f}"

    parts = [_svg_open(width, height, f"Gauge: {number:g}")]
    parts.append(f'<path d="{arc(1.0)}" fill="none" stroke="#e5e7eb" stroke-width="18"/>')
    if fraction > 0:
        parts.append(f'<path d="{arc(fraction)}" fill="none" stroke="{color}" stroke-width="18"/>')
    parts.append(f'<text x="{cx:.1f}" y="{cy - 12:.1f}" text-anchor="middle" font-size="22" font-weight="600">{number:g}</text>')
    if label:
        parts.append(f'<text x="{cx:.1f}" y="{cy + 8:.1f}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    parts.append("</svg>")
    return _svg(parts)


def stacked_bar_chart(
    labels: list[str],
    series: list[list[Any]],
    width: int = 600,
    height: int = 300,
    colors: list[str] | None = None,
) -> str:
    """Stacked bar chart (one segment per series) as an inline SVG string."""
    labels = [str(label) for label in labels]
    if not labels or not series:
        field_name = "labels" if not labels else "series"
        raise PayloadError("Stacked chart needs non-empty labels and series.", field=field_name)
    numbers: list[list[float]] = []
    for item in series:
        try:
            values = [float(value) for value in item]
        except (TypeError, ValueError):
            raise PayloadError("Chart values must be numeric", field="series") from None
        if len(values) != len(labels):
            raise PayloadError(
                f"Chart labels ({len(labels)}) and values ({len(values)}) must match in length.",
                field="series",
            )
        numbers.append(values)
    palette = [_svg_attr(c) for c in (colors or DEFAULT_COLORS)]
    totals = [sum(item[i] for item in numbers) for i in range(len(labels))]
    top, bottom = 22, height - 30
    span = max(totals) if max(totals) > 0 else 1
    slot = width / len(labels)
    bar_w = min(slot * 0.6, 60)
    parts = [_svg_open(width, height, f"Stacked bar chart: {', '.join(labels[:6])}")]
    for i, label in enumerate(labels):
        left = slot * i + (slot - bar_w) / 2
        cursor = float(bottom)
        for index, item in enumerate(numbers):
            value = item[i]
            if value <= 0:
                continue
            bar_h = value / span * (bottom - top)
            cursor -= bar_h
            color = palette[index % len(palette)]
            parts.append(f'<rect x="{left:.1f}" y="{cursor:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{color}"/>')
        parts.append(f'<text x="{slot * i + slot / 2:.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
    parts.append(f'<line x1="0" y1="{bottom}" x2="{width}" y2="{bottom}" stroke="#999"/>')
    parts.append("</svg>")
    return _svg(parts)


def _fill_text_color(fill: str) -> str:
    """Pick readable text (#ffffff or #111111) for a hex fill."""
    value = fill.lstrip("#")
    if len(value) != 6:
        return "#111111"
    red, green, blue = (int(value[index : index + 2], 16) / 255 for index in (0, 2, 4))
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return "#ffffff" if luminance < 0.5 else "#111111"


def heatmap_chart(
    rows: list[str],
    values: list[list[Any]],
    col_labels: list[str] | None = None,
    width: int = 600,
    height: int | None = None,
    min_color: str = "#f1f5f9",
    max_color: str = "#0A2F46",
) -> str:
    """Heatmap grid (one row per label, cells colored by value) as inline SVG."""
    from isis_report_lib.formatting import color_scale_fill

    row_labels = [str(label) for label in rows]
    matrix: list[list[float]] = []
    for item in values:
        try:
            matrix.append([float(value) for value in item])
        except (TypeError, ValueError):
            raise PayloadError("Heatmap values must be numeric rows", field="values") from None
    if not row_labels or not matrix:
        field_name = "labels" if not row_labels else "values"
        raise PayloadError("Heatmap needs non-empty rows and values.", field=field_name)
    columns = len(matrix[0])
    if columns == 0 or any(len(item) != columns for item in matrix):
        raise PayloadError("Heatmap rows must have the same non-zero length.", field="values")
    numbers = [value for item in matrix for value in item]
    lo, hi = min(numbers), max(numbers)
    column_labels = [str(label) for label in col_labels] if col_labels else []
    left, top, cell_h = 110, 24 if not column_labels else 40, 24
    cell_w = max((width - left - 10) / columns, 8)
    total_h = height or (top + max(len(row_labels), len(matrix)) * cell_h + 10)
    parts = [
        f'<svg width="{width}" height="{total_h}" viewBox="0 0 {width} {total_h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Heatmap">'
    ]
    for index, label in enumerate(column_labels[:columns]):
        parts.append(
            f'<text x="{left + index * cell_w + cell_w / 2:.1f}" y="{top - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>'
        )
    for r, label in enumerate(row_labels):
        y = top + r * cell_h
        parts.append(f'<text x="{left - 6}" y="{y + 16}" text-anchor="end" font-size="11">{escape(label)}</text>')
        for c in range(columns):
            if r >= len(matrix):
                continue
            value = matrix[r][c]
            fill = max_color if hi <= lo else color_scale_fill(value, lo, hi, min_color, max_color)
            parts.append(f'<rect x="{left + c * cell_w:.1f}" y="{y}" width="{cell_w:.1f}" height="{cell_h}" fill="{_svg_attr(fill)}"/>')
            parts.append(
                f'<text x="{left + c * cell_w + cell_w / 2:.1f}" y="{y + 16}" text-anchor="middle" font-size="10"'
                f' fill="{_fill_text_color(fill)}">{value:g}</text>'
            )
    parts.append("</svg>")
    return _svg(parts)


def radar_chart(
    labels: list[str],
    values: list[Any],
    width: int = 400,
    height: int = 400,
    color: str = "#0A2F46",
    levels: int = 4,
) -> str:
    """Radar/spider chart (one series, at least three axes) as inline SVG."""
    color = _svg_attr(color)
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    if len(numbers) < 3:
        raise PayloadError("Radar chart needs at least three axes.", field="labels")
    cx, cy = width / 2, height / 2
    radius = min(width, height) / 2 - 45
    lo, hi = min(0, min(numbers)), max(numbers)
    span = (hi - lo) or 1
    count = len(numbers)

    def point(index: int, scale: float) -> tuple[float, float]:
        angle = -math.pi / 2 + 2 * math.pi * index / count
        return cx + radius * scale * math.cos(angle), cy + radius * scale * math.sin(angle)

    parts = [
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Radar chart">'
    ]
    for level in range(1, levels + 1):
        ring = " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(index, level / levels) for index in range(count)))
        parts.append(f'<polygon points="{ring}" fill="none" stroke="#e5e7eb"/>')
    for index, label in enumerate(labels):
        x, y = point(index, 1.0)
        parts.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="#e5e7eb"/>')
        lx, ly = point(index, 1.12)
        anchor = "middle" if abs(lx - cx) < 5 else ("start" if lx > cx else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" font-size="11">{escape(label)}</text>')
    data = " ".join(f"{x:.1f},{y:.1f}" for x, y in (point(index, (value - lo) / span) for index, value in enumerate(numbers)))
    parts.append(f'<polygon points="{data}" fill="{color}" fill-opacity="0.3" stroke="{color}" stroke-width="2"/>')
    parts.append("</svg>")
    return _svg(parts)


def waterfall_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    color: str = "#1B7A3D",
    negative_color: str = "#B03A3A",
) -> str:
    """Waterfall chart of deltas (running total) as inline SVG."""
    positive = _svg_attr(color)
    negative = _svg_attr(negative_color)
    numbers = _check_series([str(label) for label in labels], values)
    labels = [str(label) for label in labels]
    running = 0.0
    bars: list[tuple[float, float]] = []
    for value in numbers:
        start = running
        running += value
        bars.append((start, running))
    bounds = [value for bar in bars for value in bar] + [0.0]
    lo, hi = min(bounds), max(bounds)
    span = (hi - lo) or 1
    top, bottom, left, right = 22, height - 30, 40, width - 10
    plot_h = bottom - top
    n = len(bars)
    slot = (right - left) / n
    bar_w = min(slot * 0.6, 60)

    def y(value: float) -> float:
        return bottom - (value - lo) / span * plot_h

    parts = [
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Waterfall chart">'
    ]
    previous = None
    for index, (start, end) in enumerate(bars):
        x = left + slot * index + (slot - bar_w) / 2
        top_y, bottom_y = sorted((y(start), y(end)))
        fill = positive if end >= start else negative
        parts.append(f'<rect x="{x:.1f}" y="{top_y:.1f}" width="{bar_w:.1f}" height="{max(bottom_y - top_y, 1):.1f}" fill="{fill}"/>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{top_y - 4:.1f}" text-anchor="middle" font-size="11">{end - start:+g}</text>')
        parts.append(f'<text x="{x + bar_w / 2:.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(labels[index])}</text>')
        if previous is not None:
            parts.append(
                f'<line x1="{previous:.1f}" y1="{y(start):.1f}" x2="{x:.1f}" y2="{y(start):.1f}" stroke="#999" stroke-dasharray="3"/>'
            )
        previous = x + bar_w
    parts.append(f'<line x1="{left}" y1="{y(0):.1f}" x2="{right}" y2="{y(0):.1f}" stroke="#999"/>')
    parts.append("</svg>")
    return _svg(parts)


def _worst_aspect(areas: list[float], total: float, side: float) -> float:
    largest = max(areas)
    smallest = min(areas)
    side2 = side * side
    return max(side2 * largest / (total * total), total * total / (side2 * smallest))


def _squarify(areas: list[float], width: float, height: float) -> list[tuple[float, float, float, float]]:
    rects: list[tuple[float, float, float, float]] = []
    start = 0
    x = y = 0.0
    w, h = width, height
    while start < len(areas) and w > 0 and h > 0:
        short = min(w, h)
        row_end = start
        row_total = 0.0
        while row_end < len(areas):
            if row_end == start:
                row_end = start + 1
                row_total = areas[start]
                continue
            current = _worst_aspect(areas[start:row_end], row_total, short)
            next_total = row_total + areas[row_end]
            candidate = areas[start:row_end] + [areas[row_end]]
            if _worst_aspect(candidate, next_total, short) <= current:
                row_end += 1
                row_total = next_total
            else:
                break
        if w >= h:
            strip = row_total / h
            cursor = y
            for area in areas[start:row_end]:
                tile_h = area / strip
                rects.append((x, cursor, strip, tile_h))
                cursor += tile_h
            x += strip
            w -= strip
        else:
            strip = row_total / w
            cursor = x
            for area in areas[start:row_end]:
                tile_w = area / strip
                rects.append((cursor, y, tile_w, strip))
                cursor += tile_w
            y += strip
            h -= strip
        start = row_end
    return rects


def treemap_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    colors: list[str] | tuple[str, ...] | None = None,
) -> str:
    """Squarified treemap as an inline SVG string (positive values only)."""
    text_labels = [str(label) for label in labels]
    numbers = _check_series(text_labels, values)
    tiles = [(label, value) for label, value in zip(text_labels, numbers, strict=True) if math.isfinite(value) and value > 0]
    total = sum(value for _, value in tiles)
    if total <= 0:
        raise PayloadError("Treemap chart needs a positive total.", field="values")
    tiles.sort(key=lambda item: item[1], reverse=True)
    area = max(width - 2, 1) * max(height - 2, 1)
    scale = area / total
    rects = _squarify([value * scale for _, value in tiles], max(width - 2, 1), max(height - 2, 1))
    raw_colors = [color for color in colors if isinstance(color, str)] if isinstance(colors, (list, tuple)) else []
    palette = [_svg_attr(color) for color in (raw_colors or DEFAULT_COLORS)]
    parts = [_svg_open(width, height, f"Treemap chart: {', '.join(text_labels[:6])}")]
    for index, ((name, value), (rect_x, rect_y, rect_w, rect_h)) in enumerate(zip(tiles, rects, strict=True)):
        gap = 1.0
        tile_x = rect_x + gap
        tile_y = rect_y + gap
        tile_w = max(rect_w - 2 * gap, 0.0)
        tile_h = max(rect_h - 2 * gap, 0.0)
        color = palette[index % len(palette)]
        parts.append(
            f'<rect x="{tile_x:.1f}" y="{tile_y:.1f}" width="{tile_w:.1f}" height="{tile_h:.1f}" fill="{color}">'
            f"<title>{escape(name)}: {value:g}</title></rect>"
        )
        if tile_w >= 28.0 and tile_h >= 16.0:
            cx = rect_x + rect_w / 2
            cy = rect_y + rect_h / 2
            parts.append(f'<text x="{cx:.1f}" y="{cy - 2:.1f}" text-anchor="middle" font-size="11" fill="#fff">{escape(name)}</text>')
        if tile_w >= 28.0 and tile_h >= 30.0:
            cx = rect_x + rect_w / 2
            cy = rect_y + rect_h / 2
            parts.append(f'<text x="{cx:.1f}" y="{cy + 11:.1f}" text-anchor="middle" font-size="10" fill="#fff">{value:g}</text>')
    parts.append("</svg>")
    return _svg(parts)


def funnel_chart(
    labels: list[str],
    values: list[Any],
    width: int = 600,
    height: int = 300,
    colors: list[str] | tuple[str, ...] | None = None,
) -> str:
    """Funnel chart as an inline SVG string (non-negative values, positive total)."""
    text_labels = [str(label) for label in labels]
    numbers = _check_series(text_labels, values)
    if any(not math.isfinite(value) or value < 0 for value in numbers):
        raise PayloadError("Funnel chart values must be non-negative.", field="values")
    total = sum(numbers)
    maximum = max(numbers)
    if total <= 0 or maximum <= 0:
        raise PayloadError("Funnel chart needs a positive value.", field="values")
    raw_colors = [color for color in colors if isinstance(color, str)] if isinstance(colors, (list, tuple)) else []
    palette = [_svg_attr(color) for color in (raw_colors or DEFAULT_COLORS)]
    parts = [_svg_open(width, height, f"Funnel chart: {', '.join(text_labels[:6])}")]
    top = 10.0
    bottom = max(height - 10.0, top + 1.0)
    funnel_h = bottom - top
    label_space = min(max(width * 0.34, 90.0), 220.0)
    funnel_left = 10.0
    funnel_width = max(width - label_space - 20.0, 40.0)
    center = funnel_left + funnel_width / 2.0
    count = len(numbers)
    gap = min(4.0, funnel_h / count / 4.0)
    stage_h = funnel_h / count
    max_width = funnel_width * 0.9
    text_x = funnel_left + funnel_width + 12.0

    def width_for(value: float) -> float:
        return value / maximum * max_width

    for index in range(count):
        y0 = top + index * stage_h
        y1 = y0 + stage_h - gap
        w_top = width_for(numbers[index])
        w_bottom = width_for(numbers[index + 1]) if index + 1 < count else w_top * 0.6
        color = palette[index % len(palette)]
        parts.append(
            f'<polygon points="{center - w_top / 2:.1f},{y0:.1f} {center + w_top / 2:.1f},{y0:.1f} '
            f'{center + w_bottom / 2:.1f},{y1:.1f} {center - w_bottom / 2:.1f},{y1:.1f}" fill="{color}"/>'
        )
        text_y = (y0 + y1) / 2.0 + 4.0
        parts.append(f'<text x="{text_x:.1f}" y="{text_y:.1f}" font-size="12">{escape(text_labels[index])}</text>')
        right_x = max(width - 8.0, text_x + 40.0)
        parts.append(
            f'<text x="{right_x:.1f}" y="{text_y:.1f}" text-anchor="end" font-size="12">'
            f"{numbers[index]:g} ({numbers[index] / total * 100.0:.0f}%)</text>"
        )
    parts.append("</svg>")
    return _svg(parts)


def bullet_chart(
    labels: list[str],
    values: list[Any],
    targets: list[Any],
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
    target_color: str = "#B03A3A",
) -> str:
    """Bullet chart as an inline SVG string (non-negative values and targets)."""
    safe_color = _svg_attr(color)
    safe_target = _svg_attr(target_color)
    text_labels = [str(label) for label in labels]
    numbers = _check_series(text_labels, values)
    if not isinstance(targets, (list, tuple)):
        raise PayloadError("Bullet chart targets must be a list of numbers.", field="targets")
    if len(targets) != len(numbers):
        raise PayloadError(
            f"Bullet chart targets ({len(targets)}) and values ({len(numbers)}) must match in length.",
            field="targets",
        )
    target_numbers: list[float] = []
    for target in targets:
        if isinstance(target, bool):
            raise PayloadError("Bullet chart targets must be numeric", field="targets")
        try:
            number = float(target)
        except (TypeError, ValueError):
            raise PayloadError("Bullet chart targets must be numeric", field="targets") from None
        if not math.isfinite(number) or number < 0:
            raise PayloadError("Bullet chart targets must be non-negative.", field="targets")
        target_numbers.append(number)
    if any(not math.isfinite(value) or value < 0 for value in numbers):
        raise PayloadError("Bullet chart values must be non-negative.", field="values")
    scale = max(max(numbers + target_numbers), 1.0)
    parts = [_svg_open(width, height, f"Bullet chart: {', '.join(text_labels[:6])}")]
    count = len(numbers)
    label_width = min(max(width * 0.26, 80.0), 160.0)
    track_x = label_width
    track_w = max(width - label_width - 10.0, 40.0)
    row_h = height / count
    bands = (("#e8ecf0", 0.60), ("#d3dbe2", 0.85), ("#becad4", 1.0))
    for index in range(count):
        row_y = row_h * index
        bar_h = min(max(row_h * 0.44, 6.0), 26.0)
        band_y = row_y + (row_h - bar_h) / 2.0
        band_start = 0.0
        for fill, fraction in bands:
            band_end = fraction * track_w
            band_w = max(band_end - band_start, 0.0)
            parts.append(f'<rect x="{track_x + band_start:.1f}" y="{band_y:.1f}" width="{band_w:.1f}" height="{bar_h:.1f}" fill="{fill}"/>')
            band_start = band_end
        bar_w = max(numbers[index] / scale * track_w, 0.0)
        parts.append(
            f'<rect x="{track_x:.1f}" y="{band_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{safe_color}">'
            f"<title>{escape(text_labels[index])}: {numbers[index]:g}</title></rect>"
        )
        target_x = track_x + target_numbers[index] / scale * track_w
        parts.append(
            f'<line x1="{target_x:.1f}" y1="{band_y - bar_h * 0.2:.1f}" x2="{target_x:.1f}" '
            f'y2="{band_y + bar_h * 1.2:.1f}" stroke="{safe_target}" stroke-width="3">'
            f"<title>Target: {target_numbers[index]:g}</title></line>"
        )
        text_y = row_y + row_h / 2.0 + 4.0
        parts.append(f'<text x="4" y="{text_y:.1f}" font-size="12">{escape(text_labels[index])}</text>')
    parts.append("</svg>")
    return _svg(parts)


def _box_value(value: Any) -> float:
    if isinstance(value, bool):
        raise PayloadError("Box plot values must be numeric", field="values")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise PayloadError("Box plot values must be numeric", field="values") from None
    if not math.isfinite(number):
        raise PayloadError("Box plot values must be finite.", field="values")
    return number


def _quantile(sorted_values: list[float], fraction: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return sorted_values[lower]
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (position - lower)


def _box_stats(name: str, values: list[float]) -> dict[str, Any]:
    if not values:
        raise PayloadError("Box plot groups need at least one value.", field="values")
    sorted_values = sorted(values)
    q1 = _quantile(sorted_values, 0.25)
    median = _quantile(sorted_values, 0.5)
    q3 = _quantile(sorted_values, 0.75)
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    inside = [value for value in sorted_values if lower_fence <= value <= upper_fence]
    outliers = [value for value in sorted_values if value < lower_fence or value > upper_fence]
    low = min(inside) if inside else sorted_values[0]
    high = max(inside) if inside else sorted_values[-1]
    return {
        "name": name,
        "values": list(values),
        "q1": q1,
        "median": median,
        "q3": q3,
        "low": low,
        "high": high,
        "outliers": outliers,
    }


def box_plot_stats(labels: list[Any] | tuple[Any, ...], values: Any) -> list[dict[str, Any]]:
    """Validate box plot input and return per-box statistics.

    ``values`` is either a flat numeric series (one box) or a list of numeric
    groups (one box each); ``labels`` names the boxes (defaults to ``All`` or
    ``Group N``).
    """
    if not isinstance(values, (list, tuple)):
        raise PayloadError("Box plot values must be a list.", field="values")
    text_labels = [str(label) for label in labels] if isinstance(labels, (list, tuple)) else []
    has_groups = any(isinstance(value, (list, tuple)) for value in values)
    if has_groups and any(not isinstance(value, (list, tuple)) for value in values):
        raise PayloadError("Box plot values must be all numbers or all groups.", field="values")
    if has_groups:
        if text_labels and len(text_labels) != len(values):
            raise PayloadError(
                f"Box plot labels ({len(text_labels)}) and groups ({len(values)}) must match in length.",
                field="labels",
            )
        groups = []
        for index, group in enumerate(values):
            name = text_labels[index] if index < len(text_labels) else f"Group {index + 1}"
            groups.append(_box_stats(name, [_box_value(item) for item in group]))
        return groups
    name = text_labels[0] if text_labels else "All"
    return [_box_stats(name, [_box_value(item) for item in values])]


def box_plot_chart(
    labels: list[Any] | tuple[Any, ...] | None,
    values: Any,
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
    outlier_color: str = "#B03A3A",
) -> str:
    """Box plot (median, quartiles, whiskers and outliers) as inline SVG.

    ``values`` may be a flat numeric series (one box) or a list of numeric
    groups; ``labels`` names the boxes.
    """
    safe_color = _svg_attr(color)
    safe_outlier = _svg_attr(outlier_color)
    groups = box_plot_stats(labels if labels is not None else [], values)
    raw_min = min(value for group in groups for value in group["values"])
    raw_max = max(value for group in groups for value in group["values"])
    pad = 1.0 if abs(raw_max - raw_min) < 1e-12 else (raw_max - raw_min) * 0.05
    lo = raw_min - pad
    hi = raw_max + pad
    label_text = [str(label) for label in labels] if isinstance(labels, (list, tuple)) and labels else [group["name"] for group in groups]
    parts = [_svg_open(width, height, f"Box plot chart: {', '.join(label_text[:6])}")]
    top = 22.0
    bottom = max(height - 32.0, top + 1.0)
    left = 44.0
    right = max(width - 12.0, left + 1.0)
    y_span = hi - lo or 1.0

    def y(value: float) -> float:
        return bottom - (value - lo) / y_span * (bottom - top)

    step = (right - left) / len(groups)
    box_width = min(max(step * 0.5, 8.0), 46.0)
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#999"/>')
    for index, group in enumerate(groups):
        cx = left + step * (index + 0.5)
        half = box_width / 2.0
        y_high = y(group["high"])
        y_q3 = y(group["q3"])
        y_median = y(group["median"])
        y_q1 = y(group["q1"])
        y_low = y(group["low"])
        parts.append(f'<line x1="{cx:.1f}" y1="{y_high:.1f}" x2="{cx:.1f}" y2="{y_q3:.1f}" stroke="{safe_color}" stroke-width="2"/>')
        parts.append(f'<line x1="{cx:.1f}" y1="{y_q1:.1f}" x2="{cx:.1f}" y2="{y_low:.1f}" stroke="{safe_color}" stroke-width="2"/>')
        parts.append(
            f'<line x1="{cx - half * 0.6:.1f}" y1="{y_high:.1f}" x2="{cx + half * 0.6:.1f}" y2="{y_high:.1f}" stroke="{safe_color}" stroke-width="2"/>'
        )
        parts.append(
            f'<line x1="{cx - half * 0.6:.1f}" y1="{y_low:.1f}" x2="{cx + half * 0.6:.1f}" y2="{y_low:.1f}" stroke="{safe_color}" stroke-width="2"/>'
        )
        parts.append(
            f'<rect x="{cx - half:.1f}" y="{y_q3:.1f}" width="{box_width:.1f}" height="{max(y_q1 - y_q3, 1.0):.1f}" fill="{safe_color}">'
            f"<title>{escape(group['name'])}: median {group['median']:g}, Q1 {group['q1']:g}, Q3 {group['q3']:g}</title></rect>"
        )
        parts.append(
            f'<line x1="{cx - half:.1f}" y1="{y_median:.1f}" x2="{cx + half:.1f}" y2="{y_median:.1f}" stroke="#ffffff" stroke-width="2"/>'
        )
        for outlier in group["outliers"]:
            parts.append(f'<circle cx="{cx:.1f}" cy="{y(outlier):.1f}" r="3.5" fill="{safe_outlier}"><title>{outlier:g}</title></circle>')
        parts.append(f'<text x="{cx:.1f}" y="{max(height - 10, 0)}" text-anchor="middle" font-size="11">{escape(group["name"])}</text>')
    parts.append("</svg>")
    return _svg(parts)


def histogram_stats(values: Any, bins: int | None = None) -> list[dict[str, Any]]:
    """Validate histogram input and return ``{low, high, count}`` bins."""
    if not isinstance(values, (list, tuple)):
        raise PayloadError("Histogram values must be a list.", field="values")
    numbers: list[float] = []
    for value in values:
        if isinstance(value, bool):
            raise PayloadError("Histogram values must be numeric", field="values")
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise PayloadError("Histogram values must be numeric", field="values") from None
        if not math.isfinite(number):
            raise PayloadError("Histogram values must be finite.", field="values")
        numbers.append(number)
    if not numbers:
        raise PayloadError("Histogram needs at least one value.", field="values")
    if bins is not None:
        if isinstance(bins, bool) or not isinstance(bins, int) or bins < 1:
            raise PayloadError("Invalid histogram bins (expected a positive integer)", field="bins")
        bin_count = bins
    else:
        bin_count = max(1, math.ceil(math.sqrt(len(numbers))))
    low = min(numbers)
    high = max(numbers)
    if abs(high - low) < 1e-12:
        low -= 0.5
        high += 0.5
    span = high - low
    bin_width = span / bin_count
    counts = [0] * bin_count
    for number in numbers:
        index = math.floor((number - low) / bin_width)
        index = max(0, min(bin_count - 1, index))
        counts[index] += 1
    return [{"low": low + bin_width * index, "high": low + bin_width * (index + 1), "count": count} for index, count in enumerate(counts)]


def histogram_chart(
    values: Any,
    width: int = 600,
    height: int = 300,
    color: str = "#0A2F46",
    bins: int | None = None,
) -> str:
    """Histogram chart as an inline SVG string (``bins`` defaults to ``ceil(sqrt(n))``)."""
    safe_color = _svg_attr(color)
    stats = histogram_stats(values, bins)
    count = len(stats)
    total = sum(item["count"] for item in stats)
    min_value = stats[0]["low"]
    max_value = stats[-1]["high"]
    max_count = max(item["count"] for item in stats)
    parts = [_svg_open(width, height, f"Histogram chart: {total} values, {count} bins")]
    top = 24.0
    bottom = max(height - 32.0, top + 1.0)
    left = 42.0
    right = max(width - 12.0, left + 1.0)
    plot_width = right - left
    plot_height = bottom - top
    slot = plot_width / count
    bar_width = max(slot * 0.9, 1.0)
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#999"/>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#999"/>')
    for index, item in enumerate(stats):
        if item["count"] == 0:
            continue
        bar_h = item["count"] / max_count * plot_height
        x = left + slot * index + (slot - bar_width) / 2.0
        y = bottom - bar_h
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" height="{bar_h:.1f}" fill="{safe_color}">'
            f"<title>{item['low']:g} - {item['high']:g}: {item['count']}</title></rect>"
        )
    parts.append(f'<text x="{left - 4.0:.1f}" y="{top + 4.0:.1f}" font-size="10" fill="#555">{max_count}</text>')
    parts.append(f'<text x="{left:.1f}" y="{max(height - 10, 0)}" text-anchor="middle" font-size="11">{escape(f"{min_value:g}")}</text>')
    parts.append(f'<text x="{right:.1f}" y="{max(height - 10, 0)}" text-anchor="middle" font-size="11">{escape(f"{max_value:g}")}</text>')
    parts.append("</svg>")
    return _svg(parts)


def render_chart(spec: Any) -> str:
    """Render any chart spec to an inline SVG string.

    ``spec`` is a chart spec object such as ``{"kind": "bar", "labels": [...],
    "values": [...]}``; all kinds and options accepted by chart sections are
    supported. Raises ``ValueError`` for a non-object spec or invalid data.
    """
    if not isinstance(spec, dict):
        raise PayloadError("Chart spec must be an object", field="spec")
    return str(build_chart(spec))


def _int_option(spec: dict[str, Any], key: str, *, minimum: int = 1, maximum: int | None = None) -> None:
    """Validate an optional integer chart spec option (width, height, style)."""
    if key not in spec or spec[key] is None:
        return
    value = spec[key]
    if isinstance(value, bool) or not isinstance(value, int):
        raise PayloadError(f"Invalid chart {key} (expected an integer)", field=key)
    if value < minimum:
        if minimum == 1 and maximum is None:
            raise PayloadError(f"Invalid chart {key} (expected a positive integer)", field=key)
        raise PayloadError(f"Invalid chart {key} (expected an integer >= {minimum})", field=key)
    if maximum is not None and value > maximum:
        raise PayloadError(f"Invalid chart {key} (expected an integer between {minimum} and {maximum})", field=key)


def _bool_option(spec: dict[str, Any], key: str) -> None:
    """Validate an optional boolean chart spec option (legend)."""
    if key not in spec or spec[key] is None:
        return
    if not isinstance(spec[key], bool):
        raise PayloadError(f"Invalid chart {key} (expected a boolean)", field=key)


def _text_option(spec: dict[str, Any], key: str) -> None:
    """Validate an optional text chart spec option (for example axis titles)."""
    if key not in spec or spec[key] is None:
        return
    if not isinstance(spec[key], str):
        raise PayloadError(f"Invalid chart {key} (expected a string)", field=key)


def build_chart(spec: dict[str, Any]) -> str:
    """Build a chart SVG from a section spec: ``{kind, labels, values, ...}``."""
    _int_option(spec, "width")
    _int_option(spec, "height")
    _int_option(spec, "style", minimum=1, maximum=48)
    _bool_option(spec, "legend")
    _text_option(spec, "x_title")
    _text_option(spec, "y_title")
    kind = spec.get("kind", "bar")
    if kind == "bar":
        return bar_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
            orientation=spec.get("orientation", "vertical"),
        )
    if kind in ("pie", "donut"):
        return pie_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            colors=spec.get("colors"),
            donut=(kind == "donut"),
        )
    if kind == "line":
        return line_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
        )
    if kind == "area":
        return area_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
        )
    if kind == "scatter":
        x_values = spec.get("x")
        if x_values is not None:
            scatter_xy(spec)
        return scatter_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
            x_values=x_values,
        )
    if kind == "gauge":
        values = spec.get("values", [])
        if not values:
            raise PayloadError("Gauge chart needs a value.", field="values")
        return gauge_chart(
            values[0],
            minimum=spec.get("minimum", 0),
            maximum=spec.get("maximum", 100),
            label=str(spec.get("label", "")),
            width=int(spec.get("width", 300)),
            height=int(spec.get("height", 170)),
            color=spec.get("color", "#0A2F46"),
        )
    if kind == "stacked":
        series = spec.get("series")
        if series is None:
            series = [spec.get("values", [])]
        return stacked_bar_chart(
            spec.get("labels", []),
            series,
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            colors=spec.get("colors"),
        )
    if kind == "heatmap":
        return heatmap_chart(
            spec.get("labels", []),
            spec.get("values", []),
            col_labels=spec.get("col_labels"),
            width=int(spec.get("width", 600)),
            height=spec.get("height"),
            min_color=spec.get("min_color", "#f1f5f9"),
            max_color=spec.get("max_color", "#0A2F46"),
        )
    if kind == "radar":
        return radar_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 400)),
            height=int(spec.get("height", 400)),
            color=spec.get("color", "#0A2F46"),
        )
    if kind == "waterfall":
        return waterfall_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#1B7A3D"),
            negative_color=spec.get("negative_color", "#B03A3A"),
        )
    if kind == "treemap":
        return treemap_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            colors=spec.get("colors"),
        )
    if kind == "funnel":
        return funnel_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            colors=spec.get("colors"),
        )
    if kind == "bullet":
        targets = spec.get("targets")
        if targets is None:
            targets = []
        return bullet_chart(
            spec.get("labels", []),
            spec.get("values", []),
            targets,
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
            target_color=spec.get("target_color", "#B03A3A"),
        )
    if kind in ("boxplot", "box"):
        return box_plot_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
            outlier_color=spec.get("outlier_color", "#B03A3A"),
        )
    if kind == "histogram":
        return histogram_chart(
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
            bins=spec.get("bins"),
        )
    raise PayloadError(
        f"Unknown chart kind: {kind!r} (expected one of bar|line|area|scatter|gauge|stacked|heatmap|radar|waterfall|pie|donut|treemap|funnel|bullet|boxplot|histogram)",
        field="kind",
    )
