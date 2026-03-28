"""Server-rendered SVG charts for the dark dashboard theme (no JS libraries)."""
from __future__ import annotations

import math
from html import escape

from markupsafe import Markup

TEXT = "#8b98b5"
GRID = "#24304a"
CYAN = "#4fd1c5"
AMBER = "#f6ad55"
SERIES = ["#4fd1c5", "#7f9cf5", "#f6ad55", "#f687b3", "#68d391"]
FONT = 'font-family="Inter, Segoe UI, system-ui, sans-serif"'


def money(v: float) -> str:
    if v is None:
        return "–"
    for div, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(v) >= div:
            return f"${v / div:.1f}{suffix}"
    return f"${v:,.0f}"


def nice_ceiling(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(v))
    return next(step * exp for step in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if v <= step * exp)


def revenue_vs_target(months: list[str], revenue: list[float], target: list[float],
                      width: int = 760, height: int = 260) -> Markup:
    left, right, top, bottom = 56, 16, 16, 30
    w, h = width - left - right, height - top - bottom
    y_max = nice_ceiling(max(max(revenue), max(t for t in target if t == t)) * 1.05)
    n = len(months)
    sx = lambda i: left + w * i / max(n - 1, 1)
    sy = lambda v: top + h - h * v / y_max
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" {FONT} role="img" aria-label="Revenue vs target">',
           '<defs><linearGradient id="rev" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="{CYAN}" stop-opacity=".35"/>'
           f'<stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient></defs>']
    for k in range(5):
        v = y_max * k / 4
        out.append(f'<line x1="{left}" x2="{left + w}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{left - 8}" y="{sy(v) + 4:.1f}" text-anchor="end" font-size="11" fill="{TEXT}">'
                   f'{money(v)}</text>')
    for i, m in enumerate(months):
        if i % 3 == 0 or i == n - 1:
            out.append(f'<text x="{sx(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11" '
                       f'fill="{TEXT}">{escape(m)}</text>')
    line = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(revenue))
    out.append(f'<polygon points="{sx(0):.1f},{sy(0):.1f} {line} {sx(n - 1):.1f},{sy(0):.1f}" fill="url(#rev)"/>')
    out.append(f'<polyline points="{line}" fill="none" stroke="{CYAN}" stroke-width="2.5"/>')
    tline = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(target) if v == v)
    out.append(f'<polyline points="{tline}" fill="none" stroke="{AMBER}" stroke-width="1.8" stroke-dasharray="5 4"/>')
    for i, (r, t) in enumerate(zip(revenue, target)):
        color = CYAN if t != t or r >= t else "#fc8181"
        out.append(f'<circle cx="{sx(i):.1f}" cy="{sy(r):.1f}" r="3.2" fill="{color}">'
                   f'<title>{escape(months[i])}: {money(r)} vs target {money(t)}</title></circle>')
    out.append("</svg>")
    return Markup("".join(out))


def donut(labels: list[str], values: list[float], size: int = 200) -> Markup:
    total = sum(values) or 1.0
    r, cx, cy, stroke = 70, size / 2, size / 2, 26
    circ = 2 * math.pi * r
    out = [f'<svg viewBox="0 0 {size} {size}" class="donut" {FONT} role="img" aria-label="Revenue mix">']
    offset = 0.0
    for i, (label, v) in enumerate(zip(labels, values)):
        frac = v / total
        out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{SERIES[i % len(SERIES)]}" '
                   f'stroke-width="{stroke}" stroke-dasharray="{frac * circ:.2f} {circ:.2f}" '
                   f'stroke-dashoffset="{-offset * circ:.2f}" transform="rotate(-90 {cx} {cy})">'
                   f'<title>{escape(label)}: {frac:.0%}</title></circle>')
        offset += frac
    out.append(f'<text x="{cx}" y="{cy - 2}" text-anchor="middle" font-size="20" fill="#e6ebf5">{money(total)}</text>')
    out.append(f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" font-size="11" fill="{TEXT}">net revenue</text>')
    out.append("</svg>")
    return Markup("".join(out))


def hbars(labels: list[str], values: list[float], fmt=money, width: int = 360, bar_h: int = 26) -> Markup:
    left = 110
    v_max = max(values) if values and max(values) > 0 else 1.0
    height = bar_h * len(labels) + 4
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart hbars" {FONT}>']
    for i, (label, v) in enumerate(zip(labels, values)):
        y = i * bar_h
        bw = (width - left - 70) * v / v_max
        out.append(f'<text x="{left - 10}" y="{y + 17}" text-anchor="end" font-size="12" fill="{TEXT}">'
                   f'{escape(label)}</text>')
        out.append(f'<rect x="{left}" y="{y + 5}" width="{bw:.1f}" height="{bar_h - 10}" rx="3" '
                   f'fill="{SERIES[i % len(SERIES)]}"/>')
        out.append(f'<text x="{left + bw + 8:.1f}" y="{y + 17}" font-size="12" fill="#e6ebf5">{fmt(v)}</text>')
    out.append("</svg>")
    return Markup("".join(out))


def heat_color(value: float | None, metric: str) -> str:
    """Navy at 0 to cyan at the top of the scale (100% customers, 120% revenue)."""
    if value is None or value != value:
        return "transparent"
    top = 1.2 if metric == "revenue_retention" else 1.0
    t = max(0.0, min(value / top, 1.0))
    lo, hi = (27, 37, 57), (79, 209, 197)
    r, g, b = (round(a + (c - a) * t) for a, c in zip(lo, hi))
    return f"rgb({r},{g},{b})"


def curves(series: dict[str, list[float]], width: int = 760, height: int = 240) -> Markup:
    left, right, top, bottom = 44, 110, 12, 28
    w, h = width - left - right, height - top - bottom
    n = max(len(v) for v in series.values())
    sx = lambda i: left + w * i / max(n - 1, 1)
    sy = lambda v: top + h - h * v
    out = [f'<svg viewBox="0 0 {width} {height}" class="chart" {FONT} role="img" aria-label="Retention curves">']
    for k in range(5):
        v = k / 4
        out.append(f'<line x1="{left}" x2="{left + w}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" stroke="{GRID}"/>')
        out.append(f'<text x="{left - 8}" y="{sy(v) + 4:.1f}" text-anchor="end" font-size="11" fill="{TEXT}">{v:.0%}</text>')
    for i in range(n):
        out.append(f'<text x="{sx(i):.1f}" y="{height - 8}" text-anchor="middle" font-size="11" fill="{TEXT}">M{i}</text>')
    labels = []
    for j, (name, values) in enumerate(series.items()):
        color = SERIES[j % len(SERIES)]
        pts = [(sx(i), sy(v)) for i, v in enumerate(values) if v is not None and v == v]
        out.append(f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" '
                   f'stroke="{color}" stroke-width="2.2"/>')
        labels.append([pts[-1][1] + 4, pts[-1][0] + 8, color, f"{name} {values[len(pts) - 1]:.0%}"])
    labels.sort()
    for i in range(1, len(labels)):
        labels[i][0] = max(labels[i][0], labels[i - 1][0] + 14)
    for y, x, color, text in labels:
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="12" fill="{color}">{escape(text)}</text>')
    out.append("</svg>")
    return Markup("".join(out))
