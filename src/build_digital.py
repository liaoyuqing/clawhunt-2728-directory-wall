"""Digital directory screens: 1920x1080 and 1080x1920 paged carousel pages.

Each page is an authored op list in CSS pixels, emitted three ways: a pixel-exact
PDF (1 unit = 1 pt so a page renders to exactly 1920x1080 px), an editable SVG,
and a PNG preview. A shared playlist.json drives the HTML player and the checker.
"""
from __future__ import annotations

import json
import os
import sys

import fitz
from PIL import Image

from content import (BRAND, BRAND_ROMAN, FLOORS, INDUSTRIES, PALETTE, WALL_TITLE,
                     fit_text, load_companies, scheme_orders)
from layout import Line, Rect, Text, dump_layout, emit_pdf_multi, emit_svg, text_width

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIG = os.path.join(ROOT, "digital")
LAYOUT = os.path.join(ROOT, "build", "layout")

MODE = {
    "landscape": {
        "w": 1920, "h": 1080, "bar": 140, "cols": 4, "rows": 5, "per_page": 20,
        "gap": 16, "row_gap": 14, "grid": (64, 206, 1792, 744),
        "single": (30, 26, 23, 20), "wrap": (22, 20, 18),
        "brand_pt": 34, "title_pt": 26, "meta_pt": 17, "index_pt": 14, "legend_pt": 16,
        "label": "横屏 1920 × 1080", "name_w_pad": 40, "name_h_pad": 76, "meta_lines": 1,
        "title_box": (620, None, 900), "pager_box": (None, 300),
    },
    "portrait": {
        "w": 1080, "h": 1920, "bar": 190, "cols": 3, "rows": 5, "per_page": 15,
        "gap": 14, "row_gap": 14, "grid": (48, 262, 984, 1278),
        "single": (32, 28, 24, 21), "wrap": (24, 21, 19),
        "brand_pt": 30, "title_pt": 22, "meta_pt": 18, "index_pt": 15, "legend_pt": 15,
        "label": "竖屏 1080 × 1920", "name_w_pad": 36, "name_h_pad": 150, "meta_lines": 2,
        "title_box": (48, None, 984), "pager_box": (None, 240),
    },
}


def chunks(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


def fit_cell(name, box_w, box_h, single, wrap):
    return fit_text(name, (0.0, 0.0, box_w, box_h), single, wrap, lh=1.26)


def header_ops(ops, spec, page_index, page_total, total, page_count):
    W, bar = spec["w"], spec["bar"]
    portrait = spec["w"] < spec["h"]
    ops.append(Rect(0, 0, W, bar, fill=PALETTE["primary"]))
    if portrait:
        ops += [Text([BRAND], (48, 34, 500, 44), spec["brand_pt"], PALETTE["secondary"], bold=True,
                     tag="brand"),
                Text(["%s · 数字屏" % WALL_TITLE], (48, 96, 760, 40), spec["title_pt"],
                     PALETTE["secondary"], tag="title"),
                Text(["%s · 第 %d / %d 页" % (spec["label"], page_index + 1, page_total)],
                     (48, 142, 760, 30), 17, PALETTE["secondary"], tag="pager")]
    else:
        ops += [Text([BRAND], (64, 46, 480, 50), spec["brand_pt"], PALETTE["secondary"], bold=True,
                     tag="brand"),
                Text(["%s · 数字屏（%s）" % (WALL_TITLE, spec["label"])],
                     (620, 52, 900, 44), spec["title_pt"], PALETTE["secondary"], tag="title"),
                Text(["第 %d / %d 页" % (page_index + 1, page_total)], (W - 364, 56, 300, 36),
                     24, PALETTE["secondary"], align="right", tag="pager")]
    sub_y, sub_h = bar, (56 if portrait else 46)
    ops += [Rect(0, sub_y, W, sub_h, fill=PALETTE["sand"]),
            Text(["共 %d 家会员企业 · 每页上限 %d 家 · 12 秒自动轮播" % (total, spec["per_page"])],
                 (64 if not portrait else 48, sub_y + 13, W * 0.66, 30),
                 19 if not portrait else 17, PALETTE["primary"], tag="rule"),
            Text(["本页 %d 家" % page_count], (W - 320, sub_y + 14, 256, 28), 17,
                 PALETTE["muted"], align="right", tag="pagecount")]


def footer_ops(ops, spec, page_index, page_total, counts):
    W = spec["w"]
    portrait = W < spec["h"]
    gx, gy, gw, gh = spec["grid"]
    top = gy + gh + 16
    ops.append(Line(48 if portrait else 64, top, W - (48 if portrait else 64), top,
                    stroke=PALETTE["line"], lw=1.2))
    per_row = 3 if portrait else 6
    chip_w = 320 if portrait else 236
    for n, ind in enumerate(INDUSTRIES):
        row, col = divmod(n, per_row)
        x = 48 + col * chip_w if portrait else 64 + col * chip_w
        y = top + 16 + row * 44
        ops += [Rect(x, y + 4, 14, 14, fill=ind["color"], radius=3),
                Text(["%s %d" % (ind["label"], counts.get(ind["label"], 0))],
                     (x + 22, y, chip_w - 30, 26), spec["legend_pt"], PALETTE["primary"],
                     tag="legend")]
    dots_y = top + (16 + 2 * 44 + 18 if portrait else 62)
    for k in range(page_total):
        ops.append(Rect(W - (60 if portrait else 64) - (page_total - k) * 22, dots_y, 12, 12,
                        radius=6, fill=PALETTE["accent"] if k == page_index else PALETTE["line"]))
    ops.append(Text(["自动轮播 · 12 s/页 · %s px" % ("1080 × 1920" if portrait else "1920 × 1080")],
                    (48 if portrait else 64, dots_y + 4, W * 0.5, 22), 15, PALETTE["muted"],
                    tag="runmode"))
    if portrait:
        band_y = spec["h"] - 96
        ops += [Rect(0, band_y, W, 96, fill=PALETTE["primary"]),
                Text(["%s · 电子名录" % BRAND], (48, band_y + 22, 560, 30), 20,
                     PALETTE["secondary"], bold=True, tag="brand_foot"),
                Text(["每页 15 家 · 自动轮播"], (48, band_y + 56, 400, 26), 16, PALETTE["muted"]),
                Text([BRAND_ROMAN], (W - 400, band_y + 30, 352, 26), 15, PALETTE["secondary"],
                     align="right", tag="brand_foot_roman")]


def page_ops(mode, companies, page_index, page_total, all_total, counts):
    spec = MODE[mode]
    W, H = spec["w"], spec["h"]
    ops = [Rect(0, 0, W, H, fill=PALETTE["paper"])]
    header_ops(ops, spec, page_index, page_total, all_total, len(companies))
    gx, gy, gw, gh = spec["grid"]
    cols, rows = spec["cols"], spec["rows"]
    cw = (gw - (cols - 1) * spec["gap"]) / cols
    ch = (gh - (rows - 1) * spec["row_gap"]) / rows
    meta_h = spec["meta_lines"] * spec["meta_pt"] * 1.34
    for i, comp in enumerate(companies):
        r, c = divmod(i, cols)
        cx = gx + c * (cw + spec["gap"])
        cy = gy + r * (ch + spec["row_gap"])
        ind = {x["label"]: x for x in INDUSTRIES}[comp["industry"]]["color"]
        ops += [Rect(cx, cy, cw, ch, fill=PALETTE["white"], stroke=PALETTE["line"], lw=1.2,
                     radius=8),
                Rect(cx, cy + 12, 6, ch - 24, fill=ind)]
        name_w = cw - spec["name_w_pad"]
        name_h_cap = ch - spec["name_h_pad"]
        fitted = fit_cell(comp["name"], name_w, name_h_cap, spec["single"], spec["wrap"])
        name_h = fitted["height"]
        group = name_h + 12 + meta_h
        top = cy + max(18.0, (ch - group) / 2.0)
        ops.append(Text(fitted["lines"], (cx + 20, top, name_w, name_h + 2), fitted["size"],
                        PALETTE["ink"], bold=True, tag="name"))
        meta = ["F%02d · %s 区" % (comp["floor"], comp["zone"])]
        if spec["meta_lines"] > 1:
            meta.append(comp["industry"])
        else:
            meta = ["F%02d · %s 区 · %s" % (comp["floor"], comp["zone"], comp["industry"])]
        ops.append(Text(meta, (cx + 20, top + name_h + 10, name_w, meta_h), spec["meta_pt"],
                        PALETTE["muted"], tag="meta"))
        ops.append(Text(["#%03d" % (i + 1 + page_index * spec["per_page"])],
                        (cx + cw - 86, cy + 14, 66, 24), spec["index_pt"], PALETTE["line"],
                        align="right", tag="index"))
    footer_ops(ops, spec, page_index, page_total, counts)
    return ops, W, H, cw, ch


def render_png(pdf_path, png_path, w, h):
    doc = fitz.open(pdf_path)
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False)
    assert (pix.width, pix.height) == (w, h), (pix.width, pix.height)
    pix.save(png_path)
    doc.close()


HTML_PLAYER = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>MEMBER SPACE · digital directory carousel</title>
<style>
  html,body{margin:0;height:100%;background:#0d1017;color:#e8dcc8;
    font-family:"Noto Sans SC",system-ui,sans-serif;overflow:hidden}
  #stage{position:absolute;inset:0 0 56px;display:flex;align-items:center;justify-content:center}
  img{max-width:100%;max-height:100%;box-shadow:0 12px 48px #0008}
  #bar{position:absolute;left:0;right:0;bottom:0;height:56px;padding:0 16px;display:flex;gap:14px;
    align-items:center;font-size:13px;background:#151a24;border-top:1px solid #2a3244}
  button{background:#1f2a44;color:#e8dcc8;border:1px solid #3b4664;border-radius:6px;
    padding:6px 12px;cursor:pointer;font-family:inherit}
  #meta{margin-left:auto;opacity:.85}
</style></head><body>
<div id="stage"><img id="shot" alt="current page"></div>
<div id="bar"><button id="prev">prev</button><button id="next">next</button>
  <button id="toggle">pause</button><button id="switch">landscape / portrait</button>
  <span id="mode"></span><span id="meta"></span></div>
<script>
const q = new URLSearchParams(location.search);
let mode = q.get("mode") === "portrait" ? "portrait" : "landscape";
let data = null, idx = 0, timer = null, playing = true;
const shot = document.getElementById("shot"), meta = document.getElementById("meta");
const modeEl = document.getElementById("mode");
function draw() {
  const p = data.modes[mode];
  shot.src = p.pages[idx].png;
  meta.textContent = p.w + "x" + p.h + " - page " + (idx + 1) + "/" + p.pages.length +
    " - " + p.pages[idx].companies + " companies";
  modeEl.textContent = mode;
}
function step(d) { const p = data.modes[mode]; idx = (idx + d + p.pages.length) % p.pages.length; draw(); }
function play() { clearInterval(timer); if (playing) timer = setInterval(() => step(1), 12000); }
document.getElementById("next").onclick = () => step(1);
document.getElementById("prev").onclick = () => step(-1);
document.getElementById("toggle").onclick = (e) => {
  playing = !playing; e.target.textContent = playing ? "pause" : "play"; play();
};
document.getElementById("switch").onclick = () => {
  mode = mode === "portrait" ? "landscape" : "portrait"; idx = 0; draw();
};
document.addEventListener("keydown", (e) => {
  if (e.key === "ArrowRight") step(1);
  if (e.key === "ArrowLeft") step(-1);
  if (e.key.toLowerCase() === "m") { mode = mode === "portrait" ? "landscape" : "portrait";
    idx = 0; draw(); }
});
fetch("playlist.json").then(r => r.json()).then(d => { data = d; draw(); play(); });
</script></body></html>
"""


def main():
    os.makedirs(DIG, exist_ok=True)
    os.makedirs(LAYOUT, exist_ok=True)
    companies = load_companies()
    by_id = {c["company_id"]: c for c in companies}
    counts = {}
    for c in companies:
        counts[c["industry"]] = counts.get(c["industry"], 0) + 1
    order = scheme_orders(companies)["industry"]
    playlist = {"brand": BRAND, "brand_roman": BRAND_ROMAN, "total": len(companies),
                "duration_seconds": 12, "modes": {}}
    for mode in ("landscape", "portrait"):
        spec = MODE[mode]
        pages = chunks(order, spec["per_page"])
        entries = []
        for n, ids in enumerate(pages):
            rows = [by_id[cid] for cid in ids]
            ops, w, h, cw, ch = page_ops(mode, rows, n, len(pages), len(companies), counts)
            base = "screen-%s-p%02d" % (mode, n + 1)
            pdf = os.path.join(DIG, base + ".pdf")
            emit_pdf_multi([ops], w, h, pdf, 0.0, unit_mm=False)
            emit_svg(ops, w, h, os.path.join(DIG, base + ".svg"), 0.0, unit_mm=False)
            render_png(pdf, os.path.join(DIG, base + ".png"), w, h)
            dump_layout(ops, w, h, 0.0, os.path.join(LAYOUT, base + ".json"),
                        {"mode": mode, "page": n + 1, "cell": [round(cw, 3), round(ch, 3)]})
            entries.append({"page": n + 1, "companies": len(ids), "ids": ids,
                            "pdf": base + ".pdf", "svg": base + ".svg", "png": base + ".png"})
        playlist["modes"][mode] = {"w": spec["w"], "h": spec["h"],
                                   "per_page": spec["per_page"], "label": spec["label"],
                                   "pages": entries}
    with open(os.path.join(DIG, "playlist.json"), "w", encoding="utf-8") as fh:
        json.dump(playlist, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(DIG, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(HTML_PLAYER)
    for mode, item in playlist["modes"].items():
        print("%-9s %4dx%-4d pages=%d per_page=%2d actual=%s" % (
            mode, item["w"], item["h"], len(item["pages"]), item["per_page"],
            sorted({e["companies"] for e in item["pages"]})))


if __name__ == "__main__":
    main()
