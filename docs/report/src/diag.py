"""Small SVG helpers for the report's UML diagrams (draw.io-like look)."""
from __future__ import annotations

import math
from xml.sax.saxutils import escape

FONT = "Arial, Helvetica, sans-serif"
INK = "#2b2b2b"
LINE = "#3a3a3a"
BLUE = "#dae8fc"
BLUE_S = "#6c8ebf"
GREEN = "#d5e8d4"
GREEN_S = "#82b366"
YELLOW = "#fff2cc"
YELLOW_S = "#d6b656"
RED = "#f8cecc"
RED_S = "#b85450"
PURPLE = "#e1d5e7"
PURPLE_S = "#9673a6"
GREY = "#f5f5f5"
GREY_S = "#666666"
WHITE = "#ffffff"


def defs() -> str:
    return f"""<defs>
<marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="11" markerHeight="11" orient="auto-start-reverse" markerUnits="userSpaceOnUse">
  <path d="M1,1 L11,6 L1,11" fill="none" stroke="{LINE}" stroke-width="1.3"/></marker>
<marker id="filled" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="10" markerHeight="10" orient="auto-start-reverse" markerUnits="userSpaceOnUse">
  <path d="M0,1 L11,6 L0,11 z" fill="{LINE}"/></marker>
<marker id="hollow" viewBox="0 0 16 16" refX="15" refY="8" markerWidth="15" markerHeight="15" orient="auto-start-reverse" markerUnits="userSpaceOnUse">
  <path d="M1,1 L15,8 L1,15 z" fill="#fff" stroke="{LINE}" stroke-width="1.2"/></marker>
<marker id="diamond" viewBox="0 0 20 12" refX="19" refY="6" markerWidth="19" markerHeight="12" orient="auto-start-reverse" markerUnits="userSpaceOnUse">
  <path d="M1,6 L10,1 L19,6 L10,11 z" fill="{LINE}" stroke="{LINE}" stroke-width="1"/></marker>
<marker id="odiamond" viewBox="0 0 20 12" refX="19" refY="6" markerWidth="19" markerHeight="12" orient="auto-start-reverse" markerUnits="userSpaceOnUse">
  <path d="M1,6 L10,1 L19,6 L10,11 z" fill="#fff" stroke="{LINE}" stroke-width="1"/></marker>
</defs>"""


def svg(w: int, h: int, body: list[str]) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="{FONT}" font-size="13" fill="{INK}">' + defs()
            + f'<rect width="{w}" height="{h}" fill="#ffffff"/>' + "".join(body) + "</svg>")


def text(x: float, y: float, s: str, size: float = 13, anchor: str = "middle", weight: str = "normal",
         style: str = "normal", fill: str = INK, line_h: float | None = None) -> str:
    """Multi-line text; lines split on '\n'. y is the centre of the block for anchor middle."""
    lines = s.split("\n")
    lh = line_h or size * 1.25
    y0 = y - (len(lines) - 1) * lh / 2 + size * 0.35
    out = []
    for i, ln in enumerate(lines):
        out.append(f'<text x="{x:.1f}" y="{y0 + i * lh:.1f}" text-anchor="{anchor}" font-size="{size}" '
                   f'font-weight="{weight}" font-style="{style}" fill="{fill}">{escape(ln)}</text>')
    return "".join(out)


def ltext(x: float, y: float, s: str, size: float = 12, weight: str = "normal", style: str = "normal",
          fill: str = INK, line_h: float | None = None) -> str:
    """Left-aligned text; y is the baseline of the first line."""
    lh = line_h or size * 1.3
    return "".join(
        f'<text x="{x:.1f}" y="{y + i * lh:.1f}" font-size="{size}" font-weight="{weight}" '
        f'font-style="{style}" fill="{fill}">{escape(ln)}</text>' for i, ln in enumerate(s.split("\n")))


def rect(x, y, w, h, fill=WHITE, stroke=LINE, rx=0, sw=1.2, dash=None) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}"{d}/>')


def box(x, y, w, h, label, fill=WHITE, stroke=LINE, rx=0, size=13, weight="normal", sw=1.2) -> str:
    return rect(x, y, w, h, fill, stroke, rx, sw) + text(x + w / 2, y + h / 2, label, size, weight=weight)


def ellipse(cx, cy, w, h, label, fill=WHITE, stroke=LINE, size=12.5) -> str:
    return (f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="{h / 2}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            + text(cx, cy, label, size))


def line(points, marker_end=None, marker_start=None, dash=None, sw=1.2, color=LINE) -> str:
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    m = ""
    if marker_end:
        m += f' marker-end="url(#{marker_end})"'
    if marker_start:
        m += f' marker-start="url(#{marker_start})"'
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{sw}"{d}{m}/>'


def label_on(x, y, s, size=11.5, style="normal", bg=True, anchor="middle", weight="normal") -> str:
    """Small label with a white backing so it sits cleanly over lines."""
    lines = s.split("\n")
    w = max(len(l) for l in lines) * size * 0.54 + 8
    h = len(lines) * size * 1.25 + 4
    if anchor == "middle":
        bx = x - w / 2
    elif anchor == "start":
        bx = x - 3
    else:
        bx = x - w + 3
    back = f'<rect x="{bx:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" fill="#ffffff"/>' if bg else ""
    return back + text(x, y, s, size, anchor=anchor, style=style, weight=weight)


def actor(cx, top, name, size=13) -> str:
    """Stick figure; top is the top of the head. Total figure height ~70."""
    r = 9
    hy = top + r
    body = [
        f'<circle cx="{cx}" cy="{hy}" r="{r}" fill="#fff" stroke="{LINE}" stroke-width="1.4"/>',
        line([(cx, hy + r), (cx, hy + r + 26)], sw=1.4),
        line([(cx - 16, hy + r + 9), (cx + 16, hy + r + 9)], sw=1.4),
        line([(cx - 13, hy + r + 46), (cx, hy + r + 26), (cx + 13, hy + r + 46)], sw=1.4),
    ]
    return "".join(body) + text(cx, hy + r + 62, name, size)


def ellipse_edge(cx, cy, w, h, tx, ty):
    """Point on the ellipse border in the direction of (tx, ty)."""
    a, b = w / 2, h / 2
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
    return cx + dx * t, cy + dy * t


def package(x, y, w, h, name, fill="#ffffff", stroke=LINE, tab_w=None, size=12.5, stereotype=None) -> str:
    tw = tab_w or (len(name) * size * 0.58 + 20)
    th = 22
    parts = [f'<path d="M{x},{y + th} L{x},{y} L{x + tw},{y} L{x + tw},{y + th}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>',
             rect(x, y + th, w, h - th, fill, stroke)]
    parts.append(text(x + tw / 2, y + th / 2 + 1, name, size, weight="bold"))
    return "".join(parts)


def component(x, y, w, h, name, fill=WHITE, stroke=LINE, size=12.5, stereo="«component»", sub=None) -> str:
    """UML component: box with the small component icon in the top-right corner."""
    out = [rect(x, y, w, h, fill, stroke)]
    ix, iy = x + w - 22, y + 7
    out.append(rect(ix, iy, 14, 17, fill, stroke, sw=1))
    out.append(rect(ix - 4, iy + 3, 8, 4, fill, stroke, sw=1))
    out.append(rect(ix - 4, iy + 10, 8, 4, fill, stroke, sw=1))
    if sub:
        out.append(text(x + w / 2, y + 17, stereo, 10.5, style="italic", fill="#444"))
        out.append(text(x + w / 2, y + 33, name, size, weight="bold"))
        out.append(text(x + w / 2, y + 33 + (h - 33) / 2 + 2, sub, 11, fill="#333"))
    else:
        out.append(text(x + w / 2, y + h / 2 - 7, stereo, 10.5, style="italic", fill="#444"))
        out.append(text(x + w / 2, y + h / 2 + 9, name, size, weight="bold"))
    return "".join(out)


def cylinder(x, y, w, h, label, fill=WHITE, stroke=LINE, size=12) -> str:
    ry = 8
    return (f'<path d="M{x},{y + ry} L{x},{y + h - ry} A{w / 2},{ry} 0 0 0 {x + w},{y + h - ry} L{x + w},{y + ry}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            f'<ellipse cx="{x + w / 2}" cy="{y + ry}" rx="{w / 2}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            + text(x + w / 2, y + h / 2 + 5, label, size))


def uml_class(x, y, w, name, attrs, ops=(), stereo=None, fill=WHITE, stroke=LINE, size=12, abstract=False):
    """Returns (svg, height)."""
    lh = 16
    head = 26 if not stereo else 40
    ah = max(1, len(attrs)) * lh + 10
    oh = (max(1, len(ops)) * lh + 10) if ops is not None else 0
    h = head + ah + oh
    out = [rect(x, y, w, h, fill, stroke)]
    if stereo:
        out.append(text(x + w / 2, y + 14, stereo, 10.5, style="italic"))
        out.append(text(x + w / 2, y + 30, name, 13, weight="bold", style="italic" if abstract else "normal"))
    else:
        out.append(text(x + w / 2, y + 14, name, 13, weight="bold", style="italic" if abstract else "normal"))
    out.append(line([(x, y + head), (x + w, y + head)], sw=1))
    for i, a in enumerate(attrs):
        out.append(ltext(x + 7, y + head + 16 + i * lh, a, size, line_h=lh))
    if ops is not None:
        out.append(line([(x, y + head + ah), (x + w, y + head + ah)], sw=1))
        for i, o in enumerate(ops):
            out.append(ltext(x + 7, y + head + ah + 16 + i * lh, o, size, line_h=lh))
    return "".join(out), h


def note(x, y, w, h, s, size=11.5) -> str:
    f = 12
    return (f'<path d="M{x},{y} L{x + w - f},{y} L{x + w},{y + f} L{x + w},{y + h} L{x},{y + h} z" fill="#fffde7" stroke="{LINE}" stroke-width="1"/>'
            f'<path d="M{x + w - f},{y} L{x + w - f},{y + f} L{x + w},{y + f}" fill="none" stroke="{LINE}" stroke-width="1"/>'
            + ltext(x + 8, y + 17, s, size))


def diamond(cx, cy, w, h, label="", fill=WHITE, size=11.5) -> str:
    pts = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
    return f'<polygon points="{pts}" fill="{fill}" stroke="{LINE}" stroke-width="1.2"/>' + (text(cx, cy, label, size) if label else "")


def action(cx, cy, w, h, label, fill=WHITE, size=12) -> str:
    return rect(cx - w / 2, cy - h / 2, w, h, fill, LINE, rx=12) + text(cx, cy, label, size)


def start_node(cx, cy, r=10) -> str:
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{LINE}"/>'


def end_node(cx, cy, r=11) -> str:
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" stroke="{LINE}" stroke-width="1.4"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r - 4}" fill="{LINE}"/>')


def frame(x, y, w, h, kind, guard=None, size=12) -> str:
    """Sequence-diagram combined fragment (alt/opt/loop)."""
    tw = len(kind) * 8 + 22
    out = [rect(x, y, w, h, "none", LINE, sw=1.1),
           f'<path d="M{x},{y + 20} L{x + tw - 8},{y + 20} L{x + tw},{y + 12} L{x + tw},{y}" fill="#fff" stroke="{LINE}" stroke-width="1.1"/>',
           text(x + (tw - 4) / 2, y + 10, kind, size, weight="bold")]
    if guard:
        out.append(label_on(x + tw + 8, y + 12, guard, 11.5, style="italic", anchor="start"))
    return "".join(out)


def operand(x, y, w, guard, size=11.5) -> str:
    """The dashed divider between two operands of an alt fragment."""
    return (line([(x, y), (x + w, y)], dash="5 4", sw=1)
            + label_on(x + 12, y + 14, guard, size, style="italic", anchor="start"))
