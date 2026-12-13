"""Drawing primitives shared by the print (mm) and screen (px) builds.

All geometry is authored top-left origin, y downwards, in page units: millimetres
for print artefacts and CSS pixels for the digital screens. Two emitters render the
same operation list: ReportLab/PDF (DeviceCMYK, TrimBox/MediaBox for bleed) and SVG
(editable source). Text measurement always goes through the same Noto Sans SC TTF
that is embedded in the PDF, so screen previews, PDF spans and the checker agree.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from PIL import ImageFont
from reportlab.lib.colors import CMYKColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

MM_PER_PT = 25.4 / 72.0
PT_PER_MM = 72.0 / 25.4
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")
FONT_FILES = {"regular": "NotoSansSC-Regular.ttf", "bold": "NotoSansSC-Bold.ttf"}
FONT_NAMES = {"regular": "NotoSansSC", "bold": "NotoSansSC-Bold"}
ASCENT = 0.88  # cap+ascender fraction of the em box for Noto Sans SC
DEFAULT_LH = 1.32

_registered = False


def register_pdf_fonts() -> None:
    global _registered
    if _registered:
        return
    for key, filename in FONT_FILES.items():
        pdfmetrics.registerFont(TTFont(FONT_NAMES[key], os.path.join(FONT_DIR, filename)))
    _registered = True


_pil_fonts = {}


def pil_font(bold: bool = False, size: int = 1000):
    key = (bold, size)
    if key not in _pil_fonts:
        _pil_fonts[key] = ImageFont.truetype(os.path.join(FONT_DIR, FONT_FILES["bold" if bold else "regular"]), size)
    return _pil_fonts[key]


def text_width(text: str, size: float, bold: bool = False) -> float:
    """Advance width of `text` at `size` page units, in page units."""
    if not text:
        return 0.0
    return pil_font(bold).getlength(text) * float(size) / 1000.0


def font_charset(bold: bool = False) -> set:
    """Codepoints covered by the shipped subset font (used for tofu checks)."""
    from fontTools.ttLib import TTFont as FTFont

    font = FTFont(os.path.join(FONT_DIR, FONT_FILES["bold" if bold else "regular"]))
    chars = set()
    for table in font["cmap"].tables:
        chars |= set(table.cmap.keys())
    return chars


@dataclass(frozen=True)
class Color:
    name: str
    hex: str
    cmyk: Tuple[float, float, float, float]

    def rgb(self) -> Tuple[int, int, int]:
        h = self.hex.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float
    fill: Optional[Color] = None
    stroke: Optional[Color] = None
    lw: float = 0.3
    dash: Optional[Tuple[float, float]] = None
    radius: float = 0.0
    tag: str = ""


@dataclass
class Line:
    x1: float
    y1: float
    x2: float
    y2: float
    stroke: Color = None  # type: ignore[assignment]
    lw: float = 0.3
    dash: Optional[Tuple[float, float]] = None


@dataclass
class Text:
    lines: List[str]
    box: Tuple[float, float, float, float]
    size: float
    color: Color
    bold: bool = False
    align: str = "left"
    valign: str = "top"
    lh: float = DEFAULT_LH
    tag: str = ""

    @property
    def text(self) -> str:
        return "".join(self.lines)


def text_block(block: str, box, size, color, **kw) -> Text:
    return Text(block.split("\n"), box, size, color, **kw)


def _block_offset(t: Text) -> float:
    block_h = len(t.lines) * t.size * t.lh
    if t.valign == "middle":
        return (t.box[3] - block_h) / 2.0
    if t.valign == "bottom":
        return t.box[3] - block_h
    return 0.0


def _line_x(t: Text, line: str) -> float:
    w = text_width(line, t.size, t.bold)
    if t.align == "center":
        return t.box[0] + (t.box[2] - w) / 2.0
    if t.align == "right":
        return t.box[0] + t.box[2] - w
    return t.box[0]


def _baselines(t: Text) -> List[Tuple[str, float, float]]:
    """(line, x, baseline_y_in_page_units) for each line, top-left origin."""
    out = []
    top = t.box[1] + _block_offset(t)
    for i, line in enumerate(t.lines):
        baseline = top + i * t.size * t.lh + t.size * ASCENT
        out.append((line, _line_x(t, line), baseline))
    return out


def _draw_ops(c, ops, w, h, bleed, scale, unit_mm):
    page_h = (h + 2 * bleed) * scale

    def px(x):
        return (x + bleed) * scale

    def py(y):
        return page_h - (y + bleed) * scale

    def set_fill(col):
        if col is not None:
            c.setFillColor(CMYKColor(*col.cmyk))

    def set_stroke(col):
        if col is not None:
            c.setStrokeColor(CMYKColor(*col.cmyk))

    for op in ops:
        if isinstance(op, Rect):
            if op.fill is not None:
                set_fill(op.fill)
            if op.stroke is not None:
                set_stroke(op.stroke)
            c.setLineWidth(op.lw * scale)
            c.setDash([d * scale for d in op.dash] if op.dash else [])
            x0, y0 = px(op.x), py(op.y + op.h)
            ww, hh = op.w * scale, op.h * scale
            if op.radius:
                c.roundRect(x0, y0, ww, hh, op.radius * scale,
                            stroke=1 if op.stroke is not None else 0,
                            fill=1 if op.fill is not None else 0)
            else:
                c.rect(x0, y0, ww, hh, stroke=1 if op.stroke is not None else 0,
                       fill=1 if op.fill is not None else 0)
        elif isinstance(op, Line):
            set_stroke(op.stroke)
            c.setLineWidth(op.lw * scale)
            c.setDash([d * scale for d in op.dash] if op.dash else [])
            c.line(px(op.x1), py(op.y1), px(op.x2), py(op.y2))
        elif isinstance(op, Text):
            set_fill(op.color)
            c.setFont(FONT_NAMES["bold" if op.bold else "regular"], op.size * scale)
            for line, x, baseline in _baselines(op):
                c.drawString(px(x), py(baseline), line)
        else:  # pragma: no cover
            raise TypeError(type(op))


def emit_pdf(ops: Sequence, w: float, h: float, path: str, bleed: float = 0.0,
             unit_mm: bool = True) -> None:
    """Render ops to a one-page PDF; page = w x h (mm when unit_mm) plus bleed."""
    emit_pdf_multi([ops], w, h, path, bleed, unit_mm)


def emit_pdf_multi(pages: Sequence[Sequence], w: float, h: float, path: str,
                   bleed: float = 0.0, unit_mm: bool = True) -> None:
    """Render a page list; every page carries TrimBox=BleedBox geometry."""
    register_pdf_fonts()
    scale = PT_PER_MM if unit_mm else 1.0
    page_w = (w + 2 * bleed) * scale
    page_h = (h + 2 * bleed) * scale
    c = canvas.Canvas(path, pagesize=(page_w, page_h))
    for ops in pages:
        if bleed:
            b = bleed * scale
            c.setTrimBox((b, b, page_w - b, page_h - b))
            c.setBleedBox((0, 0, page_w, page_h))
            c.setArtBox((b, b, page_w - b, page_h - b))
        _draw_ops(c, ops, w, h, bleed, scale, unit_mm)
        c.showPage()
    c.save()


def emit_svg(ops: Sequence, w: float, h: float, path: str, bleed: float = 0.0,
             unit_mm: bool = True) -> None:
    """Render the same ops to an editable SVG; print SVGs carry mm units."""
    unit = "mm" if unit_mm else "px"
    full_w, full_h = w + 2 * bleed, h + 2 * bleed
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{full_w:g}{unit}" height="{full_h:g}{unit}" '
        f'viewBox="0 0 {full_w:g} {full_h:g}">',
        f'<g transform="translate({bleed:g} {bleed:g})" font-family="Noto Sans SC, Source Han Sans SC, sans-serif">',
    ]
    for op in ops:
        if isinstance(op, Rect):
            attrs = [f'x="{op.x:g}"', f'y="{op.y:g}"', f'width="{op.w:g}"', f'height="{op.h:g}"']
            if op.radius:
                attrs.append(f'rx="{op.radius:g}"')
            attrs.append(f'fill="{op.fill.hex if op.fill is not None else "none"}"')
            if op.stroke is not None:
                attrs.append(f'stroke="{op.stroke.hex}" stroke-width="{op.lw:g}"')
                if op.dash:
                    attrs.append('stroke-dasharray="%g %g"' % op.dash)
            parts.append("<rect %s/>" % " ".join(attrs))
        elif isinstance(op, Line):
            dash = ' stroke-dasharray="%g %g"' % op.dash if op.dash else ""
            parts.append(f'<line x1="{op.x1:g}" y1="{op.y1:g}" x2="{op.x2:g}" y2="{op.y2:g}" '
                         f'stroke="{op.stroke.hex}" stroke-width="{op.lw:g}"{dash}/>')
        elif isinstance(op, Text):
            for line, x, baseline in _baselines(op):
                escaped = (line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
                extra = ' font-weight="700"' if op.bold else ""
                parts.append(f'<text x="{x:g}" y="{baseline:g}" font-size="{op.size:g}" '
                             f'fill="{op.color.hex}"{extra} xml:space="preserve">{escaped}</text>')
    parts.append("</g></svg>")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts) + "\n")


def fit_ops(ops: Sequence, min_scale: float = 0.55) -> List[Tuple[str, float, float]]:
    """Last-resort 'shrink type' guard: reduce any text that is wider than its box.

    The plates follow the authored 18/16/14 pt + two-line rule; every other label is
    shrunk here (never below 55% of its authored size) so no string can escape its
    container. Returns the list of (text, authored size, final size) that were shrunk.
    """
    shrunk = []
    for op in ops:
        if not isinstance(op, Text) or not op.lines:
            continue
        limit = op.box[2]
        widest = max(text_width(line, op.size, op.bold) for line in op.lines)
        if widest <= limit or limit <= 0:
            continue
        target = max(op.size * limit / widest * 0.985, op.size * min_scale)
        if target < op.size:
            shrunk.append((op.text[:24], round(op.size, 3), round(target, 3)))
            op.size = round(target, 3)
    return shrunk


def dump_layout(ops: Sequence, w: float, h: float, bleed: float, path: str, meta: dict = None) -> None:
    """Persist the authored layout: every text with its container box (checker input)."""
    texts = []
    for op in ops:
        if isinstance(op, Text):
            texts.append({
                "lines": op.lines,
                "text": op.text,
                "box": [round(v, 4) for v in op.box],
                "size": round(op.size, 4),
                "bold": op.bold,
                "align": op.align,
                "valign": op.valign,
                "color": op.color.hex,
                "tag": op.tag,
            })
    doc = {"w": w, "h": h, "bleed": bleed, "texts": texts, "meta": meta or {}}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
