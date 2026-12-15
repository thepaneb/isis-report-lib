"""dependency-free SVG charts for the ``chart`` section type."""

import math
from typing import Any
from xml.sax.saxutils import escape

from markupsafe import Markup

DEFAULT_COLORS = ["#0A2F46", "#1B7A3D", "#B8860B", "#8B3A3A", "#4A6FA5", "#6B4A8B"]


def _svg_attr(value: Any) -> str:
    """Escape a value interpolated into a double-quoted SVG attribute."""
    return escape(str(value), {'"': "&quot;"})


def _svg(parts: list[str]) -> Markup:
    """Assemble a pre-built SVG fragment (all interpolations escaped or numeric)."""
    return Markup("".join(parts))  # noqa: S704 - pre-built SVG only (STANDARDS §3.2); nosemgrep: explicit-unescape-with-markup


def _check_series(labels: list[str], values: list[float]) -> list[float]:
    if not labels or not values:
        raise ValueError("Chart needs non-empty labels and values.")
    if len(labels) != len(values):
        raise ValueError(f"Chart labels ({len(labels)}) and values ({len(values)}) must match in length.")
    try:
        return [float(v) for v in values]
    except (TypeError, ValueError):
        raise ValueError("Chart values must be numeric") from None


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
        raise ValueError(f"Unknown bar orientation: {orientation!r} (expected vertical|horizontal)")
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
    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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

    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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
    parts = [f'<svg width="{width}" height="{total_h}" viewBox="0 0 {width} {total_h}" xmlns="http://www.w3.org/2000/svg" role="img">']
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
        raise ValueError(f"Unknown sparkline kind: {kind!r} (expected line|bar)")
    color = _svg_attr(color)
    numbers = _spark_numbers(values)
    if not numbers:
        return ""
    lo, hi = min(numbers), max(numbers)
    span = (hi - lo) or 1.0
    pad = 2.0
    n = len(numbers)
    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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
        raise ValueError("Pie chart needs a positive total.")
    cx, cy, radius = 150, height // 2, min(140, height // 2 - 10)
    legend_x = 320
    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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

    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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
) -> str:
    """Scatter/dot chart with axes as an inline SVG string (labels are x categories)."""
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

    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#999"/>')
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#999"/>')
    for i, (label, value) in enumerate(zip(labels, numbers, strict=True)):
        parts.append(f'<circle cx="{x(i):.1f}" cy="{y(value):.1f}" r="4" fill="{color}"/>')
        parts.append(f'<text x="{x(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11">{escape(label)}</text>')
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
        raise ValueError("Gauge value must be numeric") from None
    lo, hi = float(minimum), float(maximum)
    if hi <= lo:
        raise ValueError("Gauge maximum must be greater than minimum")
    fraction = min(max((number - lo) / (hi - lo), 0.0), 1.0)
    cx, cy = width / 2, height - 20
    radius = min(width / 2 - 20, height - 40)

    def arc(part: float) -> str:
        angle = math.pi * (1 - part)
        end_x = cx + radius * math.cos(angle)
        end_y = cy - radius * math.sin(angle)
        return f"M {cx - radius:.1f},{cy:.1f} A {radius:.1f},{radius:.1f} 0 0,1 {end_x:.1f},{end_y:.1f}"

    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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
        raise ValueError("Stacked chart needs non-empty labels and series.")
    numbers: list[list[float]] = []
    for item in series:
        try:
            values = [float(value) for value in item]
        except (TypeError, ValueError):
            raise ValueError("Chart values must be numeric") from None
        if len(values) != len(labels):
            raise ValueError(f"Chart labels ({len(labels)}) and values ({len(values)}) must match in length.")
        numbers.append(values)
    palette = [_svg_attr(c) for c in (colors or DEFAULT_COLORS)]
    totals = [sum(item[i] for item in numbers) for i in range(len(labels))]
    top, bottom = 22, height - 30
    span = max(totals) if max(totals) > 0 else 1
    slot = width / len(labels)
    bar_w = min(slot * 0.6, 60)
    parts = [f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img">']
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


def build_chart(spec: dict[str, Any]) -> str:
    """Build a chart SVG from a section spec: ``{kind, labels, values, ...}``."""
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
        return scatter_chart(
            spec.get("labels", []),
            spec.get("values", []),
            width=int(spec.get("width", 600)),
            height=int(spec.get("height", 300)),
            color=spec.get("color", "#0A2F46"),
        )
    if kind == "gauge":
        values = spec.get("values", [])
        if not values:
            raise ValueError("Gauge chart needs a value.")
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
    raise ValueError(f"Unknown chart kind: {kind!r} (expected one of bar|line|area|scatter|gauge|stacked|pie|donut)")
