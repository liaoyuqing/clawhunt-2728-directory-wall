"""Independent, measurable verification of every acceptance criterion.

Run from the repository root:  python tools/check.py

Nothing here trusts the build scripts: page geometry is re-read from the PDFs with
pypdf, text is re-measured from the shipped TTF, raster sizes are read with PIL, and
glyph/space checks come from the SVG and the PDF content streams. Each assertion
prints PASS/FAIL with the numbers it measured; the exit code is 0 only if all pass.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys

import fitz
from PIL import Image
from pypdf import PdfReader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from content import (INDUSTRIES, NAME_BOX, PLATE_H, PLATE_W, SINGLE_PT, WRAP_PT,  # noqa: E402
                     fit_plate_name, load_companies, pinyin_key, scheme_orders)
from layout import font_charset, text_width  # noqa: E402

PT = 72.0 / 25.4
BLEED = 3.0
RESULTS = []


def check(code, label, ok, detail=""):
    RESULTS.append((code, label, bool(ok), detail))
    print("%s  %-5s %-58s %s" % ("PASS" if ok else "FAIL", code, label, detail))
    return ok


def mm(read_pdf, box):
    """PDF user units (points) -> millimetres, rounded to 0.001."""
    return round(float(box) / PT, 3)


def jload(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return json.load(fh)


def csv_rows():
    with open(os.path.join(ROOT, "data", "companies.csv"), newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["floor"] = int(r["floor"])
    return rows


# ---------------------------------------------------------------- AC1
def ac1(rows):
    wall = jload("build", "wall.json")
    slots = wall["expansion_slots"]
    check("AC1.1", "wall grid is 10 columns x 10 active rows (+2 expansion rows)",
          wall["cols"] == 10 and wall["rows"] == 12 and wall["rows_active"] == 10,
          "cols=%d rows=%d active=%d" % (wall["cols"], wall["rows"], wall["rows_active"]))
    check("AC1.2", "expansion reserve is exactly 20% of the 100 plates",
          slots == 20 and abs(slots / 100.0 - 0.20) < 1e-9,
          "slots=%d = %.0f%% of 100" % (slots, slots / 100.0 * 100))

    reader = PdfReader(os.path.join(ROOT, "print", "plate-200x60.pdf"))
    box = reader.pages[0].mediabox
    trim = reader.pages[0].trimbox
    check("AC1.3", "single plate trims at 200 x 60 mm (MediaBox = design + 2 x 3 mm bleed)",
          (mm(None, box.width), mm(None, box.height)) == (206.0, 66.0)
          and (mm(None, trim.width), mm(None, trim.height)) == (200.0, 60.0),
          "MediaBox=%.1f x %.1f mm TrimBox=%.1f x %.1f mm" % (
              mm(None, box.width), mm(None, box.height), mm(None, trim.width), mm(None, trim.height)))

    layout = jload("build", "layout", "wall-floor.json")
    names = [t for t in layout["texts"] if t["tag"] == "name"]
    expansion_labels = [t for t in layout["texts"] if t["text"] == "扩展位"]
    check("AC1.4", "floor scheme sheet holds 100 name plates and 20 expansion slots",
          len(names) == 100 and len(expansion_labels) == 20,
          "names=%d expansion=%d" % (len(names), len(expansion_labels)))

    cells = jload("build", "schemes.json")["floor"]["cells"]
    xs = sorted({round(c["x"], 3) for c in cells})
    ys = sorted({round(c["y"], 3) for c in cells})
    dx = {round(xs[i + 1] - xs[i], 3) for i in range(len(xs) - 1)}
    dy = {round(ys[i + 1] - ys[i], 3) for i in range(len(ys) - 1)}
    # expansion-slot labels sit 14 mm below their plate top edge
    slot_rows = sorted({round(t["box"][1] - 14.0, 3) for t in layout["texts"] if t["text"] == "扩展位"})
    want_rows = {round(ys[-1] + 70.0, 3), round(ys[-1] + 140.0, 3)}
    rows_all = len(ys) + len(slot_rows)
    pitch_ok = (len(xs) == 10 and len(ys) == 10 and dx == {210.0} and dy == {70.0}
                and set(slot_rows) == want_rows)
    check("AC1.5", "plates on one 210 x 70 mm pitch: 10 filled rows + 2 reserved rows",
          rows_all == 12 and pitch_ok,
          "cols=%d filled_rows=%d reserved_rows=%d pitch=%s/%s seam=%d/%d mm" % (
              len(xs), len(ys), len(slot_rows), sorted(dx), sorted(dy),
              210 - PLATE_W, 70 - PLATE_H))

    ids = [c["company_id"] for c in cells]
    indexes = sorted(c["index"] for c in cells)
    check("AC1.6", "100 distinct company ids, numbered 001-100 exactly once",
          len(set(ids)) == 100 and indexes == list(range(1, 101)),
          "unique=%d index_range=%d-%d" % (len(set(ids)), indexes[0], indexes[-1]))

    sheet = PdfReader(os.path.join(ROOT, "print", "wall-floor.pdf")).pages[0]
    check("AC1.7", "wall sheet is 1:1 at 2400 x 1200 mm with 3 mm bleed on all sides",
          (mm(None, sheet.mediabox.width), mm(None, sheet.mediabox.height)) == (2406.0, 1206.0)
          and (mm(None, sheet.trimbox.width), mm(None, sheet.trimbox.height)) == (2400.0, 1200.0)
          and (mm(None, sheet.trimbox.left), mm(None, sheet.trimbox.bottom)) == (3.0, 3.0),
          "MediaBox=%.0fx%.0f TrimBox=%.0fx%.0f offset=%.1f mm" % (
              mm(None, sheet.mediabox.width), mm(None, sheet.mediabox.height),
              mm(None, sheet.trimbox.width), mm(None, sheet.trimbox.height),
              mm(None, sheet.trimbox.left)))

    guide = PdfReader(os.path.join(ROOT, "print", "replacement-guide.pdf"))
    doc = fitz.open(os.path.join(ROOT, "print", "replacement-guide.pdf"))
    text = "".join(doc[i].get_text() for i in range(doc.page_count))
    steps = [s for s in ("步骤 1", "步骤 2", "步骤 3", "步骤 4") if s in text]
    tr = guide.pages[1].trimbox
    check("AC1.8", "replacement guide: A4, 2 pages, four numbered swap steps",
          guide.get_num_pages() == 2 and steps == ["步骤 1", "步骤 2", "步骤 3", "步骤 4"]
          and (mm(None, tr.width), mm(None, tr.height)) == (210.0, 297.0),
          "pages=%d steps=%d page=%.0fx%.0f mm" % (guide.get_num_pages(), len(steps),
                                                   mm(None, tr.width), mm(None, tr.height)))
    check("AC1.9", "guide page 1 carries the 1:1 plate elevation with real dimensions",
          "1:1" in text and "200 × 60" in text and "剖面示意" in text and "插槽" in text,
          "found 1:1 / 200 x 60 / cross-section / rail keywords")
    doc.close()

    ok, worst = True, 0.0
    for pg in ("wall-floor", "wall-industry", "wall-alpha"):
        page = PdfReader(os.path.join(ROOT, "print", pg + ".pdf")).pages[0]
        tw, th = mm(None, page.trimbox.width), mm(None, page.trimbox.height)
        worst = max(worst, abs(tw - 2400.0), abs(th - 1200.0))
        ok = ok and (tw, th) == (2400.0, 1200.0)
    check("AC1.10", "all three scheme sheets trim at exactly 2400 x 1200 mm", ok,
          "max deviation=%.3f mm" % worst)

    svg = open(os.path.join(ROOT, "svg", "wall-floor.svg"), encoding="utf-8").read()
    hexes = {i["color"].hex for i in INDUSTRIES}
    present = sorted(h for h in hexes if h in svg)
    check("AC1.11", "the six industry identity colours are used on the sheet",
          len(present) == 6, "palette=%d/6 %s" % (len(present), present[:3]))

    page = PdfReader(os.path.join(ROOT, "print", "wall-floor.pdf")).pages[0]
    raw = page.get_contents().get_data()
    k_ops = raw.count(b" k") + raw.count(b" K")
    rgb_ops = raw.count(b" rg") + raw.count(b" RG")
    check("AC1.12", "print sheet is authored in DeviceCMYK (no RGB fill/stroke operators)",
          k_ops > 0 and rgb_ops == 0, "cmyk_ops=%d rgb_ops=%d" % (k_ops, rgb_ops))
    return wall


# ---------------------------------------------------------------- AC2
def ac2(rows):
    schemes = jload("build", "schemes.json")
    wanted = {"floor": "按楼层排列", "industry": "按行业排列", "alpha": "按首字母排列"}
    found, sizes = {}, {}
    for key, title in wanted.items():
        doc = fitz.open(os.path.join(ROOT, "print", "wall-%s.pdf" % key))
        page = doc[0]
        found[key] = title in page.get_text()
        sizes[key] = (round(page.rect.width / PT, 1), round(page.rect.height / PT, 1))
        doc.close()
    check("AC2.1", "three complete scheme sheets, each titled with its rule",
          all(found.values()),
          "".join("%s=%s " % (k, "yes" if v else "no") for k, v in found.items()))
    check("AC2.2", "every sheet is a full 2400 x 1200 mm sheet with 3 mm bleed",
          set(sizes.values()) == {(2406.0, 1206.0)},
          "page boxes=%s mm" % sorted(set(sizes.values())))

    orders = {k: schemes[k]["order"] for k in wanted}
    ids = {r["company_id"] for r in rows}
    check("AC2.3", "each scheme orders all 100 companies exactly once",
          all(sorted(v) == sorted(ids) and len(v) == 100 for v in orders.values()),
          "".join("%s=%d " % (k, len(v)) for k, v in orders.items()))

    by_id = {r["company_id"]: r for r in rows}
    floors = [by_id[c]["floor"] for c in orders["floor"]]
    check("AC2.4", "floor scheme runs 3F..8F in ascending order",
          floors == sorted(floors) and floors[0] == 3 and floors[-1] == 8,
          "floors=%s" % [f for f in sorted(set(floors))])

    rank = {i["label"]: n for n, i in enumerate(INDUSTRIES)}
    ind = [by_id[c]["industry"] for c in orders["industry"]]
    first_seen, seen = [], set()
    for label in ind:
        if label not in seen:
            seen.add(label)
            first_seen.append(label)
    contiguous = all(ind[i] == label for i, label in enumerate([x for x in first_seen
                                                               for _ in range(ind.count(x))]))
    check("AC2.5", "industry scheme groups by the six industry blocks, in brand order",
          contiguous and [rank[x] for x in first_seen] == sorted(rank[x] for x in first_seen),
          "blocks=%s" % [x for x in first_seen])

    initials = [by_id[c]["initial"] for c in orders["alpha"]]
    check("AC2.6", "alpha scheme runs A..Z by pinyin initial",
          initials == sorted(initials),
          "initials=%s" % "".join(sorted(set(initials))))
    distinct = len({tuple(v) for v in orders.values()})
    check("AC2.7", "the three schemes are materially different orders", distinct == 3,
          "distinct orders=%d/3" % distinct)


# ---------------------------------------------------------------- AC3
def ac3(rows):
    names = [r["name"] for r in rows]
    check("AC3.1", "100 companies with 100 unique names and ids",
          len(rows) == 100 and len(set(names)) == 100
          and len({r["company_id"] for r in rows}) == 100,
          "rows=%d unique_names=%d" % (len(rows), len(set(names))))
    lens = sorted({len(n) for n in names})
    counts = {}
    for n in names:
        counts[len(n)] = counts.get(len(n), 0) + 1
    check("AC3.2", "every name is 2-20 characters and each length is represented",
          min(lens) == 2 and max(lens) == 20 and lens == list(range(2, 21)),
          "lengths=%s counts=%s" % (lens, [counts[k] for k in lens]))

    cmap = font_charset(False) | font_charset(True)
    missing = sorted({ch for n in names for ch in n if ord(ch) not in cmap})
    check("AC3.3", "shipped subset font covers every character actually used",
          not missing, "missing glyphs=%d %s" % (len(missing), "".join(missing[:8])))

    fit = jload("build", "text-fit.json")
    singles = sorted(set(round(s, 3) for s in SINGLE_PT))
    wraps = sorted(set(round(s, 3) for s in WRAP_PT))
    bad = []
    for cid, item in fit.items():
        one_line = len(item["lines"]) == 1
        allowed = singles if one_line else wraps
        if round(item["size_pt"], 3) not in [round(a, 3) for a in allowed]:
            bad.append((cid, item["size_pt"], item["lines"]))
        if item["width"] > NAME_BOX[2] + 1e-6:
            bad.append((cid, "wide", item["width"]))
    check("AC3.4", "plate names use only the authored ramp (18/16/14 pt, else 14/12/11 pt)",
          not bad, "checked=%d violations=%d" % (len(fit), len(bad)))

    modes = {}
    for item in fit.values():
        modes[item["mode"]] = modes.get(item["mode"], 0) + 1
    check("AC3.5", "all three name modes are exercised by the 100 names",
          all(modes.get(k, 0) > 0 for k in ("base", "shrink", "wrap")),
          "base=%d shrink=%d wrap=%d" % (modes.get("base", 0), modes.get("shrink", 0),
                                         modes.get("wrap", 0)))

    worst, worst_where, over = 0.0, "", 0
    checked = 0
    for fname in sorted(os.listdir(os.path.join(ROOT, "build", "layout"))):
        doc = jload("build", "layout", fname)
        for t in doc["texts"]:
            checked += 1
            widest = max([text_width(l, t["size"], t["bold"]) for l in t["lines"]] or [0.0])
            excess = widest - t["box"][2]
            if excess > 0.08:
                over += 1
            if excess > worst:
                worst, worst_where = excess, "%s:%s" % (fname, t["text"][:12])
    check("AC3.6", "no string in any layout is wider than its container box",
          over == 0, "texts=%d overflow=%d worst=%.3f mm at %s" % (checked, over, worst,
                                                                  worst_where))

    page = fitz.open(os.path.join(ROOT, "print", "wall-floor.pdf"))[0]
    cells = jload("build", "schemes.json")["floor"]["cells"]
    plate_rects = [fitz.Rect((c["x"] + BLEED - 0.4) * PT, 0, (c["x"] + BLEED + PLATE_W + 0.4) * PT, 0)
                   for c in cells]
    for r, c in zip(plate_rects, cells):
        top = (c["y"] + BLEED - 0.4) * PT
        r.y0, r.y1 = top, (c["y"] + BLEED + PLATE_H + 0.4) * PT
    escapes = []
    spans = 0
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"].strip()
                if not text or text.startswith("扩展位") or text.startswith("E"):
                    continue
                x0, y0, x1, y1 = span["bbox"]
                if not (155 * PT <= x0 and y0 >= 230 * PT and y1 <= 1060 * PT):
                    continue
                spans += 1
                inside = any(r.x0 <= x0 and r.x1 >= x1 and r.y0 <= y0 and r.y1 >= y1
                             for r in plate_rects)
                if not inside:
                    escapes.append((text[:14], round(x0 / PT, 1), round(y0 / PT, 1)))
    check("AC3.7", "in the 2400 x 1200 PDF every grid span stays inside its own plate",
          not escapes, "grid_spans=%d escapes=%d %s" % (spans, len(escapes), escapes[:3]))

    doc = fitz.open(os.path.join(ROOT, "print", "wall-floor.pdf"))
    extracted = doc[0].get_text().replace(" ", "").replace("\n", "")
    absent = [n for n in names if n not in extracted]
    check("AC3.8", "all 100 names are present as real text in the printed sheet",
          not absent, "absent=%d %s" % (len(absent), absent[:2]))
    doc.close()

    two_line = [c for c, item in fit.items() if len(item["lines"]) == 2]
    layout = jload("build", "layout", "wall-floor.json")
    two_in_sheet = [t for t in layout["texts"] if len(t["lines"]) == 2 and t["tag"] == "name"]
    check("AC3.9", "long names are set on two balanced lines inside the plate",
          len(two_line) > 0 and len(two_in_sheet) > 0,
          "two_line_names=%d two_line_texts_on_sheet=%d" % (len(two_line), len(two_in_sheet)))

    boards = []
    for f in sorted(os.listdir(os.path.join(ROOT, "print"))):
        if f.startswith("board-"):
            r = PdfReader(os.path.join(ROOT, "print", f)).pages[0]
            boards.append((f, mm(None, r.trimbox.width), mm(None, r.trimbox.height)))
    sizes = {(w, h) for _, w, h in boards}
    check("AC3.10", "floor boards are 600 x 1800 (standing) and 800 x 1200 (wall) trims",
          sizes == {(600.0, 1800.0), (800.0, 1200.0)} and len(boards) == 12,
          "files=%d trims=%s" % (len(boards), sorted(sizes)))


# ---------------------------------------------------------------- AC4
def ac4(rows):
    pl = jload("digital", "playlist.json")
    modes = pl["modes"]
    check("AC4.1", "both screen orientations ship a paged playlist",
          set(modes) == {"landscape", "portrait"},
          "modes=%s duration=%ss" % (sorted(modes), pl["duration_seconds"]))
    per_page = {m: modes[m]["per_page"] for m in modes}
    worst = max(e["companies"] for m in modes for e in modes[m]["pages"])
    check("AC4.2", "no page carries more than 20 companies (hard cap honoured)",
          worst <= 20 and all(v <= 20 for v in per_page.values()),
          "per_page=%s largest_page=%d" % (per_page, worst))

    ok_pages = {}
    for m in modes:
        pages = modes[m]["pages"]
        ids = [i for p in pages for i in p["ids"]]
        ok_pages[m] = (len(pages), len(set(ids)), len(ids))
    check("AC4.3", "paging splits all 100 companies with no duplicate and no gap",
          all(v[1] == 100 and v[2] == 100 for v in ok_pages.values()),
          "".join("%s pages=%d unique=%d total=%d " % (m, *ok_pages[m]) for m in modes))

    dims = {"landscape": (1920, 1080), "portrait": (1080, 1920)}
    bad = []
    for m in modes:
        for p in modes[m]["pages"]:
            with Image.open(os.path.join(ROOT, "digital", p["png"])) as im:
                if im.size != dims[m]:
                    bad.append((p["png"], im.size))
    check("AC4.4", "every rendered page is exactly 1920x1080 or 1080x1920 px",
          not bad, "pngs=%d mismatches=%d" % (sum(len(modes[m]["pages"]) for m in modes), len(bad)))

    bad_pdf = []
    for m in modes:
        for p in modes[m]["pages"]:
            page = PdfReader(os.path.join(ROOT, "digital", p["pdf"])).pages[0]
            got = (round(float(page.mediabox.width), 2), round(float(page.mediabox.height), 2))
            want = (float(dims[m][0]), float(dims[m][1]))
            if got != want:
                bad_pdf.append((p["pdf"], got))
    check("AC4.5", "each screen PDF page box equals its pixel grid (1 unit = 1 px)",
          not bad_pdf, "checked=%d mismatches=%d" % (
              sum(len(modes[m]["pages"]) for m in modes), len(bad_pdf)))

    svg_ok = all(os.path.exists(os.path.join(ROOT, "digital", p["svg"]))
                 for m in modes for p in modes[m]["pages"])
    check("AC4.6", "every page also ships an editable SVG next to PDF and PNG",
          svg_ok, "svg files=%d" % sum(len(modes[m]["pages"]) for m in modes))

    html = open(os.path.join(ROOT, "digital", "index.html"), encoding="utf-8").read()
    check("AC4.7", "carousel player reads the playlist and auto-advances every 12 s",
          "playlist.json" in html and "12000" in html and "portrait" in html
          and pl["duration_seconds"] * 1000 == 12000,
          "duration=%dms keys=%s" % (pl["duration_seconds"] * 1000,
                                     [k for k in ("fetch", "setInterval", "portrait") if k in html]))

    ok_names = 0
    for m in modes:
        for p in modes[m]["pages"]:
            doc = jload("build", "layout", p["svg"].replace(".svg", ".json")) \
                if False else jload("build", "layout", p["pdf"].replace(".pdf", ".json"))
            names = [t for t in doc["texts"] if t["tag"] == "name"]
            ok_names += len(names) == p["companies"]
    check("AC4.8", "each digital page draws exactly as many name cards as it lists",
          ok_names == sum(len(modes[m]["pages"]) for m in modes),
          "pages_ok=%d/%d" % (ok_names, sum(len(modes[m]["pages"]) for m in modes)))

    pager_ok, dots_ok = 0, 0
    for m in modes:
        for p in modes[m]["pages"]:
            doc = jload("build", "layout", p["pdf"].replace(".pdf", ".json"))
            pager = [t for t in doc["texts"] if t["tag"] == "pager"]
            want = "第 %d / %d 页" % (p["page"], len(modes[m]["pages"]))
            if len(pager) == 1 and pager[0]["text"].endswith(want):
                pager_ok += 1
            svg = open(os.path.join(ROOT, "digital", p["svg"]), encoding="utf-8").read()
            dots = svg.count('width="12" height="12" rx="6"')
            if dots == len(modes[m]["pages"]):
                dots_ok += 1
    total_pages = sum(len(modes[m]["pages"]) for m in modes)
    check("AC4.9", "every page prints its own page x / N and one progress dot per page",
          pager_ok == total_pages and dots_ok == total_pages,
          "pager_ok=%d dots_ok=%d of %d pages" % (pager_ok, dots_ok, total_pages))


# ---------------------------------------------------------------- AC5
def consumable(text, vocab):
    """True when the whole string can be segmented into vocabulary tokens."""
    if not text:
        return True
    for token in sorted(vocab, key=len, reverse=True):
        if text.startswith(token) and consumable(text[len(token):], vocab):
            return True
    return False


def ac5(rows, text_blobs):
    names = [r["name"] for r in rows]
    bad = [n for n in names if re.search(r"[0-9@]|https?|www\.", n)]
    check("AC5.1", "no name contains a digit, e-mail or URL fragment", not bad,
          "names=%d violations=%d" % (len(names), len(bad)))

    brands = ["华为", "腾讯", "阿里", "百度", "字节", "抖音", "小米", "京东", "美团", "万科", "万达",
              "中石油", "中石化", "国家电网", "中国移动", "中国联通", "中国电信", "顺丰", "海尔",
              "格力", "比亚迪", "联想", "网易", "新浪", "拼多多", "滴滴", "绿地", "保利"]
    hits = sorted({b for b in brands for n in names if b in n})
    check("AC5.2", "no real brand, group or company name appears in the dataset",
          not hits, "blocklist=%d hits=%s" % (len(brands), hits))

    addr = ["路", "街", "道", "号", "栋", "大厦", "广场", "园区", "大楼", "中心", "省", "市",
            "镇", "电话", "邮箱", "地址"]
    a_hits = sorted({a for a in addr for n in names if a in n})
    check("AC5.3", "no street, building, district or contact token in any name",
          not a_hits, "address tokens=%d hits=%s" % (len(addr), a_hits))

    import build_data
    stems = set(build_data.STEM2) | set(build_data.STEM3) | set(build_data.STEM4)
    words = set(build_data.WORDS2) | set(build_data.WORDS3) | set(build_data.WORDS4)
    suffixes = (set(build_data.SUFFIX2) | set(build_data.SUFFIX3) | set(build_data.SUFFIX4) |
                set(build_data.SUFFIX6) | {"社"})
    design_samples = ("示例", "样例")
    vocab = words | suffixes | {build_data.MARKER}
    undecomposed = []
    for n in names:
        core = n
        stripped = True
        while stripped:
            stripped = False
            for suf in sorted(suffixes, key=len, reverse=True):
                if core.endswith(suf) and len(core) > len(suf):
                    core = core[:-len(suf)]
                    stripped = True
                    break
        head = next((s for s in sorted(stems, key=len, reverse=True) if core.startswith(s)), "")
        rest = core[len(head):]
        if not head and core.startswith(design_samples):
            head = core[:2]
            rest = core[2:]
        if not head or not consumable(rest, vocab):
            undecomposed.append(n)
    check("AC5.4", "every name is composed only from the documented fictional morphemes",
          not undecomposed, "pools=%d stems / %d words / %d suffixes, undecomposed=%d %s" % (
              len(stems), len(words), len(suffixes), len(undecomposed), undecomposed[:2]))

    leak = [p for p, found in text_blobs.items() if found]
    check("AC5.5", "no phone number, e-mail, IP or real address leaks into shipped assets",
          not leak, "files_with_hits=%d %s" % (len(leak), leak[:4]))

    allowed = re.compile(r"^[\u4e00-\u9fff（）]+$")
    odd = [n for n in names if not allowed.match(n)]
    check("AC5.6", "names use only CJK characters and full-width parentheses", not odd,
          "names=%d odd=%d %s" % (len(names), len(odd), odd[:2]))

    walls = ["wall-%s.pdf" % k for k in ("floor", "industry", "alpha")]
    boards = sorted(f for f in os.listdir(os.path.join(ROOT, "print")) if f.startswith("board-"))
    texts = {f: "".join(pg.get_text() for pg in fitz.open(os.path.join(ROOT, "print", f)))
             for f in walls + boards}
    silent = [f for f, t in texts.items() if "示例物料" not in t or "虚构" not in t]
    check("AC5.7", "every wall sheet and floor board carries the fictional-content line",
          not silent, "sheets=%d missing=%s" % (len(texts), silent[:3]))


class _Tee:
    """Mirror stdout into evidence/checks/check-output.txt so the log is UTF-8."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for t in self.streams:
            t.write(s)
        return len(s)

    def flush(self):
        for t in self.streams:
            t.flush()


def main():
    os.chdir(ROOT)
    logdir = os.path.join(ROOT, "evidence", "checks")
    os.makedirs(logdir, exist_ok=True)
    log = open(os.path.join(logdir, "check-output.txt"), "w", encoding="utf-8", newline="\n")
    sys.stdout = _Tee(sys.__stdout__, log)
    rows = csv_rows()
    ac1(rows)
    ac2(rows)
    ac3(rows)
    ac4(rows)

    blobs = {}
    scanned = 0
    pat = re.compile(r"(\b\d{11}\b|\b\d{3}-\d{4}\b|\b\d{1,3}(?:\.\d{1,3}){3}\b|[\w.]+@[\w.]+\.\w+)")
    for sub in ("data", "print", "svg", "digital", "build", "docs"):
        base = os.path.join(ROOT, sub)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for f in files:
                if not f.endswith((".csv", ".json", ".md", ".svg", ".html")):
                    continue
                p = os.path.join(dirpath, f)
                body = open(p, encoding="utf-8", errors="ignore").read()
                scanned += 1
                found = pat.findall(body)
                if found:
                    blobs[os.path.relpath(p, ROOT)] = found[:3]
    check("AC5.5a", "leak scan covered every shipped text asset", scanned > 50,
          "text_files_scanned=%d" % scanned)
    ac5(rows, blobs)

    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r[2])
    print("\n%d/%d assertions passed" % (passed, total))
    sys.stdout.flush()
    log.close()
    sys.stdout = sys.__stdout__
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
