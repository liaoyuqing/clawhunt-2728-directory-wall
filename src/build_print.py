"""Build every print artefact: floor boards, name-plate wall, plate artwork, guide.

All sheets are 1:1 (millimetres), DeviceCMYK, 3 mm bleed with TrimBox = design size.
Each sheet also emits an editable SVG and a layout JSON (text + container box) that
tools/check.py re-measures with the same typeface.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from content import (BRAND, BRAND_ROMAN, FLOORS, GRID_COLS, GRID_H, GRID_ROWS, GRID_ROWS_ACTIVE,
                     GRID_W, INDUSTRIES, INDUSTRY_BY_LABEL, META_BOX, NAME_BOX, PALETTE,
                     PITCH_X, PITCH_Y, PLATE_H, PLATE_W, WALL_H, WALL_TITLE, WALL_W, ZONES,
                     fit_plate_name, fit_text, group_runs, load_companies, scheme_orders)

# Board listing keeps its own (larger) type ramp than the 200 x 60 mm plates.
BOARD_FIT = {"standing": ([8.8, 8.2, 7.6], [7.6, 7.0, 6.4], 196.0, 28.0),
             "wall": ([8.6, 8.0, 7.4], [7.4, 6.8, 6.2], 330.0, 26.0)}


def fitted_name(name, kind):
    single, wrap, box_w, box_h = BOARD_FIT[kind]
    return fit_text(name, (0.0, 0.0, box_w, box_h), single, wrap)
from layout import (Line, Rect, Text, dump_layout, emit_pdf, emit_pdf_multi, emit_svg, fit_ops,
                    text_width)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEED = 3.0

SCHEMES = [
    ("floor", "按楼层排列", "排序键：楼层 → 区域 → 名称"),
    ("industry", "按行业排列", "排序键：行业 → 楼层 → 区域 → 名称"),
    ("alpha", "按首字母排列", "排序键：拼音首字母 → 全拼 → 名称"),
]

ZONE_FUNCS = [
    [("A", "会员会客厅", "接待 · 洽谈 · 茶歇"), ("B", "共享办公区", "工位 · 会议室 · 打印"),
     ("C", "展示与路演区", "展陈 · 路演 · 活动")],
    [("A", "研发与实验区", "实验台 · 样品间"), ("B", "产品展示区", "样机 · 体验 · 洽谈"),
     ("C", "共享会议区", "路演厅 · 视频会议")],
    [("A", "设计与创意区", "工作坊 · 材料库"), ("B", "会员服务台", "咨询 · 入驻 · 缴费"),
     ("C", "小型洽谈间", "预约制 · 4 间")],
    [("A", "产业对接区", "商机 · 资源 · 对接"), ("B", "共享办公区", "工位 · 会议室 · 打印"),
     ("C", "培训与沙龙区", "课程 · 沙龙 · 直播")],
    [("A", "品牌与传媒区", "拍摄 · 直播 · 后期"), ("B", "会员会客厅", "接待 · 洽谈 · 茶歇"),
     ("C", "共享会议区", "路演厅 · 视频会议")],
    [("A", "管理办公区", "运营 · 财务 · 人事"), ("B", "综合服务区", "法务 · 财税 · 政策"),
     ("C", "多功能厅", "发布 · 年会 · 路演")],
]


def zone_funcs(floor: int):
    return ZONE_FUNCS[(floor - FLOORS[0]) % len(ZONE_FUNCS)]


def industry_of(label: str):
    return INDUSTRY_BY_LABEL[label]


# ---------------------------------------------------------------- plate unit
def plate_ops(c, x, y, idx=None, name_size=None, show_frame=True):
    """One plug-in name plate, 200 x 60 mm, drawn at (x, y)."""
    ind = industry_of(c["industry"])
    fit = fit_plate_name(c["name"])
    size = name_size or fit["size"]
    lines = fit["lines"]
    ops = [
        Rect(x, y, PLATE_W, PLATE_H, fill=PALETTE["sand"]),
        Rect(x, y, 6.0, PLATE_H, fill=ind["color"]),
        Text(lines, (x + NAME_BOX[0], y + NAME_BOX[1], NAME_BOX[2], NAME_BOX[3]), size,
             PALETTE["primary"], bold=True, valign="middle", tag="name"),
        Text(["F%02d · %s 区" % (c["floor"], c["zone"])],
             (x + 104, y + 13, 88, 16), 9.0, PALETTE["primary"], bold=True,
             align="right", tag="meta"),
        Text([c["industry"]], (x + 104, y + 32, 88, 13), 7.2, PALETTE["muted"],
             align="right", tag="industry"),
    ]
    if idx is not None:
        ops.append(Text([idx], (x + 176, y + 4, 20, 9), 5.4, PALETTE["muted"], align="right",
                        tag="index"))
    if show_frame:
        ops.append(Rect(x, y, PLATE_W, PLATE_H, stroke=PALETTE["line"], lw=0.25))
    return ops


def plate_art(company, idx="037"):
    """Bleed-ready artwork for a single plate (page 200 x 60 + 3 mm)."""
    ind = industry_of(company["industry"])
    fit = fit_plate_name(company["name"])
    ops = [Rect(-BLEED, -BLEED, PLATE_W + 2 * BLEED, PLATE_H + 2 * BLEED, fill=PALETTE["sand"]),
           Rect(-BLEED, -BLEED, 6.0 + BLEED, PLATE_H + 2 * BLEED, fill=ind["color"]),
           Text(fit["lines"], NAME_BOX, fit["size"], PALETTE["primary"], bold=True,
                valign="middle", tag="name"),
           Text(["F%02d · %s 区" % (company["floor"], company["zone"])],
                (104, 13, 88, 16), 9.0, PALETTE["primary"], bold=True, align="right", tag="meta"),
           Text([company["industry"]], (104, 32, 88, 13), 7.2, PALETTE["muted"], align="right"),
           Text([idx], (176, 4, 20, 9), 5.4, PALETTE["muted"], align="right"),
           Rect(0, 0, PLATE_W, PLATE_H, stroke=PALETTE["line"], lw=0.25),
           Rect(PLATE_W / 2 - 6, 0, 12, 1.6, fill=PALETTE["primary"])]  # top notch / grip
    return ops


def legend_row(ops, x, y, w, size=10.0, label_color=None, with_count=None):
    """Six industry swatches in one row; returns the x cursor."""
    label_color = label_color or PALETTE["primary"]
    cursor = x
    for ind in INDUSTRIES:
        ops.append(Rect(cursor, y, 7, 7, fill=ind["color"]))
        label = ind["label"]
        if with_count is not None:
            label = "%s %d" % (label, with_count.get(ind["label"], 0))
        ops.append(Text([label], (cursor + 10, y - 2.2, 52, 12), size, label_color))
        cursor += 10 + 52 + 8
    return cursor


# ---------------------------------------------------------------- boards
def standing_board(floor, comps):
    """Floor index board, standing, 600 x 1800 mm."""
    W, H = 600.0, 1800.0
    ops = [Rect(-BLEED, -BLEED, W + 2 * BLEED, H + 2 * BLEED, fill=PALETTE["secondary"]),
           Rect(0, 0, W, 210, fill=PALETTE["primary"]),
           Text([BRAND], (50, 58, 330, 44), 26, PALETTE["secondary"], bold=True),
           Text([BRAND_ROMAN], (50, 108, 330, 18), 8.2, PALETTE["secondary"]),
           Text(["FLOOR DIRECTORY"], (50, 136, 330, 26), 10.5, PALETTE["secondary"]),
           Text(["楼层索引"], (350, 120, 200, 50), 17, PALETTE["secondary"], align="right"),
           Rect(50, 240, 4, 190, fill=PALETTE["accent"]),
           Text(["FLOOR"], (72, 236, 300, 26), 13, PALETTE["muted"]),
           Text(["%02d" % floor], (66, 262, 330, 190), 132, PALETTE["primary"], bold=True),
           Text(["层"], (300, 330, 80, 60), 30, PALETTE["primary"], bold=True),
           Text(["本层会员 %d 家 · 上限 20 家" % len(comps)], (66, 452, 480, 26), 11.5,
                PALETTE["muted"]),
           ]
    # functional zones
    ops.append(Text(["功能区"], (50, 500, 300, 24), 11, PALETTE["muted"]))
    zy = 532
    for code, title, desc in zone_funcs(floor):
        ops += [Rect(50, zy, 30, 30, fill=PALETTE["primary"]),
                Text([code], (50, zy + 2, 30, 26), 14, PALETTE["secondary"], bold=True, align="center",
                     valign="middle"),
                Text([title], (92, zy + 1, 300, 22), 15, PALETTE["primary"], bold=True),
                Text([desc], (92, zy + 24, 420, 18), 9.5, PALETTE["muted"])]
        zy += 56
    # member list, two columns
    ops += [Rect(50, 730, W - 100, 0.4, fill=PALETTE["line"]),
            Text(["会员企业"], (50, 744, 300, 24), 11, PALETTE["muted"]),
            Text(["编号 · 名称", ], (330, 744, 220, 24), 9, PALETTE["muted"], align="right")]
    row_h = 58.0
    col_x = (50.0, 322.0)
    top = 780.0
    for i, c in enumerate(comps):
        col, row = divmod(i, 9)
        x = col_x[col]
        y = top + row * row_h
        ind = industry_of(c["industry"])
        fit = fitted_name(c["name"], "standing")
        ops += [Rect(x, y + 6, 4.5, 30, fill=ind["color"]),
                Text(fit["lines"], (x + 12, y + 3, 196, fit["height"] + 3), fit["size"],
                     PALETTE["primary"], bold=True, tag="name"),
                Text(["F%02d · %s 区 · %s" % (c["floor"], c["zone"], c["industry"])],
                     (x + 12, y + 38, 240, 16), 8.2, PALETTE["muted"], tag="meta")]
    # industry composition of this floor (fills the lower panel with data)
    comp_counts = {}
    for c in comps:
        comp_counts[c["industry"]] = comp_counts.get(c["industry"], 0) + 1
    bx, by, bw, bh = 50.0, 1348.0, W - 100.0, 36.0
    ops += [Text(["本层行业构成"], (50, 1316, 300, 22), 8.6, PALETTE["muted"]),
            Text(["%d 家 · 按行业占比" % len(comps)], (330, 1316, 220, 22), 8.6, PALETTE["muted"],
                 align="right")]
    sx = bx
    total = float(len(comps))
    for ind in INDUSTRIES:
        n = comp_counts.get(ind["label"], 0)
        if not n:
            continue
        seg = bw * n / total
        ops += [Rect(sx, by, seg, bh, fill=ind["color"])]
        if seg >= 54.0:
            ops.append(Text(["%s %d" % (ind["label"], n)], (sx + 6, by + 8, seg - 10, 22), 6.6,
                            PALETTE["secondary"]))
        sx += seg
    ops.append(Text(["与铭牌左侧 6 mm 行业色带同色；企业增减只影响对应色段长度。"],
                    (50, by + bh + 10, W - 100, 18), 6.0, PALETTE["muted"]))
    # footer
    ops += [Rect(0, 1450, W, 1, fill=PALETTE["line"]),
            Text(["行业标识"], (50, 1466, 200, 20), 9, PALETTE["muted"])]
    legend_row(ops, 50, 1492, 500, size=8.2)
    ops += [Text(["铭牌随企业入驻 / 退出单独更换，不整体重做；本牌信息由中台名录导出。"],
                 (50, 1530, 500, 22), 9.2, PALETTE["primary"]),
            Text(["%s · 楼层索引牌 · 立地款 600 × 1800 mm · CMYK · 出血 3 mm" % BRAND],
                 (50, 1700, 500, 20), 7.6, PALETTE["muted"]),
            Text(["示例物料：企业名称与楼层编号均为虚构。"], (50, 1722, 520, 18), 7.0,
                 PALETTE["muted"]),
            Rect(0, 1760, W, 40, fill=PALETTE["primary"]),
            Text(["1:1 实际尺寸 600 × 1800 mm"], (50, 1772, 400, 20), 7.6,
                 PALETTE["secondary"])]
    return ops, W, H


def wall_board(floor, comps):
    """Floor index board, wall mounted, 800 x 1200 mm."""
    W, H = 800.0, 1200.0
    ops = [Rect(-BLEED, -BLEED, W + 2 * BLEED, H + 2 * BLEED, fill=PALETTE["secondary"]),
           Rect(0, 0, W, 170, fill=PALETTE["primary"]),
           Text([BRAND], (45, 44, 380, 40), 22, PALETTE["secondary"], bold=True),
           Text(["FLOOR %02d · 楼层索引" % floor], (45, 98, 380, 30), 12, PALETTE["secondary"]),
           Text(["%02d" % floor], (560, 20, 200, 130), 96, PALETTE["secondary"], bold=True,
                align="right"),
           Text(["本层会员 %d 家 · 上限 20 家" % len(comps)], (45, 190, 500, 24), 10.5,
                PALETTE["muted"])]
    zy = 226
    for code, title, desc in zone_funcs(floor):
        ops += [Rect(45, zy, 24, 24, fill=PALETTE["primary"]),
                Text([code], (45, zy + 1, 24, 21), 11, PALETTE["secondary"], bold=True,
                     align="center", valign="middle"),
                Text([title], (78, zy, 240, 20), 12, PALETTE["primary"], bold=True),
                Text([desc], (78, zy + 19, 300, 16), 8.2, PALETTE["muted"])]
        zy += 44
    ops += [Rect(45, 360, W - 90, 0.4, fill=PALETTE["line"]),
            Text(["会员企业"], (45, 368, 200, 20), 9.5, PALETTE["muted"])]
    row_h, col_x, top = 66.0, (45.0, 415.0), 398.0
    for i, c in enumerate(comps):
        col, row = divmod(i, 9)
        x, y = col_x[col], top + row * row_h
        ind = industry_of(c["industry"])
        fit = fitted_name(c["name"], "wall")
        ops += [Rect(x, y + 4, 4, 26, fill=ind["color"]),
                Text(fit["lines"], (x + 11, y + 1, 330, fit["height"] + 4), fit["size"],
                     PALETTE["primary"], bold=True, tag="name"),
                Text(["F%02d · %s 区 · %s" % (c["floor"], c["zone"], c["industry"])],
                     (x + 11, y + 31, 330, 15), 7.8, PALETTE["muted"], tag="meta")]
    ops += [Rect(45, 1030, W - 90, 0.4, fill=PALETTE["line"]),
            Text(["行业标识"], (45, 1040, 200, 18), 8.4, PALETTE["muted"])]
    legend_row(ops, 45, 1062, 700, size=7.6)
    ops += [Text(["%s · 楼层索引牌 · 挂墙款 800 × 1200 mm · CMYK · 出血 3 mm" % BRAND],
                 (45, 1120, 700, 18), 7.2, PALETTE["muted"]),
            Text(["1:1 实际尺寸 800 × 1200 mm"], (45, 1150, 400, 18), 7.2, PALETTE["primary"]),
            Text(["示例物料：企业名称与楼层编号均为虚构，不对应真实企业或地址。"],
                 (45, 1172, 700, 18), 7.0, PALETTE["muted"])]
    return ops, W, H


def wall_sheet(key, title, rule, ordered, by_id, counts):
    """Modular name-plate wall, 2400 x 1200 mm: 10 x 10 filled + 20 expansion slots."""
    W, H = WALL_W, WALL_H
    x0 = (W - GRID_W) / 2.0
    y0 = 230.0
    ops = [Rect(-BLEED, -BLEED, W + 2 * BLEED, H + 2 * BLEED, fill=PALETTE["paper"]),
           Rect(0, 0, W, 190, fill=PALETTE["primary"]),
           Text([BRAND], (60, 36, 600, 34), 22, PALETTE["secondary"], bold=True),
           Text([WALL_TITLE], (60, 76, 700, 76), 46, PALETTE["secondary"], bold=True),
           Text([rule], (60, 150, 700, 28), 12, PALETTE["secondary"]),
           Text([title], (1180, 56, 1160, 70), 40, PALETTE["secondary"], bold=True, align="right"),
           Text(["10 列 × 10 行在册 100 家 + 20 个扩展位（20%）· 单块 200 × 60 mm · 拼缝 10 mm"],
                (1180, 132, 1160, 28), 11.5, PALETTE["secondary"], align="right"),
           Text(["1:1 实际尺寸 2400 × 1200 mm · CMYK · 出血 3 mm"], (1180, 162, 1160, 24), 8.5,
                PALETTE["secondary"], align="right"),
           Text(["示例物料：企业名称与楼层编号均为虚构，不对应任何真实企业、楼宇或地址。"],
                (60, 196, 900, 20), 8.0, PALETTE["muted"])]
    cells = []
    for i, cid in enumerate(ordered):
        row, col = divmod(i, GRID_COLS)
        x = x0 + col * PITCH_X
        y = y0 + row * PITCH_Y
        c = by_id[cid]
        ops += plate_ops(c, x, y, idx="%03d" % (i + 1))
        cells.append({"row": row, "col": col, "x": x, "y": y, "company_id": cid, "index": i + 1})
    # 20 expansion slots: two extra rows, dashed, numbered E01..E20
    for k in range(GRID_COLS * (GRID_ROWS - GRID_ROWS_ACTIVE)):
        row = GRID_ROWS_ACTIVE + k // GRID_COLS
        col = k % GRID_COLS
        x = x0 + col * PITCH_X
        y = y0 + row * PITCH_Y
        ops += [Rect(x, y, PLATE_W, PLATE_H, stroke=PALETTE["muted"], lw=0.4, dash=(3, 2)),
                Text(["扩展位"], (x, y + 14, PLATE_W, 20), 10, PALETTE["muted"], align="center"),
                Text(["E%02d · 预留" % (k + 1)], (x, y + 36, PLATE_W, 14), 7.2, PALETTE["muted"],
                     align="center")]
    # group bar: contiguous runs in fill order
    groups = group_runs(ordered, by_id, "floor" if key == "floor" else ("industry" if key == "industry" else "initial"))
    bar_y, bar_h = y0 + GRID_H + 14, 44.0
    total = sum(n for _, n in groups)
    gx = x0
    for n, (label, count) in enumerate(groups):
        seg = GRID_W * count / total
        ops.append(Rect(gx, bar_y, seg, bar_h, fill=PALETTE["primary"]))
        if n:
            ops.append(Line(gx, bar_y, gx, bar_y + bar_h, stroke=PALETTE["paper"], lw=1.2))
        if seg >= 62.0:
            txt = ("%sF %d 家" % (label, count)) if key == "floor" else ("%s %d 家" % (label, count))
            ops.append(Text([txt], (gx + 6, bar_y + 12, seg - 10, bar_h - 14), 8.4,
                            PALETTE["secondary"]))
        gx += seg
    ops.append(Text(["分组顺序（按填充顺序，自左向右、自上而下）"], (x0, bar_y - 20, 600, 18), 8.5,
                    PALETTE["muted"]))
    # legend + notes
    ops += [Rect(x0, bar_y + bar_h + 16, GRID_W, 0.4, fill=PALETTE["line"]),
            Text(["行业标识"], (x0, bar_y + bar_h + 26, 160, 18), 8.5, PALETTE["muted"])]
    legend_row(ops, x0 + 90, bar_y + bar_h + 26, 900, size=9.0, with_count=counts)
    ops += [Text(["单块铭牌可单独拔出更换，背板与拼缝不动；换牌只需替换 200 × 60 mm 铭牌。"],
                 (x0, bar_y + bar_h + 56, 1400, 18), 8.5, PALETTE["primary"]),
            Text(["扩展位：预留 20 块（在册 100 家的 20%），沿用同一插槽规格。"],
                 (x0 + 1420, bar_y + bar_h + 26, 660, 18), 8.5, PALETTE["primary"], align="right"),
            Text(["铭牌编号 001–100 按填充顺序编排；扩展位编号 E01–E20。"],
                 (x0 + 1420, bar_y + bar_h + 56, 660, 18), 8.5, PALETTE["muted"], align="right"),
            ]
    return ops, W, H, cells, groups

def arrow(ops, x1, y1, x2, y2, color, lw=0.8, head=4.0):
    import math
    made = [Line(x1, y1, x2, y2, stroke=color, lw=lw)]
    ang = math.atan2(y2 - y1, x2 - x1)
    for delta in (0.45, -0.45):
        hx = x2 - head * math.cos(ang + delta)
        hy = y2 - head * math.sin(ang + delta)
        made.append(Line(x2, y2, hx, hy, stroke=color, lw=lw))
    ops.extend(made)
    return made


def guide_pages():
    """A4 two-page replacement guide: 1:1 structure drawing + four-step sequence."""
    W, H = 210.0, 297.0
    p1 = [Rect(-BLEED, -BLEED, W + 2 * BLEED, H + 2 * BLEED, fill=PALETTE["paper"]),
          Rect(0, 0, W, 22, fill=PALETTE["primary"]),
          Text([BRAND], (12, 5, 150, 16), 9, PALETTE["secondary"], bold=True),
          Text(["铭牌与插槽"], (150, 4, 48, 16), 9, PALETTE["secondary"], align="right"),
          Text(["单块铭牌 200 × 60 mm：结构与更换步骤"], (12, 32, 192, 16), 9.7,
               PALETTE["primary"], bold=True),
          Text(["立地牌与挂墙牌共用同一铭牌规格；名录墙 10 列 × 12 行，单块独立插拔。"],
               (12, 50, 192, 10), 5.5, PALETTE["muted"]),
          Text(["1:1 正视图（200 × 60 mm）"], (5, 60, 146, 10), 5.6, PALETTE["muted"])]
    # 1:1 plate outline
    p1 += [Rect(5, 78, 200, 60, fill=PALETTE["sand"]),
           Rect(5, 78, 6, 60, fill=PALETTE["primary"]),
           Rect(5, 78, 200, 60, stroke=PALETTE["primary"], lw=0.7),
           Rect(5, 78, 88, 60, stroke=PALETTE["muted"], lw=0.25, dash=(1.5, 1.5)),
           Text(["企业名称区 88 × 34 mm"], (7, 92, 84, 10), 6.5, PALETTE["muted"]),
           Text(["F05 · B 区"], (98, 84, 100, 12), 7, PALETTE["primary"], bold=True, align="right"),
           Text(["数字科技"], (98, 100, 100, 10), 6.0, PALETTE["muted"], align="right"),
           Line(5, 74, 205, 74, stroke=PALETTE["muted"], lw=0.3),
           Line(5, 71, 5, 77, stroke=PALETTE["muted"], lw=0.3),
           Line(205, 71, 205, 77, stroke=PALETTE["muted"], lw=0.3),
           Text(["200 mm"], (158, 66, 46, 9), 5.6, PALETTE["primary"], align="right")]
    p1 += [Text(["左 6 mm 行业色带 · 中部企业名称区 · 右侧楼层 / 区域与行业"], (5, 142, 190, 9),
                5.0, PALETTE["muted"])]
    # cross-section
    p1 += [Text(["剖面示意（厚度 1:1，长度裁断）"], (5, 154, 120, 10), 6.4, PALETTE["muted"]),
           Rect(5, 162, 120, 12, fill=PALETTE["secondary"], stroke=PALETTE["line"], lw=0.3),
           Text(["墙面背板 12 mm"], (9, 164, 90, 8), 6, PALETTE["primary"]),
           Rect(5, 176, 120, 8, fill=PALETTE["primary"]),
           Text(["铝合金插槽 8 mm（上下两道）"], (9, 177, 100, 8), 6, PALETTE["secondary"]),
           Rect(5, 186, 120, 6, fill=PALETTE["accent"]),
           Text(["铭牌 6 mm 基材（亚克力 + 背胶磁条）"], (9, 186, 110, 8), 6, PALETTE["white"]),
           Line(128, 168, 148, 168, stroke=PALETTE["muted"], lw=0.3),
           Text(["单块插拔，不拆背板"], (130, 158, 70, 9), 6.5, PALETTE["primary"])]
    arrow(p1, 130, 190, 150, 190, PALETTE["accent"], 0.6, 3.0)
    # steps summary
    steps = [("步骤 1", "沿铭牌上沿缺口下压，向前拔出旧牌"),
             ("步骤 2", "用无水酒精棉片清洁插槽，待干 30 秒"),
             ("步骤 3", "新牌对准左上角定位点，推入至卡扣声"),
             ("步骤 4", "核对行业色带、楼层号与编号 001–100")]
    p1 += [Text(["更换四步"], (5, 208, 100, 10), 7.5, PALETTE["muted"])]
    sy = 220
    for tag, text in steps:
        p1 += [Rect(5, sy, 26, 10, fill=PALETTE["primary"]),
               Text([tag], (5, sy + 1, 26, 9), 6.2, PALETTE["secondary"], bold=True, align="center"),
               Text([text], (36, sy + 1, 168, 10), 7.2, PALETTE["primary"])]
        sy += 14
    p1 += [Rect(0, 282, W, 0.4, fill=PALETTE["line"]),
           Text(["%s · 替换示意 · A4 · CMYK · 出血 3 mm" % BRAND], (5, 287, 200, 8), 5.6,
                PALETTE["muted"])]

    p2 = [Rect(-BLEED, -BLEED, W + 2 * BLEED, H + 2 * BLEED, fill=PALETTE["paper"]),
          Rect(0, 0, W, 22, fill=PALETTE["primary"]),
          Text([BRAND], (12, 5, 150, 16), 9, PALETTE["secondary"], bold=True),
          Text(["替换示意 01–04"], (110, 5, 88, 16), 8.2, PALETTE["secondary"], align="right"),
          Text(["换一块牌，四步、约 90 秒"], (12, 32, 192, 16), 12.4, PALETTE["primary"],
               bold=True)]
    cells = [("步骤 1 · 拔出旧牌", ["上沿缺口下压，", "向前抽出，不拆背板。"], (10, 50)),
             ("步骤 2 · 清洁插槽", ["无水酒精 + 无尘布，", "干透后插牌。"], (110, 50)),
             ("步骤 3 · 插入新牌", ["左上定位点对齐，", "推至卡扣到位。"], (10, 150)),
             ("步骤 4 · 核对信息", ["色带 = 行业，F 号 = 楼层，", "编号 001–100 连续。"], (110, 150))]
    for title, note, (cx, cy) in cells:
        p2 += [Rect(cx, cy, 90, 88, stroke=PALETTE["line"], lw=0.4),
               Text([title], (cx + 4, cy + 4, 84, 12), 7.4, PALETTE["primary"], bold=True),
               Rect(cx + 6, cy + 22, 78, 40, fill=PALETTE["secondary"]),
               Text(note, (cx + 4, cy + 66, 84, 18), 4.9, PALETTE["muted"])]
        for k in range(3):
            p2.append(Rect(cx + 9 + k * 25, cy + 32, 22, 20, fill=PALETTE["paper"],
                           stroke=PALETTE["line"], lw=0.3))
            left = 3 if k == 0 else 0
            if left:
                p2.append(Rect(cx + 9 + k * 25, cy + 32, left, 20, fill=PALETTE["primary"]))
        p2.append(Rect(cx + 9, cy + 32, 22, 20, stroke=PALETTE["accent"], lw=0.9))
    arrow(p2, 10 + 9 + 22, 50 + 42, 10 + 9 + 34, 50 + 42, PALETTE["accent"], 0.8, 3.0)
    arrow(p2, 110 + 9 + 22, 50 + 42, 110 + 9 + 34, 50 + 42, PALETTE["accent"], 0.8, 3.0)
    arrow(p2, 10 + 9 + 11, 150 + 12, 10 + 9 + 11, 150 + 30, PALETTE["accent"], 0.8, 3.0)
    arrow(p2, 110 + 9 + 11, 150 + 12, 110 + 9 + 11, 150 + 30, PALETTE["accent"], 0.8, 3.0)
    p2.append(Text(["提示：铭牌编号 001–100 与名录墙填充顺序一致；换牌后在中台名录重新导出即可。"],
                   (12, 252, 190, 14), 4.9, PALETTE["primary"]))
    p2.append(Text(["%s · 替换示意 · A4 · CMYK · 出血 3 mm" % BRAND], (5, 287, 200, 8), 5.6,
                    PALETTE["muted"]))
    return [p1, p2], W, H


def main():
    os.makedirs(os.path.join(ROOT, "print"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "svg"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "build", "layout"), exist_ok=True)
    companies = load_companies()
    by_id = {c["company_id"]: c for c in companies}
    counts = {}
    for c in companies:
        counts[c["industry"]] = counts.get(c["industry"], 0) + 1
    manifest = {"print": [], "svg": [], "layout": []}

    def save(name, ops, w, h, pages=None):
        shrunk = []
        for page in (pages or [ops]):
            shrunk += fit_ops(page)
        if shrunk:
            print("  %-30s shrink-guard: %d text(s), worst %.2f -> %.2f mm" % (
                name, len(shrunk), max(s[1] for s in shrunk),
                min(s[2] for s in shrunk)))
        pdf = os.path.join(ROOT, "print", name + ".pdf")
        if pages:
            emit_pdf_multi(pages, w, h, pdf, bleed=BLEED)
            for n, page in enumerate(pages):
                emit_svg(page, w, h, os.path.join(ROOT, "svg", "%s-p%d.svg" % (name, n + 1)), bleed=BLEED)
                dump_layout(page, w, h, BLEED, os.path.join(ROOT, "build", "layout",
                                                           "%s-p%d.json" % (name, n + 1)))
            manifest["print"].append({"file": "print/%s.pdf" % name, "w": w, "h": h,
                                      "pages": len(pages), "bleed": BLEED})
        else:
            emit_pdf(ops, w, h, pdf, bleed=BLEED)
            emit_svg(ops, w, h, os.path.join(ROOT, "svg", name + ".svg"), bleed=BLEED)
            dump_layout(ops, w, h, BLEED, os.path.join(ROOT, "build", "layout", name + ".json"))
            manifest["print"].append({"file": "print/%s.pdf" % name, "w": w, "h": h, "pages": 1,
                                      "bleed": BLEED})
        manifest["svg"].append("svg/%s.svg" % name)

    for floor in FLOORS:
        comps = sorted([c for c in companies if c["floor"] == floor],
                       key=lambda c: (c["zone"], c["name"]))
        ops, w, h = standing_board(floor, comps)
        save("board-standing-f%02d" % floor, ops, w, h)
        ops, w, h = wall_board(floor, comps)
        save("board-wall-f%02d" % floor, ops, w, h)

    orders = scheme_orders(companies)
    scheme_doc = {}
    for key, title, rule in SCHEMES:
        ordered = orders[key]
        ops, w, h, cells, groups = wall_sheet(key, title, rule, ordered, by_id, counts)
        save("wall-%s" % key, ops, w, h)
        scheme_doc[key] = {"title": title, "rule": rule, "order": ordered,
                           "cells": cells, "groups": groups,
                           "file": "print/wall-%s.pdf" % key,
                           "layout": "build/layout/wall-%s.json" % key}

    sample = by_id[orders["floor"][36]]
    save("plate-200x60", plate_art(sample), PLATE_W, PLATE_H)

    pages, w, h = guide_pages()
    save("replacement-guide", None, w, h, pages=pages)

    fits = {c["company_id"]: fit_plate_name(c["name"]) for c in companies}
    with open(os.path.join(ROOT, "build", "text-fit.json"), "w", encoding="utf-8") as fh:
        json.dump(fits, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "build", "schemes.json"), "w", encoding="utf-8") as fh:
        json.dump(scheme_doc, fh, ensure_ascii=False, indent=1)
    wall_doc = {"w": WALL_W, "h": WALL_H, "cols": GRID_COLS, "rows": GRID_ROWS,
                "rows_active": GRID_ROWS_ACTIVE, "plate": [PLATE_W, PLATE_H],
                "pitch": [PITCH_X, PITCH_Y], "grid": [GRID_W, GRID_H],
                "expansion_slots": GRID_COLS * (GRID_ROWS - GRID_ROWS_ACTIVE),
                "name_box_in_plate": list(NAME_BOX), "meta_box_in_plate": list(META_BOX),
                "grid_origin": [(WALL_W - GRID_W) / 2.0, 230.0],
                "bleed": BLEED}
    with open(os.path.join(ROOT, "build", "wall.json"), "w", encoding="utf-8") as fh:
        json.dump(wall_doc, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "build", "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    print("print pdfs", len(manifest["print"]))
    for item in manifest["print"]:
        size = os.path.getsize(os.path.join(ROOT, item["file"]))
        print("  %-34s %8d bytes  pages=%d  %.0f x %.0f mm" % (item["file"], size, item["pages"],
                                                               item["w"], item["h"]))
    print("companies", len(companies), "schemes", list(scheme_doc))


if __name__ == "__main__":
    main()
