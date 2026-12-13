"""Generate data/companies.csv: 100 fictional member companies, 2-20 characters."""
from __future__ import annotations

import csv
import os
import random
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from content import INDUSTRIES, pinyin_key  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STEM2 = ["砾川", "屿光", "青荼", "沐町", "澜序", "栖野", "拾屿", "望岚", "澈原", "弦町",
         "霁野", "研溪", "朴丘", "榆岸", "汀序", "砼简", "知泮", "素岚", "屿川", "栖冶",
         "澄屿", "榆溪", "霁川", "素町", "朴野", "知屿", "澜町", "澈町", "榆岚", "沐溪",
         "屿野", "澜溪", "栖丘", "素溪", "汀岚", "澈川", "研丘", "弦野", "霁溪", "青屿"]
STEM2 += ["桉序", "柏屿", "岱川", "枫屿", "珙溪", "淮序", "楷町", "南屿", "榕野", "陶丘", "沂町", "郅屿"]
STEM3 = ["砾川里", "屿光里", "青荼里", "沐町里", "澜序里", "栖野里", "拾屿里", "望岚里"]
STEM4 = []  # 4-char stems read as doubled characters (沐町町里); not used

WORDS2 = ["科技", "数据", "软件", "智能", "生物", "健康", "医药", "检测", "设计", "文化",
          "传媒", "视觉", "物流", "仓储", "咨询", "教育", "财税", "能源", "环保", "材料",
          "储能", "贸易", "商务", "信息", "法务", "审计", "人力"]
WORDS3 = ["供应链", "新能源", "新材料", "大数据", "物联网", "云计算", "机器人"]
WORDS4 = ["人工智能", "生物医药", "数字科技", "绿色能源", "智慧物流", "文化传媒",
          "细胞治疗", "精密制造", "节能环保", "人力资源", "空间设计"]

SUFFIX2 = ["商行"]
SUFFIX3 = ["工作室", "事务所", "研究院", "服务部"]
SUFFIX4 = ["有限公司", "（虚构）"]
SUFFIX6 = ["股份有限公司", "有限责任公司"]
MARKER = "（虚构）"

INDUSTRY_OF_WORD = {
    "科技": "数字科技", "数据": "数字科技", "软件": "数字科技", "智能": "数字科技",
    "信息": "数字科技", "人工智能": "数字科技", "数字科技": "数字科技", "物联网": "数字科技",
    "云计算": "数字科技", "机器人": "数字科技", "大数据": "数字科技", "精密制造": "数字科技",
    "生物": "生物医药", "健康": "生物医药", "医药": "生物医药", "检测": "生物医药",
    "生物医药": "生物医药", "细胞治疗": "生物医药",
    "设计": "设计创意", "文化": "设计创意", "传媒": "设计创意", "视觉": "设计创意",
    "文化传媒": "设计创意", "空间设计": "设计创意",
    "物流": "现代物流", "仓储": "现代物流", "供应链": "现代物流", "贸易": "现代物流",
    "商务": "现代物流", "智慧物流": "现代物流",
    "咨询": "专业服务", "教育": "专业服务", "财税": "专业服务", "服务部": "专业服务",
    "法务": "专业服务", "审计": "专业服务", "人力": "专业服务", "人力资源": "专业服务",
    "能源": "绿色能源", "环保": "绿色能源", "材料": "绿色能源", "储能": "绿色能源",
    "新能源": "绿色能源", "新材料": "绿色能源", "绿色能源": "绿色能源", "节能环保": "绿色能源",
}


def candidates():
    seen = set()
    out = []

    def add(parts):
        name = "".join(parts)
        if name in seen or len(name) > 20:
            return
        if parts.count(MARKER) > 1 or len(set(parts)) != len(parts):
            return
        # no token may be a substring of another (文化传媒 + 文化 -> 传媒文化传媒)
        toks = [t for t in parts if t != MARKER]
        for i, a in enumerate(toks):
            for j, b in enumerate(toks):
                if i != j and len(a) >= 2 and len(b) >= 2 and (a in b or b in a):
                    return
        # long names must end in a legal company suffix
        if len(name) >= 11 and not parts[-1] in ("有限公司", "股份有限公司", "有限责任公司", "工作室", "事务所", "研究院", "服务部", "商行"):
            return
        # one industry per company: mixing 仓储 + 云计算 reads like a typo
        cats = {INDUSTRY_OF_WORD[p] for p in parts if p in INDUSTRY_OF_WORD}
        if len(cats) > 1:
            return
        seen.add(name)
        out.append(name)

    for example in ("示例科技有限公司", "样例生物（虚构）"):
        seen.add(example)
        out.append(example)
    for s2 in STEM2:
        add([s2])
        add([s2, "社"])
        add([s2, MARKER])
        for w2 in WORDS2:
            add([s2, w2])
            add([s2, w2, MARKER])
        for w3 in WORDS3:
            add([s2, w3])
            add([s2, w3, MARKER])
        for w4 in WORDS4:
            add([s2, w4])
            add([s2, w4, MARKER])
        for suf in SUFFIX2:
            add([s2, suf])
        for suf in SUFFIX3:
            add([s2, suf])
        for suf in SUFFIX4:
            add([s2, suf])
        for suf in SUFFIX6:
            add([s2, suf])
        for w2 in WORDS2:
            for suf in SUFFIX3:
                add([s2, w2, suf])
            for suf in SUFFIX4:
                add([s2, w2, suf])
            for suf in SUFFIX6:
                add([s2, w2, suf])
        for w3 in WORDS3:
            for suf in SUFFIX4:
                add([s2, w3, suf])
            for suf in SUFFIX6:
                add([s2, w3, suf])
        for w4 in WORDS4:
            for suf in SUFFIX4:
                add([s2, w4, suf])
            for suf in SUFFIX6:
                add([s2, w4, suf])
        for w2 in WORDS2:
            add([s2, MARKER, w2])
            add([s2, MARKER, w2, "有限公司"])
        for w4 in WORDS4:
            add([s2, MARKER, w4])
            add([s2, MARKER, w4, "有限公司"])
    for s3 in STEM3:
        for w2 in WORDS2:
            add([s3, w2])
            add([s3, w2, "有限公司"])
        for suf in SUFFIX3:
            add([s3, suf])
    for s4 in STEM4:
        for w4 in WORDS4:
            add([s4, w4])
            add([s4, w4, "有限公司"])
            add([s4, MARKER, w4])
        for w2 in WORDS2:
            add([s4, w2, "有限公司"])
    allw = WORDS2 + WORDS3 + WORDS4
    for pre in ([s2 for s2 in STEM2], [s2 for s2 in STEM2],):
        pass
    for stem in STEM2 + STEM4:
        for pre in ([stem], [stem, MARKER]):
            for wa in allw:
                add(pre + [wa])
                add(pre + [wa, MARKER])
                for suf in SUFFIX2 + SUFFIX3 + SUFFIX4 + SUFFIX6:
                    add(pre + [wa, suf])
                for suf in SUFFIX3 + SUFFIX4 + SUFFIX6:
                    add(pre + [wa, suf, MARKER])
                for wb in allw:
                    add(pre + [wa, wb])
                    add(pre + [wa, wb, MARKER])
                    for suf in SUFFIX3 + SUFFIX4 + SUFFIX6:
                        add(pre + [wa, wb, suf])
                        add(pre + [wa, wb, suf, MARKER])
    return out


def industry_of(name: str) -> str:
    for word in sorted(INDUSTRY_OF_WORD, key=len, reverse=True):
        if word in name:
            return INDUSTRY_OF_WORD[word]
    return ""


def main() -> int:
    rng = random.Random(2728)
    pool = defaultdict(list)
    for name in candidates():
        pool[len(name)].append(name)

    missing = [n for n in range(2, 21) if n not in pool]
    if missing:
        print("no candidates for lengths", missing)
        return 1

    picked = []
    for length in range(2, 21):
        bucket = sorted(pool[length])
        rng.shuffle(bucket)
        bucket.sort(key=lambda nm: (industry_of(nm) == "", len(nm)))
        used_ind = Counter(industry_of(n) for n in picked)
        chosen, per_ind = [], Counter()
        for name in bucket:
            ind = industry_of(name) or "专业服务"
            if per_ind[ind] >= 2 or used_ind[ind] >= 20:
                continue
            chosen.append(name)
            per_ind[ind] += 1
            if len(chosen) == 5:
                break
        for name in bucket:
            if len(chosen) >= 5:
                break
            if name not in chosen:
                chosen.append(name)
        picked.extend(chosen[:5])
    while len(picked) < 100:
        name = rng.choice([n for n in pool[rng.choice(list(range(6, 19)))] if n not in picked])
        picked.append(name)
    picked = picked[:100]

    # balance industries, then assign floors / zones
    random.Random(7).shuffle(picked)
    capacities = [18, 18, 17, 16, 16, 15]
    floors = [3, 4, 5, 6, 7, 8]
    rows = []
    idx = 0
    for floor, cap in zip(floors, capacities):
        for k in range(cap):
            name = picked[idx]
            idx += 1
            ind = industry_of(name) or INDUSTRIES[k % len(INDUSTRIES)]["label"]
            initial, _ = pinyin_key(name)
            rows.append({
                "company_id": "C%03d" % (idx,),
                "name": name,
                "name_len": len(name),
                "floor": floor,
                "zone": "ABC"[k % 3],
                "industry": ind,
                "initial": initial,
            })

    out = os.path.join(ROOT, "data", "companies.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["company_id", "name", "name_len", "floor", "zone", "industry", "initial"])
        writer.writeheader()
        writer.writerows(rows)

    print("rows", len(rows), "unique", len({r["name"] for r in rows}))
    print("lengths", sorted(Counter(r["name_len"] for r in rows).items()))
    print("industries", Counter(r["industry"] for r in rows).most_common())
    print("floors", Counter(r["floor"] for r in rows).most_common())
    print("initials", sorted({r["initial"] for r in rows}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
