# 会员空间平台 · 会员企业名录系统（订单 2728 交付物）

一套可直接印厂下单、可直接上屏的会员名录物料：楼层索引牌（立地 / 挂墙）、10×10 可插拔铭牌墙、
电子名录横竖屏轮播页，以及 100 家虚构会员企业的数据与全部生成/校验脚本。

所有印刷件都是 **1:1 实际尺寸**（不是缩比效果图），DeviceCMYK、出血 3 mm，TrimBox 即为成品尺寸；
字体为 SIL OFL 1.1 的思源黑体同源字库 Noto Sans SC（已子集化，见 `assets/fonts/`）。

## 一句话验收

```bash
python tools/check.py
```

从 PDF / PNG / SVG / CSV 里重新量尺寸、重新用同一套字库量文本宽度，逐条打印 PASS 与实测数值；
全绿才算通过（当前 46/46）。它不读构建脚本的中间结论，只看交付物本身。

## 交付清单

| 类别 | 文件 | 规格 |
| --- | --- | --- |
| 楼层索引牌 · 立地款 | `print/board-standing-f03..f08.pdf` + `svg/` | 600 × 1800 mm，6 个楼层 |
| 楼层索引牌 · 挂墙款 | `print/board-wall-f03..f08.pdf` + `svg/` | 800 × 1200 mm，6 个楼层 |
| 名录墙 · 按楼层 | `print/wall-floor.pdf` | 2400 × 1200 mm，10 列 × 10 行 + 2 行扩展位 |
| 名录墙 · 按行业 | `print/wall-industry.pdf` | 同上，按 6 个行业分块 |
| 名录墙 · 按首字母 | `print/wall-alpha.pdf` | 同上，按拼音首字母 A–Z |
| 单块铭牌 | `print/plate-200x60.pdf` | 200 × 60 mm，可单独替换 |
| 替换示意 | `print/replacement-guide.pdf` | A4 两页：1:1 结构与四步更换 |
| 电子名录 · 横屏 | `digital/screen-landscape-p01..p05.*` | 1920 × 1080 px，每页 20 家 |
| 电子名录 · 竖屏 | `digital/screen-portrait-p01..p07.*` | 1080 × 1920 px，每页 15 家 |
| 轮播预览 | `digital/index.html` | 读 `playlist.json`，12 s 自动轮播，可切换横竖屏 |
| 数据 | `data/companies.csv` | 100 家虚构企业（名称 2–20 字） |
| 校验 | `tools/check.py` | 46 条断言，逐条打印实测值 |

每份印刷件同时给出 PDF（印厂用）、SVG（设计修改用）、`build/layout/*.json`（每个文字块的字号与容器框，
供校验脚本复算）。电子屏每页额外给出 PDF（1 单位 = 1 px 的矢量页）与 PNG（与屏体像素 1:1）。

## 目录结构

```text
src/         生成器：build_data.py（数据）、layout.py（PDF/SVG 渲染内核）、
             content.py（品牌色 / 铭牌几何 / 名称排版规则 / 三种排序）、
             build_print.py（印刷件）、build_digital.py（电子屏）
tools/       check.py（验收）、render_preview.py（出预览图）
data/        companies.csv + name-rules.md（命名与换行规则说明）
print/ svg/ digital/   交付物
build/       中间产物：layout JSON、text-fit.json、schemes.json、wall.json
evidence/    预览图与校验输出存档
docs/        design-spec.md（色值、字号、规格与印刷说明）
```

## 重跑

```bash
python src/build_data.py      # 重新生成 100 家企业（含自检）
python src/build_print.py     # 17 份印刷 PDF + SVG + layout JSON
python src/build_digital.py   # 12 页电子屏 PDF/SVG/PNG + playlist + 播放器
python tools/render_preview.py   # 印刷件预览图
python tools/render_preview2.py  # 首字母方案与两块屏幕的预览图
python tools/check.py
```

环境：Python 3.11，`pypdf`、`PyMuPDF`、`reportlab`、`Pillow`、`pypinyin`、`fonttools`。
（`pip install pypdf PyMuPDF reportlab Pillow pypinyin fonttools`）

## 验收对照

| AC | 要求 | 交付 | 校验断言 |
| --- | --- | --- | --- |
| 1 | 10×10 + 20% 扩展位，单块可换，附替换示意 | 三张名录墙 + 单块铭牌 + A4 替换示意 | AC1.1–AC1.12 |
| 2 | 按楼层 / 行业 / 首字母三张完整示意图 | `wall-floor` / `wall-industry` / `wall-alpha` | AC2.1–AC2.7 |
| 3 | 100 家、2–20 字名称换行或缩字不溢出 | `text-fit.json` + 每块铭牌实测宽度 | AC3.1–AC3.10 |
| 4 | 每页 ≤ 20 家，横竖屏都能分页轮播 | 5 页 + 7 页，播放器 + playlist | AC4.1–AC4.9 |
| 5 | 不出现真实企业 / 楼宇 / 地址 | 100 家全部由虚构语素拼合，每张墙图与楼层牌带虚构声明 | AC5.1–AC5.7 |

## 几条容易踩的说明

* **单位**：印刷件以毫米为画布单位，1 px 与 1 mm 都按实际尺寸出图，所以 PDF 里量到的字号就是印厂字号。
* **名称排版**：单行 18 / 16 / 14 pt 依次尝试，三档都放不下转两行 14 / 12 / 11 pt，断行不允许落在「（」「·」之后或
  「）」「，」之前；铭牌名称区宽 88 mm，实测最宽一行 84.7 mm（见 `build/text-fit.json`）。
* **色彩**：主色 #1F2A44 = C90 M78 Y42 K35，辅色 #E8DCC8 = C6 M10 Y19 K0，强调色 #E4572E = C0 M78 Y90 K0，
  数值由设计直接给定而不是 RGB 反算；PDF 内容流只出现 CMYK 着色算子（AC1.12 会数）。
* **扩展位**：后两行 20 个虚线位，色带编号 E01–E20，和 100 块在册铭牌共用同一插槽规格与 210 × 70 mm 间距。
* **虚构声明**：三张墙图与 12 块楼层牌都印有「示例物料：企业名称与楼层编号均为虚构」，AC5.7 逐份抽取文本核对。
