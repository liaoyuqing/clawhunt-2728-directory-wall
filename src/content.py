"""Brand palette, plate geometry, name-fitting rules and ordering schemes."""
from __future__ import annotations

import csv
import json
import os
from typing import Dict, List, Sequence, Tuple

from layout import MM_PER_PT, Color, text_width

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

BRAND = "会员空间平台"
BRAND_ROMAN = "MEMBER SPACE PLATFORM"
WALL_TITLE = "会员企业名录"

# ---------------------------------------------------------------- palette
# Authored CMYK (designer values, not an automatic RGB conversion) with the
# matching sRGB hex for screen artefacts. #1F2A44 / #E8DCC8 / #E4572E are the
# base brand colours; the last six are the industry identity colours.
PALETTE: Dict[str, Color] = {
    "primary":   Color("primary",   "#1F2A44", (0.90, 0.78, 0.42, 0.35)),
    "secondary": Color("secondary", "#E8DCC8", (0.06, 0.10, 0.19, 0.00)),
    "accent":    Color("accent",    "#E4572E", (0.00, 0.78, 0.90, 0.00)),
    "paper":     Color("paper",     "#FBFAF6", (0.00, 0.00, 0.02, 0.00)),
    "white":     Color("white",     "#FFFFFF", (0.00, 0.00, 0.00, 0.00)),
    "ink":       Color("ink",       "#11151C", (0.00, 0.00, 0.00, 1.00)),
    "muted":     Color("muted",     "#6E7684", (0.55, 0.42, 0.30, 0.08)),
    "line":      Color("line",      "#CFC3AD", (0.10, 0.14, 0.26, 0.05)),
    "sand":      Color("sand",      "#F3EDE1", (0.03, 0.05, 0.10, 0.00)),
}

INDUSTRIES: List[Dict] = [
    {"code": "I1", "label": "数字科技", "color": Color("ind-tech",   "#1F2A44", (0.90, 0.78, 0.42, 0.35))},
    {"code": "I2", "label": "生物医药", "color": Color("ind-bio",    "#2F6B62", (0.78, 0.30, 0.55, 0.20))},
    {"code": "I3", "label": "设计创意", "color": Color("ind-design", "#E4572E", (0.00, 0.78, 0.90, 0.00))},
    {"code": "I4", "label": "现代物流", "color": Color("ind-logi",   "#8C6239", (0.30, 0.55, 0.80, 0.15))},
    {"code": "I5", "label": "专业服务", "color": Color("ind-pro",    "#6E7684", (0.55, 0.42, 0.30, 0.08))},
    {"code": "I6", "label": "绿色能源", "color": Color("ind-green",  "#6E7F4A", (0.55, 0.30, 0.85, 0.20))},
]
INDUSTRY_BY_LABEL = {i["label"]: i for i in INDUSTRIES}

FLOORS = [3, 4, 5, 6, 7, 8]
ZONES = ["A", "B", "C"]

# ---------------------------------------------------------------- plate
PLATE_W, PLATE_H = 200.0, 60.0        # mm, one plug-in name plate
PITCH_X, PITCH_Y = 210.0, 70.0        # mm, 10 mm joint gap both ways
GRID_COLS, GRID_ROWS_ACTIVE, GRID_ROWS = 10, 10, 12
GRID_W = GRID_COLS * PLATE_W + (GRID_COLS - 1) * (PITCH_X - PLATE_W)   # 2090
GRID_H = GRID_ROWS * PLATE_H + (GRID_ROWS - 1) * (PITCH_Y - PLATE_H)   # 830
WALL_W, WALL_H = 2400.0, 1200.0
PLATE_BAND = 6.0                      # industry colour strip on the left edge
NAME_BOX = (14.0, 13.0, 88.0, 34.0)   # x, y, w, h inside the plate
META_BOX = (104.0, 12.0, 88.0, 36.0)

# ---------------------------------------------------------------- name rules
# pt sizes; documented in data/name-rules.md and re-implemented by tools/check.py
SINGLE_PT = (18.0, 16.0, 14.0)
WRAP_PT = (14.0, 12.0, 11.0)
MIN_WRAP_PT = 11.0
LINE_HEIGHT = 1.32
BANNED_BREAK_BEFORE = "）)·、，。；：！？"
BANNED_BREAK_AFTER = "（(·"


def pt(value: float) -> float:
    return value * MM_PER_PT


def split_balanced(name: str, box_w: float, size_page: float) -> List[str]:
    """Two lines with the smallest maximum advance width, legal break only."""
    best, best_key = None, None
    for k in range(1, len(name)):
        if name[k - 1] in BANNED_BREAK_AFTER or name[k] in BANNED_BREAK_BEFORE:
            continue
        left, right = name[:k], name[k:]
        widest = max(text_width(left, size_page), text_width(right, size_page))
        if widest > box_w:
            continue
        key = (round(widest, 4), abs(k - len(name) / 2.0))
        if best_key is None or key < best_key:
            best, best_key = [left, right], key
    return best or []


def fit_text(name: str, box: Tuple[float, float, float, float], single_sizes: Sequence[float],
             wrap_sizes: Sequence[float], lh: float = LINE_HEIGHT) -> Dict:
    """Largest single-line size that fits; else the largest legal two-line setting."""
    box_w, box_h = box[2], box[3]
    for size in single_sizes:
        if text_width(name, size) <= box_w and size * lh <= box_h:
            return {"size": round(size, 4), "lines": [name],
                    "width": round(text_width(name, size), 3), "height": round(size * lh, 3)}
    for size in wrap_sizes:
        if size * lh * 2 > box_h:
            continue
        lines = split_balanced(name, box_w, size)
        if lines:
            return {"size": round(size, 4), "lines": lines,
                    "width": round(max(text_width(l, size) for l in lines), 3),
                    "height": round(size * lh * 2, 3)}
    raise ValueError("name does not fit: %r" % name)


def fit_plate_name(name: str) -> Dict:
    """Print rule: 18/16/14 pt single line, else balanced two lines at 14/12/11 pt."""
    out = fit_text(name, NAME_BOX, [pt(s) for s in SINGLE_PT], [pt(s) for s in WRAP_PT])
    out["size_pt"] = round(out["size"] / MM_PER_PT, 3)
    out["mode"] = "wrap" if len(out["lines"]) > 1 else ("shrink" if out["size_pt"] < SINGLE_PT[0] else "base")
    return out


# ---------------------------------------------------------------- data
def load_companies(path: str = None) -> List[Dict]:
    path = path or os.path.join(DATA, "companies.csv")
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row["floor"] = int(row["floor"])
            row["name_len"] = len(row["name"])
            rows.append(row)
    return rows


def pinyin_key(name: str) -> Tuple[str, str]:
    from pypinyin import lazy_pinyin
    syllables = lazy_pinyin(name)
    initial = syllables[0][0].upper() if syllables else "#"
    return initial, "".join(syllables)


def scheme_orders(companies: Sequence[Dict]) -> Dict[str, List[str]]:
    """Three documented orders, each a full permutation of the 100 company ids."""
    ind_rank = {i["label"]: n for n, i in enumerate(INDUSTRIES)}
    floor = sorted(companies, key=lambda c: (c["floor"], c["zone"], c["name"]))
    industry = sorted(companies, key=lambda c: (ind_rank[c["industry"]], c["floor"], c["zone"], c["name"]))
    alpha = sorted(companies, key=lambda c: (c["initial"], pinyin_key(c["name"])[1], c["name"]))
    return {"floor": [c["company_id"] for c in floor],
            "industry": [c["company_id"] for c in industry],
            "alpha": [c["company_id"] for c in alpha]}


def group_runs(order: Sequence[str], by_id: Dict[str, Dict], key: str) -> List[Tuple[str, int]]:
    """[(group label, count)] in fill order, used for the group markers."""
    runs: List[Tuple[str, int]] = []
    for cid in order:
        label = str(by_id[cid][key])
        if runs and runs[-1][0] == label:
            runs[-1] = (label, runs[-1][1] + 1)
        else:
            runs.append((label, 1))
    return runs


def dump_palette(path: str) -> None:
    doc = {name: {"hex": c.hex, "cmyk": list(c.cmyk)} for name, c in PALETTE.items()}
    doc.update({i["code"]: {"hex": i["color"].hex, "cmyk": list(i["color"].cmyk), "label": i["label"]}
                for i in INDUSTRIES})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
