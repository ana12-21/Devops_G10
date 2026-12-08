# -*- coding: utf-8 -*-
"""生成 A10 组期末汇报 PPTX（15 页，16:9，可编辑文本与表格）。"""
import io
import sys

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt
from pptx.oxml.ns import qn

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import content as C

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

# ------------------------------------------------------------------ 设计令牌
NAVY = RGBColor(0x11, 0x1F, 0x35)
NAVY_SOFT = RGBColor(0x1E, 0x33, 0x52)
INK = RGBColor(0x18, 0x24, 0x38)
MUTED = RGBColor(0x5E, 0x6A, 0x7B)
LINE = RGBColor(0xD6, 0xDD, 0xE8)
PANEL = RGBColor(0xF3, 0xF6, 0xFA)
PANEL2 = RGBColor(0xE9, 0xEE, 0xF6)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEAL = RGBColor(0x0E, 0x6B, 0x7D)
TEAL_L = RGBColor(0xE4, 0xF1, 0xF3)
AMBER = RGBColor(0xA8, 0x66, 0x08)
AMBER_L = RGBColor(0xFB, 0xF1, 0xDE)
GREEN = RGBColor(0x1C, 0x6B, 0x49)
GREEN_L = RGBColor(0xE5, 0xF2, 0xEB)
RED = RGBColor(0xA3, 0x32, 0x3F)
RED_L = RGBColor(0xFA, 0xE9, 0xEA)

HEAD = "微软雅黑"
BODY = "微软雅黑"
MONO = "Consolas"

TOTAL = 21


# ------------------------------------------------------------------ 基础工具
def _runs_from_markup(text):
    """把 '**粗体**普通' 拆成 (文本, 是否粗体) 片段。"""
    out = []
    for i, piece in enumerate(text.split("**")):
        if piece:
            out.append((piece, i % 2 == 1))
    return out


def _set_ea(run, name):
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


BODY_SCALE = 1.3


def _style_run(run, size, bold, color, font):
    if size < 13:
        size = round(size * BODY_SCALE, 1)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = font
    run.font.color.rgb = color
    _set_ea(run, font)


def set_bullet(p, char="▪", color=None, indent_in=0.24, pct=90):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(int(Inches(indent_in))))
    pPr.set("indent", str(-int(Inches(indent_in))))
    for tag in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buClr", "a:buFont", "a:buSzPct"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    if color is not None:
        buClr = etree.SubElement(pPr, qn("a:buClr"))
        etree.SubElement(buClr, qn("a:srgbClr")).set("val", str(color))
    etree.SubElement(pPr, qn("a:buSzPct")).set("val", str(pct * 1000))
    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
    etree.SubElement(pPr, qn("a:buChar")).set("char", char)


def textbox(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, wrap=True,
            margins=(0, 0, 0, 0)):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = [Inches(m) for m in margins]
    tf.clear()
    if isinstance(paras, (str, dict)):
        paras = [paras]
    first = True
    for spec in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        if isinstance(spec, str):
            spec = {"t": spec}
        for key, val in (
            ("align", spec.get("align")),
            ("line", spec.get("line", 1.3)),
            ("before", spec.get("before", 0)),
            ("after", spec.get("after", 0)),
        ):
            if key == "align" and val is not None:
                p.alignment = val
            elif key == "line":
                p.line_spacing = val
            elif key == "before":
                p.space_before = Pt(val)
            elif key == "after":
                p.space_after = Pt(val)
        size = spec.get("size", 14)
        color = spec.get("color", INK)
        bold = spec.get("bold", False)
        font = spec.get("font", BODY)
        raw = spec.get("t", "")
        for piece, is_bold in _runs_from_markup(raw):
            r = p.add_run()
            r.text = piece
            _style_run(r, size, bold or is_bold, color, font)
        if spec.get("bullet"):
            set_bullet(p, spec.get("bchar", "▪"), spec.get("bcolor", TEAL),
                       spec.get("bindent", 0.24), spec.get("bsize", 90))
    return box


def rect(slide, x, y, w, h, fill=None, line=None, lw=0.9,
         shape=MSO_SHAPE.RECTANGLE, radius=None):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    # 去掉主题样式引用，否则 effectRef 会在 LibreOffice / PowerPoint 里加投影
    style = s._element.find(qn("p:style"))
    if style is not None:
        s._element.remove(style)
    s.shadow.inherit = False
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.text_frame.word_wrap = True
    return s


def card(slide, x, y, w, h, fill=PANEL, line=None, radius=0.06, lw=0.9):
    return rect(slide, x, y, w, h, fill=fill, line=line, lw=lw,
                shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=radius)


def block(slide, x, y, w, h, title, lines, fill=PANEL, accent=TEAL,
          title_size=14, body_size=12.5, gap=5):
    """带左侧强调条的信息块。"""
    card(slide, x, y, w, h, fill=fill)
    rect(slide, x + 0.06, y + 0.14, 0.055, h - 0.28, fill=accent)
    paras = [{"t": title, "size": title_size, "bold": True, "color": INK, "after": 4,
              "line": 1.15}]
    for ln in lines:
        paras.append({"t": ln, "size": body_size, "color": MUTED, "after": gap, "line": 1.25})
    textbox(slide, x + 0.26, y + 0.12, w - 0.44, h - 0.2, paras)


def table(slide, x, y, w, rows, col_ratios, row_h=0.36, head_h=0.38, size=10.5,
          head_size=10.5, first_col_bold=False, align_first=PP_ALIGN.LEFT):
    nrow, ncol = len(rows), len(rows[0])
    total_h = head_h + row_h * (nrow - 1)
    shape = slide.shapes.add_table(nrow, ncol, Inches(x), Inches(y), Inches(w), Inches(total_h))
    tbl = shape.table
    tbl.first_row = True
    tbl.horz_banding = False
    s = sum(col_ratios)
    widths = [w * r / s for r in col_ratios]
    for i, cw in enumerate(widths):
        tbl.columns[i].width = Inches(cw)
    tbl.rows[0].height = Inches(head_h)
    for i in range(1, nrow):
        tbl.rows[i].height = Inches(row_h)

    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.margin_left = Inches(0.09)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if ri == 0:
                cell.fill.fore_color.rgb = NAVY
            else:
                cell.fill.fore_color.rgb = WHITE if ri % 2 else PANEL

            color, bold = (WHITE, True) if ri == 0 else (INK, False)
            txt = val
            if isinstance(val, tuple):
                txt, color, bold = val
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = align_first if ci == 0 else PP_ALIGN.LEFT
            p.line_spacing = 1.0
            for piece, is_bold in _runs_from_markup(str(txt)):
                r = p.add_run()
                r.text = piece
                _style_run(r, head_size if ri == 0 else size,
                           bold or is_bold or (first_col_bold and ci == 0), color, BODY)
    return shape


# ------------------------------------------------------------------ 版式
def frame(prs, idx, kicker, title, sub=None):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    rect(s, 0, 0, 13.333, 7.5, fill=WHITE)
    rect(s, 0, 0, 0.09, 7.5, fill=NAVY)
    textbox(s, 0.62, 0.46, 10.0, 0.28,
            [{"t": kicker, "size": 10.5, "bold": True, "color": TEAL, "line": 1.0}])
    textbox(s, 0.6, 0.74, 12.1, 0.62,
            [{"t": title, "size": 25, "bold": True, "color": NAVY, "line": 1.06}])
    rect(s, 0.62, 1.44, 1.5, 0.045, fill=TEAL)
    if sub:
        textbox(s, 0.62, 1.56, 12.1, 0.3,
                [{"t": sub, "size": 12.5, "color": MUTED, "line": 1.1}])
    # 页脚
    textbox(s, 0.62, 7.06, 8.6, 0.26,
            [{"t": "A10 组 · DevOps 2026 秋 · BuildChecker / EChecker", "size": 9, "color": MUTED}])
    textbox(s, 11.4, 7.06, 1.35, 0.26,
            [{"t": f"{idx:02d} / {TOTAL}", "size": 9, "color": MUTED, "align": PP_ALIGN.RIGHT}])
    return s


# ------------------------------------------------------------------ 各页
def slide_cover(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    rect(s, 0, 0, 13.333, 7.5, fill=NAVY)
    rect(s, 0, 0, 13.333, 0.13, fill=TEAL)
    # 右侧装饰
    rect(s, 9.55, 0, 3.78, 7.5, fill=NAVY_SOFT)
    rect(s, 9.55, 0, 0.012, 7.5, fill=RGBColor(0x3A, 0x4F, 0x6B))
    for i, (val, lbl) in enumerate([("14", "实验里程碑 E1–E14"), ("4", "服务容器 / 五阶段流水线"),
                                    ("30", "行一致性矩阵，逐项相等")]):
        y = 1.98 + i * 1.42
        textbox(s, 9.98, y, 3.0, 0.62,
                [{"t": val, "size": 30, "bold": True, "color": WHITE, "line": 1.0}])
        textbox(s, 9.98, y + 0.66, 3.0, 0.3,
                [{"t": lbl, "size": 9.5, "color": RGBColor(0x8F, 0xA6, 0xC2)}])

    textbox(s, 0.95, 1.62, 8.4, 0.32,
            [{"t": "南京大学  ·  DevOps 2026 秋  ·  期末项目汇报",
              "size": 12.5, "color": RGBColor(0x7E, 0xC7, 0xD2), "bold": True}])
    textbox(s, 0.92, 2.08, 8.5, 1.9,
            [{"t": "BuildChecker", "size": 46, "bold": True, "color": WHITE, "line": 1.0},
             {"t": "增量依赖检测平台", "size": 40, "bold": True, "color": WHITE, "line": 1.12,
              "before": 2}])
    rect(s, 0.95, 4.12, 1.7, 0.05, fill=TEAL)
    textbox(s, 0.95, 4.34, 8.3, 0.72,
            [{"t": "从 Makefile 里「写错的一条依赖」，到四个容器跑通的候选版本",
              "size": 16, "color": RGBColor(0xC3, 0xD2, 0xE4), "line": 1.35}])

    textbox(s, 0.95, 5.62, 8.3, 0.28,
            [{"t": "A10 组  ·  第 10 组  ·  A 轨道（BuildChecker + EChecker）",
              "size": 12, "bold": True, "color": WHITE}])
    textbox(s, 0.95, 5.96, 8.3, 0.28,
            [{"t": C.REPO, "size": 10.5, "color": RGBColor(0x8F, 0xA6, 0xC2), "font": MONO}])

    for i, (name, sid, role, _item) in enumerate(C.MEMBERS):
        x = 0.95 + i * 2.78
        textbox(s, x, 6.52, 2.7, 0.28,
                [{"t": f"{name}", "size": 12, "bold": True, "color": WHITE}])
        textbox(s, x, 6.78, 2.7, 0.28,
                [{"t": f"{sid} · {role}", "size": 9, "color": RGBColor(0x8F, 0xA6, 0xC2)}])
    return s


def slide_toc(prs):
    s = frame(prs, 2, *C.SLIDE_TITLES[2])
    for i, (num, title, desc, pages) in enumerate(C.TOC):
        y = 1.74 + i * 0.72
        card(s, 0.62, y, 12.1, 0.62, fill=PANEL if i % 2 == 0 else WHITE,
             line=None if i % 2 == 0 else LINE)
        textbox(s, 0.9, y + 0.15, 0.7, 0.32,
                [{"t": num, "size": 14, "bold": True, "color": TEAL, "font": MONO}])
        textbox(s, 1.62, y + 0.16, 3.2, 0.3,
                [{"t": title, "size": 12.5, "bold": True, "color": NAVY}])
        textbox(s, 4.95, y + 0.19, 6.4, 0.3,
                [{"t": desc, "size": 10, "color": MUTED}])
        textbox(s, 11.35, y + 0.19, 1.15, 0.26,
                [{"t": pages, "size": 9, "color": MUTED, "font": MONO, "align": PP_ALIGN.RIGHT}])

    textbox(s, 0.62, 6.74, 12.1, 0.26,
            [{"t": "全部结论都有对应的 job_id、trace_id 与产物哈希；附录给出逐条出处。",
              "size": 9.5, "color": MUTED}])
    return s

def slide_problem(prs):
    s = frame(prs, 3, *C.SLIDE_TITLES[3])
    # 左：代码
    card(s, 0.62, 1.78, 6.35, 3.55, fill=NAVY)
    code = [
        ("main.c", RGBColor(0x8F, 0xA6, 0xC2)),
        ('#include "config.h"', WHITE),
        ('printf("%d\\n", VALUE);', WHITE),
        ("", WHITE),
        ("Makefile", RGBColor(0x8F, 0xA6, 0xC2)),
        ("main.o: main.c unused.h", RGBColor(0xF2, 0xB6, 0x7A)),
        ("        cc -c main.c -o main.o", WHITE),
        ("app: main.o", WHITE),
        ("        cc main.o -o app", WHITE),
    ]
    paras = []
    for i, (t, col) in enumerate(code):
        paras.append({"t": t if t else " ", "size": 12.5, "color": col, "font": MONO,
                      "line": 1.32})
    textbox(s, 0.92, 1.98, 5.9, 3.0, paras)
    textbox(s, 0.92, 4.86, 5.9, 0.3,
            [{"t": "config.h 被真实读取，却没写进 main.o 的依赖；unused.h 写了却没人读。",
              "size": 10.5, "color": RGBColor(0x8F, 0xA6, 0xC2), "line": 1.2}])

    # 右：两类错误
    card(s, 7.2, 1.78, 5.52, 1.66, fill=AMBER_L)
    rect(s, 7.2, 1.78, 0.06, 1.66, fill=AMBER)
    textbox(s, 7.48, 1.92, 5.05, 1.4,
            [{"t": "MD · 缺失依赖", "size": 14, "bold": True, "color": AMBER, "after": 3},
             {"t": "实际读了、声明没写 → 改头文件不重编，", "size": 12, "color": INK, "line": 1.25},
             {"t": "构建「成功」地给出过期结果", "size": 12, "color": INK, "line": 1.25},
             {"t": "MISSING  main.o ← config.h", "size": 10, "color": AMBER, "font": MONO,
              "line": 1.2, "before": 5}])

    card(s, 7.2, 3.62, 5.52, 1.66, fill=PANEL2)
    rect(s, 7.2, 3.62, 0.06, 1.66, fill=MUTED)
    textbox(s, 7.48, 3.76, 5.05, 1.4,
            [{"t": "RD · 冗余依赖", "size": 14, "bold": True, "color": MUTED, "after": 3},
             {"t": "声明了、实际没读 → 无关文件一动就重编，", "size": 12, "color": INK, "line": 1.25},
             {"t": "每次增量构建都在付无意义的代价", "size": 12, "color": INK, "line": 1.25},
             {"t": "REDUNDANT  main.o ← unused.h", "size": 10, "color": MUTED, "font": MONO,
              "line": 1.2, "before": 5}])

    # 实测证据
    card(s, 0.62, 5.56, 12.1, 1.28, fill=PANEL)
    textbox(s, 0.9, 5.68, 2.0, 0.3,
            [{"t": "实测证据", "size": 10, "bold": True, "color": TEAL}])
    textbox(s, 0.9, 5.95, 5.4, 0.72,
            [{"t": "$ touch config.h && make app", "size": 11.5, "font": MONO, "color": INK, "line": 1.25},
             {"t": "make: 'app' is up to date.", "size": 11.5, "font": MONO, "color": RED, "line": 1.25}])
    textbox(s, 6.55, 5.95, 6.0, 0.8,
            [{"t": "改了一个头文件，Make 什么都不做。构建没有报错，", "size": 11.5,
              "color": INK, "line": 1.3},
             {"t": "但产物已经过期。问题出在增量构建的正确性上。", "size": 11.5, "color": INK, "line": 1.3},
             {"t": "根因：依赖是人手枚举的，真读了什么只有跑一遍才知道。", "size": 10.5, "bold": True,
              "color": TEAL, "line": 1.3, "before": 2}])
    return s


def slide_services(prs):
    s = frame(prs, 4, *C.SLIDE_TITLES[4])
    svc = [
        ("DRAFT", "ICSE", "自动生成并迭代修复 Dockerfile，让项目在镜像里能构建", False),
        ("BuildChecker", "TSE", "clean build 建真实依赖基线，报 MD / RD 与证据", True),
        ("EChecker", "ISSTA", "跨提交增量更新依赖图，报新增或消除了什么", True),
        ("MDFixer", "ASE", "对缺失依赖生成 Makefile 补丁，验证失败即回滚", False),
    ]
    for i, (name, paper, desc, mine) in enumerate(svc):
        x = 0.62 + i * 3.08
        card(s, x, 2.1, 2.72, 1.96, fill=NAVY if mine else PANEL)
        textbox(s, x + 0.22, 2.24, 2.3, 0.26,
                [{"t": paper, "size": 9.5, "bold": True,
                  "color": RGBColor(0x7E, 0xC7, 0xD2) if mine else MUTED, "font": MONO}])
        textbox(s, x + 0.22, 2.52, 2.35, 0.34,
                [{"t": name, "size": 14.5, "bold": True, "color": WHITE if mine else INK}])
        textbox(s, x + 0.22, 2.94, 2.3, 1.0,
                [{"t": desc, "size": 10.3, "line": 1.35,
                  "color": RGBColor(0xC3, 0xD2, 0xE4) if mine else MUTED}])
        if i < 3:
            textbox(s, x + 2.76, 2.96, 0.3, 0.4,
                    [{"t": "→", "size": 18, "bold": True, "color": TEAL, "align": PP_ALIGN.CENTER}])

    # A / B 归属
    rect(s, 0.62, 4.36, 5.8, 0.045, fill=TEAL)
    textbox(s, 0.62, 4.46, 5.9, 0.3,
            [{"t": "A 组（本组）：真实基线 → 增量更新 → 可核查的检测结论", "size": 11.5, "bold": True,
              "color": TEAL}])
    rect(s, 6.7, 4.36, 6.02, 0.045, fill=LINE)
    textbox(s, 6.7, 4.46, 6.02, 0.3,
            [{"t": "B 组（B10 配对）：环境生成 → 缺失依赖修复，双向回执已核验", "size": 11, "color": MUTED}])

    card(s, 0.62, 4.96, 12.1, 1.66, fill=PANEL)
    textbox(s, 0.9, 5.06, 11.55, 1.5,
            [{"t": "四个服务首尾相接：DRAFT 让项目构建起来 → BuildChecker 建基线并报错 → "
                   "EChecker 报变化 → MDFixer 出补丁 → 重新构建、重新检测。",
              "size": 11, "color": INK, "line": 1.3},
             {"t": "服务之间只传结构化物件：统一信封（schema 版本 / job_id / trace_id / commit / status）"
                   "加产物 URI 与 sha256；日志、镜像、依赖图不进响应体。",
              "size": 10.5, "color": INK, "line": 1.3, "before": 4},
             {"t": "论文依据：依赖错误是 C++ 项目里占比最高的一类，2660 万次构建统计中占 52.68%。",
              "size": 10, "color": MUTED, "line": 1.3, "before": 4},
             {"t": "A 侧交付物：实际图 / 声明图 / MD·RD 报告 / 增量变化，每条发现都带证据锚点。",
              "size": 10, "bold": True, "color": TEAL, "line": 1.3, "before": 3}])
    return s


def slide_milestones(prs):
    s = frame(prs, 5, *C.SLIDE_TITLES[5])
    phases = [
        ("E1–E4", "阶段 1 · 工程骨架", "环境自检 · 统一契约 · 测试基线 · 可重复构建", TEAL, 4),
        ("E5–E7", "阶段 2 · 论文一", "BuildChecker：复现 → MVP → 验证", NAVY_SOFT, 3),
        ("E8–E10", "阶段 3 · 论文二", "EChecker：复现 → MVP → 验证", AMBER, 3),
        ("E11–E14", "阶段 4 · 集成与发布", "轨道内集成 · A/B 联调 · 交叉测试 · 候选发布", GREEN, 4),
    ]
    x = 0.62
    idx = 1
    phase_boxes = []
    for label, title, desc, color, n in phases:
        start = x
        for k in range(n):
            card(s, x, 1.86, 0.72, 0.62, fill=color if color != AMBER else color,
                 radius=0.12)
            textbox(s, x, 1.99, 0.72, 0.36,
                    [{"t": f"E{idx}", "size": 11, "bold": True, "color": WHITE,
                      "align": PP_ALIGN.CENTER}])
            x += 0.82
            idx += 1
        phase_boxes.append((start, x - 0.1, label, title, desc, color))
        x += 0.16

    for start, end, label, title, desc, color in phase_boxes:
        w = end - start
        rect(s, start, 2.66, w, 0.05, fill=color)
        textbox(s, start, 2.8, w, 0.28,
                [{"t": label, "size": 10.5, "bold": True, "color": color, "font": MONO}])
        textbox(s, start, 3.05, w, 0.3,
                [{"t": title, "size": 11.5, "bold": True, "color": INK}])
        textbox(s, start, 3.34, w, 0.62,
                [{"t": desc, "size": 9.5, "color": MUTED, "line": 1.25}])

    # 下方三段要点
    notes = [
        ("共用一条交付链", "E3 的 C0/C1/C2 是 E8 的输入，E6 的检测报告是 E9 的基线，"
                          "E11 的集成又是 E13 交叉测试的被测对象。", "E3 → E8 baseline-cache", TEAL),
        ("每个里程碑都留了证据", "契约样例、证据目录、job_id / trace_id、CI 运行链接。E13 用的仍然是 E5 起就在仓库里的样例。",
         "job_id + trace_id + artifact", GREEN),
        ("后半程检验能不能上线", "E11–E14 关注三件事：四个服务放在一起时一次失败会不会影响下一个任务、超时能不能恢复、门禁敢不敢放行。",
         "cross-test · v0.9-rc", AMBER),
    ]
    for i, (t, d, ev, color) in enumerate(notes):
        x = 0.62 + i * 4.1
        card(s, x, 4.46, 3.84, 2.16, fill=PANEL)
        rect(s, x, 4.46, 3.84, 0.06, fill=color)
        textbox(s, x + 0.26, 4.62, 3.4, 0.3,
                [{"t": t, "size": 12.5, "bold": True, "color": INK}])
        textbox(s, x + 0.26, 4.96, 3.36, 1.1,
                [{"t": d, "size": 10.2, "color": MUTED, "line": 1.4}])
        rect(s, x + 0.26, 5.9, 3.3, 0.012, fill=LINE)
        textbox(s, x + 0.26, 6.0, 3.34, 0.26,
                [{"t": "证据锚点", "size": 8, "bold": True, "color": color}])
        textbox(s, x + 0.26, 6.22, 3.34, 0.26,
                [{"t": ev, "size": 8, "color": MUTED, "font": MONO}])
    return s


def slide_scope(prs):
    s = frame(prs, 6, *C.SLIDE_TITLES[6])
    cols = [
        ("已完成", GREEN, GREEN_L, [
            "A 轨道 E8–E14 全部跑通，含四容器、五阶段与故障注入",
            "E13 七项通过（C1 双向 / C2 / C3 / C5 / C6 / C7 / C8）",
            "教师三个未知项目五阶段通过",
            "PR #19、#21 已合入 main，main 三项既有 CI 通过",
        ], "B10回执核验.md · 交叉测试记录.md"),
        ("部分完成", AMBER, AMBER_L, [
            "C4：客户端超时与事后检查已归档",
            "daemon 侧终止不可观测，以无残留作替代证据",
            "E13 总门禁：待教师隐藏测试与验收判定",
        ], "B10回执核验.md「超时补充材料」"),
        ("未完成", RED, RED_L, [
            "v0.9-rc 未发布，门禁尚未整体判定",
            "e13e14.yml 未进入 main，无该工作流的运行记录",
            "剩余验收事项未建独立缺陷 Issue",
        ], "候选发布说明草稿.md「发布判定」"),
    ]
    for i, (title, color, bg, items, ev) in enumerate(cols):
        x = 0.62 + i * 4.1
        card(s, x, 1.82, 3.84, 3.5, fill=bg)
        rect(s, x, 1.82, 3.84, 0.07, fill=color)
        textbox(s, x + 0.26, 1.98, 3.3, 0.3,
                [{"t": title, "size": 14, "bold": True, "color": color}])
        textbox(s, x + 0.26, 2.36, 3.34, 2.4,
                [{"t": it, "size": 9.9, "color": INK, "bullet": True, "bcolor": color,
                  "after": 7, "line": 1.28, "bindent": 0.22} for it in items])
        rect(s, x + 0.26, 4.42, 3.3, 0.012, fill=color)
        textbox(s, x + 0.26, 4.52, 3.34, 0.26,
                [{"t": "证据", "size": 8, "bold": True, "color": color}])
        textbox(s, x + 0.26, 4.76, 3.34, 0.4,
                [{"t": ev, "size": 8.2, "color": MUTED, "line": 1.25}])

    card(s, 0.62, 5.62, 12.1, 0.94, fill=NAVY)
    textbox(s, 0.9, 5.74, 3.4, 0.26,
            [{"t": "综合判定", "size": 9.5, "bold": True, "color": RGBColor(0x7E, 0xC7, 0xD2)}])
    textbox(s, 0.9, 6.0, 11.6, 0.5,
            [{"t": "部分通过，候选待发布。剩余验收事项 4 项（隐藏测试、C4 判定、总门禁、RC 发布），未创建独立缺陷 Issue。",
              "size": 12.5, "bold": True, "color": WHITE}])
    return s


def slide_mechanism(prs):
    s = frame(prs, 4, *C.SLIDE_TITLES[4])
    # 源
    card(s, 0.62, 1.76, 5.95, 0.86, fill=PANEL)
    textbox(s, 0.88, 1.86, 5.5, 0.7,
            [{"t": "① 真实执行  →  实际读了什么", "size": 12, "bold": True, "color": INK, "after": 2},
             {"t": "strace -ff -e trace=%file,%process make -p", "size": 10, "font": MONO, "color": MUTED}])
    card(s, 6.77, 1.76, 5.95, 0.86, fill=PANEL)
    textbox(s, 7.03, 1.86, 5.5, 0.7,
            [{"t": "② 声明解析  →  Makefile 写了什么", "size": 12, "bold": True, "color": INK, "after": 2},
             {"t": "make -p 内部数据库 → 目标 / 前置依赖 / 宏展开", "size": 10, "font": MONO, "color": MUTED}])

    textbox(s, 3.2, 2.66, 0.4, 0.3, [{"t": "▼", "size": 12, "color": LINE}])
    textbox(s, 9.35, 2.66, 0.4, 0.3, [{"t": "▼", "size": 12, "color": LINE}])

    # 两张图
    card(s, 0.62, 3.02, 5.95, 1.86, fill=TEAL_L)
    rect(s, 0.62, 3.02, 5.95, 0.06, fill=TEAL)
    textbox(s, 0.9, 3.16, 5.4, 0.3,
            [{"t": "实际图  actual", "size": 12.5, "bold": True, "color": TEAL}])
    textbox(s, 0.9, 3.5, 5.45, 1.3,
            [{"t": "main.o    ← config.h, main.c", "size": 11, "font": MONO, "color": INK, "line": 1.5},
             {"t": "helper.o  ← helper.c", "size": 11, "font": MONO, "color": INK, "line": 1.5},
             {"t": "每条边带锚点：trace 文件行号 / pid", "size": 9.5, "color": MUTED, "line": 1.3},
             {"t": "只投影到对象目标；链接目标 app 单独排除", "size": 9.5, "color": MUTED, "line": 1.3}])

    card(s, 6.77, 3.02, 5.95, 1.86, fill=PANEL2)
    rect(s, 6.77, 3.02, 5.95, 0.06, fill=NAVY_SOFT)
    textbox(s, 7.05, 3.16, 5.4, 0.3,
            [{"t": "声明图  declared", "size": 12.5, "bold": True, "color": NAVY_SOFT}])
    textbox(s, 7.05, 3.5, 5.45, 1.3,
            [{"t": "main.o    ← main.c, unused.h", "size": 11, "font": MONO, "color": INK, "line": 1.5},
             {"t": "helper.o  ← helper.c", "size": 11, "font": MONO, "color": INK, "line": 1.5},
             {"t": "每条边带锚点：make-db 第几行声明", "size": 9.5, "color": MUTED, "line": 1.3},
             {"t": "先处理 .PHONY，原始输出整份留档", "size": 9.5, "color": MUTED, "line": 1.3}])

    # 求差
    rows = [
        ("MD", "actual − declared", "main.o 缺 config.h", AMBER, AMBER_L),
        ("RD", "declared − actual", "main.o 多 unused.h", MUTED, PANEL),
    ]
    for i, (tag, expr, res, color, bg) in enumerate(rows):
        y = 5.1 + i * 0.84
        card(s, 0.62, y, 12.1, 0.68, fill=bg)
        textbox(s, 0.9, y + 0.17, 0.6, 0.36,
                [{"t": tag, "size": 13, "bold": True, "color": color, "font": MONO}])
        textbox(s, 1.55, y + 0.19, 3.4, 0.34,
                [{"t": expr, "size": 11.5, "font": MONO, "color": INK}])
        textbox(s, 5.1, y + 0.19, 1.0, 0.34,
                [{"t": "→", "size": 13, "color": color}])
        textbox(s, 5.6, y + 0.19, 6.9, 0.34,
                [{"t": res, "size": 11.5, "bold": True, "color": color}])

    textbox(s, 0.62, 6.72, 12.1, 0.3,
            [{"t": "两条路径独立取图，再与 gcc -MM 交叉校验；对象目标上不一致就直接抛 GRAPH_MISMATCH，不让它悄悄过去。",
              "size": 10.5, "color": MUTED}])
    return s


def slide_reuse(prs):
    s = frame(prs, 7, *C.SLIDE_TITLES[7])
    textbox(s, 0.62, 1.6, 12.1, 0.28,
            [{"t": "复用要同时满足三条：有上一轮缓存、key 相同、缓存里含该目标", "size": 10,
              "color": MUTED}])
    seg = [("预处理指令行", "本地 .c/.h 里 # 开头行，键为文件名集合"),
           ("配方行", "Makefile 中以 Tab 开头的行"),
           ("CFLAGS", "编译选项"), ("编译器版本", "版本首行")]
    for i, (t, d) in enumerate(seg):
        x = 0.62 + i * 3.06
        card(s, x, 2.04, 2.72, 1.04, fill=TEAL_L, line=TEAL, lw=0.75)
        textbox(s, x + 0.2, 2.12, 2.4, 0.3,
                [{"t": t, "size": 12, "bold": True, "color": TEAL}])
        textbox(s, x + 0.2, 2.42, 2.42, 0.6,
                [{"t": d, "size": 9.2, "color": MUTED, "line": 1.2}])
        if i < 3:
            textbox(s, x + 2.74, 2.32, 0.28, 0.3,
                    [{"t": "+", "size": 13, "bold": True, "color": TEAL, "align": PP_ALIGN.CENTER}])

    # 两个结果
    card(s, 0.62, 3.12, 5.95, 0.72, fill=GREEN_L)
    textbox(s, 0.86, 3.22, 5.55, 0.56,
            [{"t": "三条都满足：跳过该目标的 gcc -MM", "size": 11, "bold": True, "color": GREEN, "line": 1.2},
             {"t": "gcc --version 仍然执行，版本要进 key", "size": 9.2, "color": MUTED, "line": 1.2}])
    card(s, 6.77, 3.12, 5.95, 0.72, fill=AMBER_L)
    textbox(s, 7.01, 3.22, 5.55, 0.56,
            [{"t": "key 变了：纳入分析的目标全部刷新", "size": 11, "bold": True, "color": AMBER, "line": 1.2},
             {"t": "key 是项目级共享的，样例里两个目标一起刷", "size": 9.2, "color": MUTED, "line": 1.2}])

    rows = [
        ["提交", "变化内容", "key", "结果"],
        ["C1", "只改函数体（+0）", "不变", ("两个目标全部复用，findings 不变", GREEN, False)],
        ["C2", "main.c 加 #include \"extra.h\"", "变化", ("全部刷新；新增 MD main.o←extra.h", AMBER, False)],
        ["C3", "只改 Makefile 声明行", "不变", ("图复用、结论重算：2 条 MD 消除，RD 保留", TEAL, False)],
    ]
    table(s, 0.62, 4.02, 12.1, rows, [0.7, 3.6, 0.9, 5.2], row_h=0.44, head_h=0.4, size=10.5)

    card(s, 0.62, 5.9, 12.1, 0.86, fill=NAVY)
    textbox(s, 0.9, 6.0, 11.6, 0.66,
            [{"t": "C3 是最关键的一处：同一份实际图，配不同的声明图，结论完全不同。", "size": 12.5,
              "bold": True, "color": WHITE, "line": 1.3},
             {"t": "实际图可以复用，结论每次由两张图现算。", "size": 11,
              "color": RGBColor(0xC3, 0xD2, 0xE4), "line": 1.3}])
    return s


def slide_contract(prs):
    s = frame(prs, 8, *C.SLIDE_TITLES[8])
    # 异步 Job 条
    card(s, 0.62, 1.7, 12.1, 0.72, fill=PANEL)
    textbox(s, 0.9, 1.84, 11.5, 0.46,
            [{"t": "异步 Job：POST 创建任务 → 202 + job_id → GET /v1/jobs/{job_id} 轮询 → 同一条 trace_id 串联全流程",
              "size": 11.5, "color": INK, "font": MONO, "line": 1.2}])

    # 左：系统故障
    card(s, 0.62, 2.6, 5.66, 2.16, fill=RED_L)
    rect(s, 0.62, 2.6, 5.66, 0.07, fill=RED)
    textbox(s, 0.88, 2.74, 5.1, 0.3,
            [{"t": "系统自己出问题", "size": 13, "bold": True, "color": RED}])
    textbox(s, 0.88, 3.1, 5.1, 0.32,
            [{"t": "job.error  ·  status = FAILED", "size": 12, "bold": True, "color": INK, "font": MONO}])
    textbox(s, 0.88, 3.52, 5.1, 1.1,
            [{"t": "ENV_3002 环境不可用   /   EXEC_4002 超时", "size": 10.2, "color": MUTED, "line": 1.5},
             {"t": "ANALYSIS_5001 分析器崩溃", "size": 10.2, "color": MUTED, "line": 1.5},
             {"t": "→ 没有可信结论；按错误类型重试或修环境", "size": 10.2, "color": RED, "line": 1.5},
             {"t": "样例：errors/*.error.json、analysis_err.res.json", "size": 8.8, "color": MUTED,
              "font": MONO, "line": 1.4}])

    # 右：检测发现
    card(s, 7.06, 2.6, 5.66, 2.16, fill=GREEN_L)
    rect(s, 7.06, 2.6, 5.66, 0.07, fill=GREEN)
    textbox(s, 7.32, 2.74, 5.1, 0.3,
            [{"t": "工具正常跑完，发现了问题", "size": 13, "bold": True, "color": GREEN}])
    textbox(s, 7.32, 3.1, 5.1, 0.32,
            [{"t": "output.findings  ·  status = SUCCEEDED", "size": 12, "bold": True, "color": INK,
              "font": MONO}])
    textbox(s, 7.32, 3.52, 5.1, 1.1,
            [{"t": "MISSING 缺了哪条依赖   /   REDUNDANT 多声明了哪条", "size": 10.2, "color": MUTED,
              "line": 1.5},
             {"t": "→ 结论可信，重试一万次结果一样", "size": 10.2, "color": GREEN, "line": 1.5},
             {"t": "样例：md_report.sample.json（可被 MDFixer 取用、可 SHA 核验）", "size": 8.8,
              "color": MUTED, "font": MONO, "line": 1.4}])

    # 中间互斥标记
    pill = rect(s, 6.42, 3.38, 0.5, 0.6, fill=NAVY, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.3)
    textbox(s, 6.42, 3.5, 0.5, 0.36,
            [{"t": "互斥", "size": 9.5, "bold": True, "color": WHITE, "align": PP_ALIGN.CENTER}])

    # 三种事故
    accidents = [
        ("可信度", "消费者看到 findings，分不清这份报告来自一次成功执行，还是崩了一半的残次品"),
        ("状态语义", "一次成功的检测，因为发现了问题被标成 FAILED"),
        ("重试策略", "系统错误要按类型决定重试还是修环境；固定输入下的 MD 只能改依赖声明"),
    ]
    for i, (t, d) in enumerate(accidents):
        x = 0.62 + i * 4.1
        card(s, x, 4.98, 3.84, 1.36, fill=PANEL)
        textbox(s, x + 0.24, 5.1, 3.4, 0.3,
                [{"t": f"混在一起的代价 · {t}", "size": 10.5, "bold": True, "color": NAVY_SOFT}])
        textbox(s, x + 0.24, 5.42, 3.4, 0.84,
                [{"t": d, "size": 9.8, "color": MUTED, "line": 1.35}])

    textbox(s, 0.62, 6.6, 12.1, 0.3,
            [{"t": "落地：契约里有一条互斥不变量，校验脚本断言 error 与 findings 不得同现，反例落盘在 contracts/negative/。",
              "size": 10, "color": MUTED}])
    return s


def slide_engineering(prs):
    s = frame(prs, 5, *C.SLIDE_TITLES[5])
    # 左：make all 五步（注释放在卡片内）
    card(s, 0.62, 1.78, 6.1, 4.9, fill=PANEL)
    textbox(s, 0.88, 1.92, 5.5, 0.3,
            [{"t": "make all —— 一条命令，五步，产物落同一个时间戳目录", "size": 11.5, "bold": True,
              "color": INK}])
    steps = [("doctor", "环境自检", "env.json"), ("build", "构建镜像", "build.log、image.json"),
             ("test", "容器内单测", "test.log"), ("smoke", "E3 样例冒烟", "smoke.json"),
             ("scan", "密钥扫描", "secret-scan.txt")]
    for i, (cmd, desc, out) in enumerate(steps):
        y = 2.36 + i * 0.66
        if i < 4:
            rect(s, 1.03, y + 0.15, 0.025, 0.5, fill=LINE)
        rect(s, 0.96, y, 0.16, 0.16, fill=TEAL, shape=MSO_SHAPE.OVAL)
        textbox(s, 1.28, y - 0.05, 1.15, 0.3,
                [{"t": cmd, "size": 11, "bold": True, "color": TEAL, "font": MONO}])
        textbox(s, 2.48, y - 0.05, 2.55, 0.3,
                [{"t": desc, "size": 10.5, "color": INK}])
        textbox(s, 4.86, y - 0.04, 1.78, 0.3,
                [{"t": out, "size": 8.5, "color": MUTED, "font": MONO}])

    rect(s, 0.9, 5.66, 5.5, 0.012, fill=LINE)
    textbox(s, 0.9, 5.78, 5.55, 0.9,
            [{"t": "复现措施与边界", "size": 9.5, "bold": True, "color": TEAL, "line": 1.2},
             {"t": "基础镜像按 digest 固定，Python 依赖带哈希锁；apt 包未锁版本，"
                   "toolchain.lock 只是安装后的记录。密钥扫描覆盖工作区、历史与镜像层。", "size": 9.4, "color": MUTED, "line": 1.35}])

    # 右：测试与 CI
    card(s, 6.95, 1.78, 5.77, 2.62, fill=WHITE, line=LINE, lw=0.9)
    textbox(s, 7.18, 1.9, 5.3, 0.3,
            [{"t": "测试四层，逐层加严", "size": 12, "bold": True, "color": INK}])
    layers = [("单元", "解析器 · 路径归一化 · 图差分"), ("契约", "跨服务字段、错误码与产物哈希"),
              ("集成", "相邻服务真实产物交接"), ("端到端", "仓库 → 报告 → 补丁 → 复检")]
    for i, (t, d) in enumerate(layers):
        y = 2.3 + i * 0.52
        card(s, 7.18, y, 1.05, 0.42, fill=PANEL2)
        textbox(s, 7.18, y + 0.1, 1.05, 0.26,
                [{"t": t, "size": 9.5, "bold": True, "color": NAVY_SOFT, "align": PP_ALIGN.CENTER}])
        textbox(s, 8.35, y + 0.1, 4.2, 0.26,
                [{"t": d, "size": 9.8, "color": MUTED}])

    card(s, 6.95, 4.56, 5.77, 0.94, fill=AMBER_L)
    textbox(s, 7.18, 4.66, 5.3, 0.9,
            [{"t": "变异检验：故意把实现改坏，看测试会不会红", "size": 10.8, "bold": True, "color": AMBER,
              "line": 1.2},
             {"t": "E8–E10 三处、E11 三处变异全部被捕获，说明这些断言确实起作用。", "size": 9.8,
              "color": INK, "line": 1.3}])

    card(s, 6.95, 5.62, 5.77, 1.06, fill=PANEL)
    textbox(s, 7.18, 5.72, 5.35, 0.9,
            [{"t": "CI 三次真实运行", "size": 10.8, "bold": True, "color": INK, "line": 1.2},
             {"t": "正常 push ✓  ·  注入失败 fail_demo ✗（第 8 步）  ·  恢复 ✓。第三次的失败是主动注入的，"
                   "用来验证门禁会拦。", "size": 9.3, "color": MUTED, "line": 1.3}])
    return s


def slide_e10(prs):
    s = frame(prs, 9, *C.SLIDE_TITLES[9])
    rows = [
        ["变化场景", "复用", "刷新", "发现集合", "全量 / 增量"],
        ["unchanged", "2", "0", "MD config.h、RD unused.h", ("5.86×", GREEN, True)],
        ["body", "2", "0", "同 unchanged", ("5.72×", GREEN, True)],
        ["include", "0", "2", "+ MD extra.h", ("0.98×", MUTED, False)],
        ["declaration", "2", "0", "仅 RD unused.h", ("5.81×", GREEN, True)],
        ["flags", "0", "2", "仅 RD unused.h", ("1.00×", MUTED, False)],
        ["header", "0", "2", "仅 RD unused.h", ("0.99×", MUTED, False)],
    ]
    table(s, 0.62, 1.78, 8.55, rows, [1.6, 0.7, 0.7, 3.4, 1.5], row_h=0.55, head_h=0.46, size=10.5)

    # 右侧结论
    card(s, 9.42, 1.78, 3.3, 1.42, fill=GREEN_L)
    textbox(s, 9.64, 1.88, 2.9, 1.2,
            [{"t": "30 / 30", "size": 26, "bold": True, "color": GREEN, "line": 1.0},
             {"t": "行 equal = True", "size": 10.5, "color": INK, "line": 1.2},
             {"t": "MATRIX_PASS", "size": 9.5, "bold": True, "color": GREEN, "font": MONO}])

    card(s, 9.42, 3.36, 3.3, 1.68, fill=PANEL)
    textbox(s, 9.64, 3.46, 2.9, 1.5,
            [{"t": "比的是完整三元组", "size": 11, "bold": True, "color": INK, "line": 1.2},
             {"t": "每个目标的依赖集合 + 声明图 + 发现集合。", "size": 9.5, "color": MUTED, "line": 1.35},
             {"t": "只比条数会漏：MD 从 config.h 换成 extra.h，条数都是 1。", "size": 9.5,
              "color": MUTED, "line": 1.35}])

    card(s, 9.42, 5.2, 3.3, 1.4, fill=AMBER_L)
    textbox(s, 9.64, 5.3, 2.9, 1.25,
            [{"t": "代价照实记", "size": 11, "bold": True, "color": AMBER, "line": 1.2},
             {"t": "复用 5.8×，刷新 1.0×：配置一变就全刷，收益归零。", "size": 9.5, "color": INK,
              "line": 1.3},
             {"t": "样例仅两个目标、10 ms 量级，倍数不可外推。", "size": 9.5, "color": MUTED,
              "line": 1.3}])

    textbox(s, 0.62, 5.86, 8.6, 0.5,
            [{"t": "6 类变化 × 5 次重复，增量结果与全量结果逐项比对；刷新场景加速比 ≈ 1.0 是保守刷新策略的直接代价。",
              "size": 9.5, "color": MUTED, "line": 1.3}])
    return s


def slide_e13(prs):
    s = frame(prs, 15, *C.SLIDE_TITLES[15])
    rows = [
        ["用例", "内容", "结果"],
        ["C1 A→B", "检测 B10 项目", ("通过 · 103 产物", GREEN, True)],
        ["C1 B→A", "B10 消费并复跑 A 报告", ("通过 · 5106×2", GREEN, False)],
        ["C2", "用旧报告", ("通过 · STALE_REPORT", GREEN, False)],
        ["C3", "改字节沿用旧哈希", ("通过 · ARTIFACT_HASH_MISMATCH", GREEN, False)],
        ["C4", "超时", ("部分 · 终止时刻未证", AMBER, False)],
        ["C5", "两个错误补丁", ("通过 · rollback=true", GREEN, False)],
        ["C6", "运行日志假 Key", ("通过 · hits = 0", GREEN, False)],
        ["C7", "失败隔离", ("通过 · 5089 产物哈希匹配", GREEN, False)],
        ["C8", "幂等冲突", ("通过 · 202/202/409", GREEN, False)],
    ]
    table(s, 0.62, 1.74, 7.35, rows, [1.05, 2.55, 3.4], row_h=0.34, head_h=0.4, size=9.2)

    # 右：三个未知项目
    card(s, 8.2, 1.74, 4.52, 2.42, fill=NAVY)
    textbox(s, 8.44, 1.86, 4.0, 0.55,
            [{"t": "教师临时发放的三个项目", "size": 11.5, "bold": True, "color": WHITE, "line": 1.2},
             {"t": "开发阶段从未公开", "size": 9, "color": RGBColor(0x8F, 0xA6, 0xC2)}])
    for i, (n, up) in enumerate([("H1 jsmn", "zserge/jsmn"), ("H2 inih", "benhoyt/inih"),
                                 ("H3 tiny-AES-c", "kokke/tiny-AES-c")]):
        y = 2.4 + i * 0.58
        textbox(s, 8.44, y, 1.75, 0.26,
                [{"t": n, "size": 9.8, "bold": True, "color": WHITE}])
        textbox(s, 8.44, y + 0.24, 2.05, 0.24,
                [{"t": up, "size": 7.8, "color": RGBColor(0x8F, 0xA6, 0xC2), "font": MONO}])
        textbox(s, 10.5, y + 0.02, 2.1, 0.44,
                [{"t": "五阶段 ✓", "size": 9.2, "bold": True, "color": RGBColor(0x7E, 0xD2, 0xA8)},
                 {"t": "177 产物", "size": 7.8, "color": RGBColor(0x8F, 0xA6, 0xC2)}])

    card(s, 8.2, 4.26, 4.52, 2.06, fill=PANEL)
    textbox(s, 8.44, 4.36, 4.05, 1.9,
            [{"t": "B10 回执核验", "size": 10.5, "bold": True, "color": TEAL, "line": 1.2},
             {"t": "22706 条 SHA256 全部匹配，四次运行 20326 个产物逐项核对。", "size": 9.2,
              "color": INK, "line": 1.35},
             {"t": "原始候选超时后换源，四次成功；补丁 SHA256 相同。", "size": 9.2, "color": MUTED,
              "line": 1.35},
             {"t": "运行基线加补丁可逐字节重建。", "size": 9.2, "color": MUTED, "line": 1.35},
             {"t": "未核验：各 image_id 内容是否等价，B10 基线与合并提交的完整 SHA。", "size": 8.8,
              "color": AMBER, "line": 1.3}])

    card(s, 0.62, 5.36, 7.35, 0.92, fill=AMBER_L)
    rect(s, 0.62, 5.36, 0.06, 0.92, fill=AMBER)
    textbox(s, 0.88, 5.46, 6.95, 0.78,
            [{"t": "门禁结论：部分通过", "size": 11.5, "bold": True, "color": AMBER, "line": 1.2},
             {"t": "C4 保留为部分完成，其余按通过记；缺的一项能指名到责任方与条件。", "size": 9.5,
              "color": INK, "line": 1.3}])

    textbox(s, 0.62, 6.4, 7.4, 0.42,
            [{"t": "C7 细节：B10 错误 base 请求失败后正常请求成功，两个 job 与 trace 独立，5089 个成功产物哈希匹配。",
              "size": 8.6, "color": MUTED, "line": 1.25}])
    return s


def slide_e14(prs):
    s = frame(prs, 16, *C.SLIDE_TITLES[16])
    svc = [("buildchecker", "18081"), ("echecker", "18082"), ("draft", "18083"), ("mdfixer", "18084")]
    for i, (n, port) in enumerate(svc):
        x = 0.62 + i * 1.72
        card(s, x, 1.78, 1.58, 1.16, fill=NAVY if n == "draft" else PANEL)
        textbox(s, x + 0.14, 1.9, 1.3, 0.3,
                [{"t": n, "size": 9.5, "bold": True, "color": WHITE if n == "draft" else INK,
                  "font": MONO}])
        textbox(s, x + 0.14, 2.22, 1.3, 0.28,
                [{"t": f":{port}", "size": 8.5,
                  "color": RGBColor(0x8F, 0xA6, 0xC2) if n == "draft" else MUTED, "font": MONO}])
        textbox(s, x + 0.14, 2.52, 1.32, 0.28,
                [{"t": "healthy ✓", "size": 8.5, "bold": True,
                  "color": RGBColor(0x7E, 0xD2, 0xA8) if n == "draft" else GREEN}])

    card(s, 7.5, 1.78, 5.22, 1.16, fill=PANEL)
    textbox(s, 7.74, 1.86, 4.85, 1.0,
            [{"t": "编排约束与服务边界", "size": 9.5, "bold": True, "color": TEAL, "line": 1.15},
             {"t": "四个独立进程，只经 HTTP 契约通信；端口只绑本机；只有 draft 挂 docker.sock；"
                   "日志带 role / job_id / trace_id。", "size": 8.6, "color": MUTED, "line": 1.28}])

    rows = [
        ["运行", "状态", "产物"],
        ["固定样例五阶段", ("SUCCEEDED", GREEN, True), "162（与教师彩排一致）"],
        ["G10 真实项目 C0→C1", ("SUCCEEDED", GREEN, True), "153"],
        ["B10 子目录项目（subdir 接入）", ("SUCCEEDED", GREEN, True), "5167（含对方历史证据）"],
        ["超时注入 build_timeout=0.01", ("FAILED · TIMEOUT", RED, True), "36"],
        ["恢复（原时限、新目录）", ("SUCCEEDED", GREEN, True), "162"],
    ]
    table(s, 0.62, 3.14, 12.1, rows, [4.6, 2.5, 4.4], row_h=0.37, head_h=0.38, size=9.8)



    cards = [
        ("超时之后查什么", "没有匹配的 docker build 客户端残留；四个容器仍是 healthy；未多出容器。", TEAL),
        ("修复补丁可验证", "五项全 true：可应用、可构建、可测试、头文件改动生效、无剩余缺失；recheck 后 remaining_missing=0。", GREEN),
        ("失败不影响后续任务", "超时与恢复是两个不同的 job_id 与 trace_id，恢复跑在全新目录。", AMBER),
    ]
    for i, (t, d, color) in enumerate(cards):
        x = 0.62 + i * 4.1
        card(s, x, 5.6, 3.84, 1.2, fill=PANEL)
        rect(s, x, 5.6, 3.84, 0.05, fill=color)
        textbox(s, x + 0.24, 5.7, 3.4, 0.28,
                [{"t": t, "size": 10.8, "bold": True, "color": INK}])
        textbox(s, x + 0.24, 5.92, 3.42, 0.82,
                [{"t": d, "size": 8.8, "color": MUTED, "line": 1.3}])
    return s


def slide_lessons(prs):
    s = frame(prs, 14, *C.SLIDE_TITLES[14])
    # 案例 1
    card(s, 0.62, 1.76, 12.1, 2.04, fill=PANEL)
    rect(s, 0.62, 1.76, 0.06, 2.04, fill=TEAL)
    textbox(s, 0.9, 1.88, 4.0, 0.3,
            [{"t": "问题 1 · 镜像源 403 挡住建构建", "size": 12.5, "bold": True, "color": INK}])
    textbox(s, 0.9, 2.22, 11.5, 0.3,
            [{"t": "三个教师项目 + 一等样例在 apt 阶段 exit 100：mirrors.tuna.tsinghua.edu.cn 返回 403 Forbidden（IP 段地域拦截）。",
              "size": 10, "color": MUTED, "line": 1.25}])
    steps = [("现象", "DRAFT_FAILED，iter-02 构建 exit code 100"),
             ("定位", "curl 状态码 403；nju / aliyun / ustc 均 200"),
             ("处理", "另存候选，只换镜像源一行，其余指令逐字保留"),
             ("验证", "三项五阶段通过；前后 SHA 都记录")]
    for i, (t, d) in enumerate(steps):
        x = 0.9 + i * 2.95
        textbox(s, x, 2.66, 2.75, 0.26,
                [{"t": t, "size": 9, "bold": True, "color": TEAL}])
        textbox(s, x, 2.92, 2.75, 0.72,
                [{"t": d, "size": 9.2, "color": INK, "line": 1.3}])
    textbox(s, 0.9, 3.5, 11.4, 0.26,
            [{"t": "没动教师发的原件 —— 原件是什么、改了什么、为什么改，三件事都能复核。", "size": 9.2,
              "color": MUTED}])

    # 案例 2
    card(s, 0.62, 4.0, 12.1, 2.06, fill=NAVY)
    textbox(s, 0.9, 4.12, 5.6, 0.3,
            [{"t": "问题 2 · 边界怎么守", "size": 12.5, "bold": True, "color": WHITE}])
    textbox(s, 0.9, 4.46, 5.4, 0.28,
            [{"t": "两处没有改，一处按新证据改了。", "size": 10, "color": RGBColor(0xC3, 0xD2, 0xE4)}])
    tempts = [("✕", "改 validate() 里写死的宏名", "门禁被放松，检查失去意义"),
              ("✕", "改 B 组被考察的 main.c", "被测缺陷被抹掉，等于改题目"),
              ("✓", "C1 早期只有单侧证据", "如实写单侧，B10 回执核验后才改双向")]
    for i, (mark, a, b) in enumerate(tempts):
        y = 4.78 + i * 0.44
        color = RGBColor(0xE0, 0x8A, 0x93) if mark == "✕" else RGBColor(0x7E, 0xD2, 0xA8)
        textbox(s, 0.9, y, 0.3, 0.3, [{"t": mark, "size": 11, "bold": True, "color": color}])
        textbox(s, 1.2, y, 4.9, 0.3, [{"t": a, "size": 10, "color": WHITE}])
        textbox(s, 6.2, y, 3.5, 0.3, [{"t": b, "size": 9.2, "color": RGBColor(0x8F, 0xA6, 0xC2)}])

    rect(s, 9.95, 4.62, 0.03, 1.3, fill=RGBColor(0x3A, 0x4F, 0x6B))
    textbox(s, 10.2, 4.66, 2.35, 1.3,
            [{"t": "判断依据", "size": 12, "bold": True, "color": WHITE, "line": 1.2},
             {"t": "有没有证据支持这个结论。有就写有，没有就先空着。", "size": 9.5,
              "color": RGBColor(0xC3, 0xD2, 0xE4), "line": 1.35}])
    textbox(s, 0.62, 6.28, 12.1, 0.3,
            [{"t": "同一个 403 现象在本地构建、CI runner、教师三个项目上各出现一次，根因相同但分属三个文件，逐个记成缺陷。",
              "size": 9.5, "color": MUTED}])
    return s


def slide_closing(prs):
    s = frame(prs, 18, *C.SLIDE_TITLES[18])
    # 左：未完成
    card(s, 0.62, 1.76, 6.1, 3.3, fill=RED_L)
    rect(s, 0.62, 1.76, 6.1, 0.06, fill=RED)
    textbox(s, 0.88, 1.9, 5.6, 0.3,
            [{"t": "未完成项与原因", "size": 12.5, "bold": True, "color": RED}])
    left = [("v0.9-rc 未发布", "门禁未整体判定；手册规定未完成不得宣布 RC"),
            ("C4 精确终止时刻未证明", "客户端超时与事后检查已归档，验收待教师判定"),
            ("教师隐藏测试未执行", "需教师在目标提交上组织"),
            ("e13e14.yml 未进入 main", "main 的三项既有 CI 已通过，这条工作流没有运行记录")]
    for i, (a, b) in enumerate(left):
        y = 2.28 + i * 0.68
        textbox(s, 0.88, y, 5.6, 0.26,
                [{"t": a, "size": 10.5, "bold": True, "color": INK}])
        textbox(s, 0.88, y + 0.24, 5.6, 0.4,
                [{"t": b, "size": 9, "color": MUTED, "line": 1.25}])

    # 右：体会
    card(s, 6.95, 1.76, 5.77, 3.3, fill=GREEN_L)
    rect(s, 6.95, 1.76, 5.77, 0.06, fill=GREEN)
    textbox(s, 7.2, 1.9, 5.3, 0.3,
            [{"t": "几点体会", "size": 12.5, "bold": True, "color": GREEN}])
    refl = ["门禁能挡住什么，比它能放行什么更重要。",
            "失败证据比成功证据更能说明系统可靠，超时之后查残留客户端比看容器还活着有信息量。",
            "结论要能追到锚点：MD 指到 openat 行号，RD 指到声明行号。",
            "拆成四个容器之后，报告传递的哈希校验这类问题才暴露出来。"]
    textbox(s, 7.2, 2.3, 5.3, 2.6,
            [{"t": r, "size": 10.2, "color": INK, "bullet": True, "bcolor": GREEN, "after": 12,
              "line": 1.4} for r in refl])

    # 底部
    rect(s, 0.62, 5.34, 12.1, 1.02, fill=NAVY)
    textbox(s, 0.95, 5.44, 11.5, 0.84,
            [{"t": "十四个实验做下来，检测链能跑、能核、能复现；没做完的四项已标明责任方和条件。",
              "size": 13.5, "bold": True, "color": WHITE, "line": 1.35},
             {"t": "谢谢各位，欢迎提问。", "size": 11, "color": RGBColor(0xC3, 0xD2, 0xE4),
              "line": 1.3, "before": 2}])
    textbox(s, 0.62, 6.56, 12.1, 0.3,
            [{"t": "仓库：" + C.REPO, "size": 10, "color": MUTED}])
    return s


def slide_collab(prs):
    s = frame(prs, 11, *C.SLIDE_TITLES[11])
    for i, (name, sid, role, item) in enumerate(C.MEMBERS):
        x = 0.62 + i * 4.0
        card(s, x, 1.78, 3.84, 1.36, fill=PANEL)
        rect(s, x, 1.78, 3.84, 0.055, fill=TEAL)
        textbox(s, x + 0.26, 1.94, 3.3, 0.34,
                [{"t": name, "size": 15, "bold": True, "color": INK}])
        textbox(s, x + 0.26, 2.3, 3.3, 0.26,
                [{"t": sid, "size": 9, "color": MUTED, "font": MONO}])
        textbox(s, x + 0.26, 2.6, 3.34, 0.28,
                [{"t": role, "size": 10.8, "bold": True, "color": TEAL}])
        textbox(s, x + 0.26, 2.92, 3.34, 0.28,
                [{"t": item, "size": 8.8, "color": MUTED}])

    card(s, 0.62, 3.34, 5.95, 2.2, fill=WHITE, line=LINE, lw=0.9)
    textbox(s, 0.88, 3.46, 5.4, 0.28,
            [{"t": "版本管理与协作", "size": 11.5, "bold": True, "color": NAVY}])
    left = [
        "每人一条 student/<学号>/<阶段> 分支，改完开 PR，合并提交留在 main。",
        "合并记录：PR #11、#13、#14、#19、#20、#21；单人分支从 #7 起。",
        "关键提交：2e338f3（E8）、a9d8501（E9–E10）、3f21ee3（E11 契约测试）、2ff941d（E11–E12 定稿）。",
        "环境类改动（镜像源）单独提交，可单独回退，不混在功能提交里。",
    ]
    textbox(s, 0.88, 3.8, 5.45, 1.7,
            [{"t": t, "size": 9.3, "color": INK, "bullet": True, "bcolor": TEAL,
              "after": 7, "line": 1.3, "bindent": 0.22} for t in left])

    card(s, 6.77, 3.34, 5.95, 2.2, fill=WHITE, line=LINE, lw=0.9)
    textbox(s, 7.03, 3.46, 5.4, 0.28,
            [{"t": "缺陷跟踪与 AI 使用", "size": 11.5, "bold": True, "color": NAVY}])
    right = [
        "5 条缺陷：镜像源 403、Dockerfile.broken 不兼容、validate 写死 VALUE、orchestrate 要求 Dockerfile.broken、演示 Key 进仓库。",
        "每条都记现象、定位、处理、验证；没有单独建 Issue 编号，集中写在缺陷记录里。",
        "AI 使用按课程要求记在 AI_USAGE.md，生成范围与人工修改分开写。",
        "合并前看 PR 描述与 CI 结果，失败记录保留，不删。",
    ]
    textbox(s, 7.03, 3.8, 5.45, 1.7,
            [{"t": t, "size": 9.3, "color": INK, "bullet": True, "bcolor": AMBER,
              "after": 7, "line": 1.3, "bindent": 0.22} for t in right])
    card(s, 0.62, 5.7, 12.1, 0.62, fill=NAVY)
    textbox(s, 0.9, 5.82, 11.6, 0.4,
            [{"t": "每个人有一条个人分支和一份个人报告，答辩时可以逐项对到提交与 PR。",
              "size": 10.5, "bold": True, "color": WHITE}])
    return s


def slide_repro(prs):
    s = frame(prs, 17, *C.SLIDE_TITLES[17])
    card(s, 0.62, 1.78, 6.9, 4.75, fill=NAVY)
    textbox(s, 0.9, 1.92, 6.2, 0.28,
            [{"t": "服务器上按这个顺序跑", "size": 11, "bold": True, "color": RGBColor(0x7E, 0xC7, 0xD2)}])
    steps = [
        ("docker compose -f labs/e13e14/compose.yaml up -d",
         "四个角色十秒内 healthy，端口 18081–18084"),
        ("python3 labs/e13e14/orchestrate.py\n      --request data/e14-real-c1.json --out work/run-01",
         "五阶段齐全，SUCCEEDED，153 个产物"),
        ("python3 run_e11e12.py test",
         "契约测试全过，末行 OK，几秒出结果"),
    ]
    y = 2.24
    for cmd, expect in steps:
        textbox(s, 0.9, y, 6.35, 0.56,
                [{"t": "$ " + cmd, "size": 8.4, "color": WHITE, "font": MONO, "line": 1.25}])
        textbox(s, 1.15, y + 0.58, 6.1, 0.24,
                [{"t": "→ " + expect, "size": 8.6, "color": RGBColor(0x9F, 0xB4, 0xCC)}])
        y += 1.12

    card(s, 7.72, 1.78, 5.0, 4.75, fill=PANEL)
    textbox(s, 7.96, 1.9, 4.5, 0.28,
            [{"t": "环境与已知限制", "size": 11, "bold": True, "color": NAVY}])
    env = [
        ("环境", "Ubuntu 22.04 / 2 vCPU / 3.5 GiB；镜像按 digest 固定，依赖用带哈希的锁文件。"),
        ("范围", "单个 Make 进程、显式规则、CFLAGS 白名单、双源码 profile。"),
        ("权限", "strace 需要 SYS_PTRACE；只有 draft 容器挂 Docker socket。"),
        ("网络", "本机访问清华镜像源返回 403，需换源后重跑，原件不动。"),
    ]
    for i, (k, v) in enumerate(env):
        yy = 2.3 + i * 0.86
        textbox(s, 7.96, yy, 4.4, 0.24,
                [{"t": k, "size": 9, "bold": True, "color": TEAL}])
        textbox(s, 7.96, yy + 0.24, 4.45, 0.55,
                [{"t": v, "size": 8.8, "color": INK, "line": 1.3}])
    return s

def quad(slide, items, top=1.8, height=1.42, gap=0.18, left=0.62, width=5.95):
    for i, (title, body, accent) in enumerate(items):
        col, row = i % 2, i // 2
        x = left + col * (width + 0.2)
        y = top + row * (height + gap)
        card(slide, x, y, width, height, fill=PANEL)
        rect(slide, x, y, 0.055, height, fill=accent)
        textbox(slide, x + 0.28, y + 0.16, width - 0.45, 0.3,
                [{"t": title, "size": 11.8, "bold": True, "color": INK}])
        textbox(slide, x + 0.28, y + 0.56, width - 0.45, height - 0.68,
                [{"t": body, "size": 9.6, "color": MUTED, "line": 1.35}])


def slide_position(prs):
    s = frame(prs, 3, *C.SLIDE_TITLES[3])
    svc = [("DRAFT", "B10", False), ("BuildChecker", "A 组", True),
           ("EChecker", "A 组", True), ("MDFixer", "B10", False)]
    for i, (name, owner, mine) in enumerate(svc):
        x = 0.62 + i * 3.0
        card(s, x, 1.72, 2.72, 0.9, fill=NAVY if mine else PANEL)
        textbox(s, x + 0.2, 1.84, 2.3, 0.28,
                [{"t": name, "size": 11.5, "bold": True, "color": WHITE if mine else INK}])
        textbox(s, x + 0.2, 2.16, 2.3, 0.26,
                [{"t": owner, "size": 8.5,
                  "color": RGBColor(0x7E, 0xC7, 0xD2) if mine else MUTED}])
        if i < 3:
            textbox(s, x + 2.76, 2.02, 0.26, 0.3,
                    [{"t": "→", "size": 15, "bold": True, "color": TEAL, "align": PP_ALIGN.CENTER}])

    textbox(s, 0.62, 2.74, 12.1, 0.28,
            [{"t": "我们交付左边两环：全量检测建真实基线，增量检测报提交间的变化。E1–E4 骨架，E5–E7 全量，E8–E10 增量，E11–E14 集成发布。",
              "size": 9.5, "color": MUTED}])

    cols = [
        ("已完成", GREEN, GREEN_L, [
            "A 轨 E8–E14 全部跑通，含四容器、五阶段、故障注入、子目录接入",
            "E13 七项通过，C1 已是双向，B10 回执核验完毕",
            "教师三个未知项目五阶段通过",
            "main 三项 CI 全绿（run 44738956838），四容器步骤 success",
        ]),
        ("部分完成", AMBER, AMBER_L, [
            "C4 终止时刻已实测：SIGKILL，4.3 ms 回收，0.1 s 无残留",
            "daemon 侧终止不可观测，以无残留作替代证据",
        ]),
        ("未完成", RED, RED_L, [
            "v0.9-rc 待发布：只差隐藏测试与 daemon 侧判定",
            "教师验收项（隐藏测试、C4 判定）尚未执行",
        ]),
    ]
    for i, (title, color, bg, items) in enumerate(cols):
        x = 0.62 + i * 4.1
        card(s, x, 3.1, 3.84, 2.95, fill=bg)
        rect(s, x, 3.1, 3.84, 0.06, fill=color)
        textbox(s, x + 0.26, 3.3, 3.3, 0.3,
                [{"t": title, "size": 12, "bold": True, "color": color}])
        textbox(s, x + 0.26, 3.6, 3.36, 2.4,
                [{"t": it, "size": 9.6, "color": INK, "bullet": True, "bcolor": color,
                  "after": 8, "line": 1.32, "bindent": 0.22} for it in items])

    card(s, 0.62, 6.16, 12.1, 0.5, fill=NAVY)
    textbox(s, 0.9, 6.24, 11.6, 0.36,
            [{"t": "所以对外只说部分通过，不说通过。",
              "size": 11, "bold": True, "color": WHITE}])
    return s


def slide_incident_env(prs):
    s = frame(prs, 6, *C.SLIDE_TITLES[6])
    rows = [
        ["层次", "现象", "处置", "留痕"],
        ["镜像拉取", "Docker Hub 直连超时，镜像下不来", "从镜像站拉同一 digest 后使用", "digest 与模板逐位一致"],
        ["apt 源", "清华源返回 403；官方源约 60 KB/s，83 MB 的 build-essential 必然超 600 s",
         "另存候选只换一行源，其余指令逐字保留", "原件未动，前后 SHA 都记录"],
        ["容器写入", "服务 UID 与宿主快照的所有权不一致，首次启动写不进去",
         "把服务 UID 对齐宿主快照", "提交 aedfec9"],
        ["证据留存", "失败后原地重跑会覆盖旧目录，证据就没了",
         "每次换新输出目录，失败目录原样保留", "work/<时间戳>/ 不复用"],
        ["换行符", "Windows 侧提交的文档是 CRLF，对方按 SHA256SUMS 核验对不上",
         "加 .gitattributes 强制 LF，归一化后重算哈希", "提交 83e785e / 25df8d7"],
    ]
    table(s, 0.62, 1.74, 12.1, rows, [1.5, 5.2, 3.5, 2.9], row_h=0.62, head_h=0.4, size=9.2)

    card(s, 0.62, 5.3, 12.1, 1.08, fill=PANEL)
    textbox(s, 0.9, 5.4, 11.6, 0.9,
            [{"t": "五条里四条是环境、一条是流程，都不是算法问题，但每一次都真实挡住了整条链。", "size": 10.5, "bold": True,
              "color": INK, "line": 1.3},
             {"t": "处置的共同点：只改环境，不动被测对象；改了什么、原件是什么、为什么改，三件事都能复核。",
              "size": 9.6, "color": MUTED, "line": 1.35, "before": 2}])
    return s


def slide_incident_version(prs):
    s = frame(prs, 10, *C.SLIDE_TITLES[10])
    card(s, 0.62, 1.74, 6.1, 2.92, fill=PANEL)
    textbox(s, 0.88, 1.88, 5.6, 0.3,
            [{"t": "发生了什么", "size": 11.5, "bold": True, "color": NAVY}])
    steps = [
        ("1", "写 E13 文档时，把 C6 的演示 Key 字面量抄进了 Markdown。"),
        ("2", "push 之后，仓库自带的 secret_scan 在 CI 第 5 步拦下，exit 1。"),
        ("3", "改占位符、把教师手册副本移出仓库，两个分支做历史改写。"),
        ("4", "force-push 后 SHA 全变，所有引用旧 SHA 的记录同步更新。"),
    ]
    for i, (n, t) in enumerate(steps):
        y = 2.2 + i * 0.62
        textbox(s, 0.9, y, 0.32, 0.3, [{"t": n, "size": 10, "bold": True, "color": TEAL, "font": MONO}])
        textbox(s, 1.26, y, 5.2, 0.62, [{"t": t, "size": 9.4, "color": INK, "line": 1.3}])

    card(s, 6.95, 1.74, 5.77, 2.92, fill=WHITE, line=LINE, lw=0.9)
    textbox(s, 7.2, 1.88, 5.3, 0.3,
            [{"t": "留下了什么", "size": 11.5, "bold": True, "color": NAVY}])
    textbox(s, 7.2, 2.28, 5.3, 2.6,
            [{"t": "改写历史之前先拉一条 backup 分支（仓库里还留着 backup/e13-8e2cd05）。",
              "size": 9.4, "color": INK, "bullet": True, "bcolor": AMBER, "after": 9, "line": 1.32},
             {"t": "环境类改动单独提交，不与功能混在一起，出错能整体回退。",
              "size": 9.4, "color": INK, "bullet": True, "bcolor": AMBER, "after": 9, "line": 1.32},
             {"t": "回退的代价要提前算：force-push 改的是 SHA，已经写进文档的引用全部失效。",
              "size": 9.4, "color": INK, "bullet": True, "bcolor": AMBER, "after": 9, "line": 1.32}])
    rect(s, 7.2, 4.02, 5.2, 0.012, fill=LINE)
    textbox(s, 7.2, 4.14, 5.25, 0.5,
            [{"t": "代价：历史改写不可逆，只能靠 backup 兜底；分支 SHA 全变，外部引用要跟着改。",
              "size": 8.8, "color": MUTED, "line": 1.3}])

    card(s, 0.62, 4.86, 12.1, 1.24, fill=AMBER_L)
    textbox(s, 0.9, 4.98, 11.6, 1.0,
            [{"t": "这不是一次手滑：扫描器拦得住提交，但拦不住已经写进文档的引用。", "size": 11, "bold": True,
              "color": AMBER, "line": 1.3},
             {"t": "真正的修复是把 Key 从文档里拿掉，并让占位符成为写文档的默认动作。",
              "size": 9.6, "color": INK, "line": 1.35, "before": 2}])
    return s


def slide_incident_collab(prs):
    s = frame(prs, 11, *C.SLIDE_TITLES[11])
    for i, (name, sid, role, _item) in enumerate(C.MEMBERS):
        x = 0.62 + i * 4.0
        card(s, x, 1.72, 3.84, 0.86, fill=PANEL)
        textbox(s, x + 0.24, 1.8, 3.4, 0.26,
                [{"t": name, "size": 11, "bold": True, "color": INK}])
        textbox(s, x + 0.24, 2.06, 3.4, 0.26,
                [{"t": role, "size": 9, "color": TEAL}])
        textbox(s, x + 0.24, 2.3, 3.4, 0.24,
                [{"t": sid, "size": 8, "color": MUTED, "font": MONO}])

    rows = [
        ["冲突点", "两边写法", "处置"],
        ["同一份 E13–E14 文档", "分支：把操作手册一并存档、保留演示 Key 字面量",
         ("保留 main 的脱敏版：占位符 + 手册移出仓库", GREEN, False)],
        ["PR 提交目标", "PR #20 合进的是中间分支 e13-handoff", ("由 PR #21 再送一次 main", AMBER, False)],
        ["本地与主干", "本地 main 停在旧提交，落后主干 23 个；全历史 8 次跨线合并，4 次是忘了先 pull",
         ("merge 回来后重跑 CI；此后提交前先 fetch", AMBER, False)],
    ]
    table(s, 0.62, 2.78, 12.1, rows, [2.5, 5.9, 3.7], row_h=0.62, head_h=0.4, size=9.2)

    card(s, 0.62, 5.42, 12.1, 0.95, fill=PANEL)
    textbox(s, 0.9, 5.52, 11.6, 0.78,
            [{"t": "冲突恰好落在安全相关的位置：一边留着演示 Key，一边是占位符。", "size": 10.5,
              "bold": True, "color": INK, "line": 1.3},
             {"t": "“合并了”不等于“进主干”，合并目标写错一次，就要多补一个 PR。",
              "size": 9.6, "color": MUTED, "line": 1.3}])
    return s


def slide_real_project(prs):
    s = frame(prs, 12, *C.SLIDE_TITLES[12])
    rows = [
        ["项目", "撞到什么", "处置", "结果"],
        ["教师发的三个未知项目\njsmn / inih / tiny-AES-c",
         "原样跑直接 UNSUPPORTED_PROJECT：profile 只认 main.c + helper.c 的双源码结构",
         "按 profile 适配，不动判定规则；镜像源另存一份", "各 177 产物，五阶段通过"],
        ["B10 的项目",
         "整个项目在 e3/fixtures/mdfixer 子目录里；CFLAGS 是 -I.，不在白名单",
         "加 subdir 支持；适配四项，业务代码一个字没改", "5167 产物，五阶段通过"],
        ["我们自己的真实项目",
         "没有 Dockerfile.broken，orchestrate 起步就报错",
         "追加一个只新增该文件的提交并打标签固定", "153 产物"],
    ]
    table(s, 0.62, 1.74, 12.1, rows, [2.35, 4.75, 3.85, 2.55], row_h=1.0, head_h=0.4, size=9.2)

    card(s, 0.62, 5.36, 12.1, 1.12, fill=PANEL)
    textbox(s, 0.9, 5.46, 11.6, 0.94,
            [{"t": "三个都不是算法错，是项目形状和算法假设对不上。", "size": 11, "bold": True,
              "color": INK, "line": 1.3},
             {"t": "处置的共同点：改适配层，不动判定规则；改了什么单独成文，业务代码保持原样。",
              "size": 9.6, "color": MUTED, "line": 1.35, "before": 2}])
    return s


def slide_extra(prs):
    s = frame(prs, 13, *C.SLIDE_TITLES[13])
    items = [
        ("每条结论带锚点", "MD 指到 trace 的文件、行号和 pid，RD 指到 make-db 的声明行。"
                        "复核的人不用信我们，直接翻那两行。", TEAL),
        ("比较前先投影", "只用 main.o、helper.o；链接目标 app 依赖的是 .o 而不是头文件，"
                     "混进来会让 MD/RD 判定错位。", NAVY_SOFT),
        ("RD 带作用域", "只说“当前构建配置下未观察到读取”，不说“永远不需要”。"
                    "条件编译下这两件事不一样。", AMBER),
        ("门禁要能红", "8 个 case 覆盖正常、构建失败、不支持、超时；其中一次主动注入失败，"
                   "让 CI 真的红一次。", GREEN),
    ]
    quad(s, items, top=1.76, height=1.5, gap=0.18, width=5.95)
    card(s, 0.62, 5.08, 12.1, 1.34, fill=PANEL)
    textbox(s, 0.9, 5.2, 11.6, 1.1,
            [{"t": "不是课程发包里的要求，是被追问“凭什么是这个结论”之后补上去的。",
              "size": 10, "bold": True, "color": INK, "line": 1.3},
             {"t": "另外四条：归因模型（Make 自己的读不算依赖）；错误 oracle 演示（4d838e5）；"
                   "STALE_REPORT 构造 6 种坏输入；B10 回执 22706 条哈希脚本核。", "size": 9.2,
              "color": MUTED, "line": 1.35, "before": 3}])
    return s


def slide_ai(prs):
    s = frame(prs, 14, *C.SLIDE_TITLES[14])
    card(s, 0.62, 1.72, 5.95, 2.2, fill=RED_L)
    rect(s, 0.62, 1.72, 5.95, 0.06, fill=RED)
    textbox(s, 0.88, 1.84, 5.4, 0.28,
            [{"t": "只看结论判断不了对错", "size": 11.5, "bold": True, "color": RED}])
    why = [
        "结论对，过程可能是错的；换个项目就漏。",
        "同样的错，在这一份样例上看不出来。",
        "验收要能复核，复核的只能是过程。",
    ]
    textbox(s, 0.88, 2.18, 5.45, 1.6,
            [{"t": t, "size": 9.4, "color": INK, "bullet": True, "bcolor": RED,
              "after": 7, "line": 1.32, "bindent": 0.22} for t in why])

    card(s, 6.77, 1.72, 5.95, 2.2, fill=GREEN_L)
    rect(s, 6.77, 1.72, 5.95, 0.06, fill=GREEN)
    textbox(s, 7.03, 1.84, 5.4, 0.28,
            [{"t": "过程要留成能核对的东西", "size": 11.5, "bold": True, "color": GREEN}])
    how = [
        "命令与退出码：每条结论对应哪条命令、返回什么。",
        "日志尾部：apt 报错原文、构建 stderr、CI 第几步红。",
        "diff 与 SHA：改了哪一行，原件和改件的哈希。",
        "锚点：结论指回 trace 行号、make-db 行号。",
    ]
    textbox(s, 7.03, 2.18, 5.45, 1.6,
            [{"t": t, "size": 9.4, "color": INK, "bullet": True, "bcolor": GREEN,
              "after": 6, "line": 1.32, "bindent": 0.22} for t in how])

    card(s, 0.62, 4.08, 5.95, 2.1, fill=WHITE, line=LINE, lw=0.9)
    textbox(s, 0.88, 4.2, 5.4, 0.28,
            [{"t": "过程对不上就不采纳", "size": 11, "bold": True, "color": NAVY}])
    reject = [
        "直接改 Dockerfile 换源并合 main：破坏与分发包的逐字节一致。",
        "用 fail_demo 演示 CI 失败：那不是真实提交被门禁拦下。",
        "全局失效改按目标局部失效：手册规定的 refreshed 断言会失败。",
    ]
    textbox(s, 0.88, 4.54, 5.45, 1.55,
            [{"t": t, "size": 9.2, "color": INK, "bullet": True, "bcolor": AMBER,
              "after": 6, "line": 1.3, "bindent": 0.22} for t in reject])

    card(s, 6.77, 4.08, 5.95, 2.1, fill=PANEL)
    textbox(s, 7.03, 4.2, 5.4, 0.28,
            [{"t": "人保留的三件事", "size": 11, "bold": True, "color": NAVY}])
    keep = [
        "算法与判定：key 构成、失效粒度、MD/RD 规则，来自参考实现与手册。",
        "远端动作：push、PR、CI 由本人执行，AI 不登录服务器。",
        "结论：数字从 work/ 取；缺日志就写缺，不用推测补。",
    ]
    textbox(s, 7.03, 4.54, 5.45, 1.55,
            [{"t": t, "size": 9.2, "color": INK, "bullet": True, "bcolor": TEAL,
              "after": 6, "line": 1.3, "bindent": 0.22} for t in keep])

    textbox(s, 0.62, 6.36, 12.1, 0.28,
            [{"t": "三个人各有一份 AI_USAGE.md，记的是同一套口径：用了什么、拒了什么、过程留在哪。",
              "size": 9, "color": MUTED}])
    return s


def appendix(prs, idx, kicker, title, lines, caption, caption_sub, back):
    s = frame(prs, idx, kicker, title)
    card(s, 0.62, 1.72, 12.1, 3.72, fill=NAVY)
    paras = []
    for text, kind in lines:
        if kind == "cmd":
            paras.append({"t": text, "size": 13, "color": RGBColor(0x9F, 0xE6, 0xD8),
                          "font": MONO, "line": 1.35, "space": 6})
        elif kind == "result":
            paras.append({"t": text, "size": 15, "bold": True, "color": RGBColor(0xFF, 0xC8, 0x6B),
                          "font": MONO, "line": 1.3, "space": 8})
        else:
            paras.append({"t": text, "size": 11.5, "color": RGBColor(0xD7, 0xE0, 0xEC),
                          "font": MONO, "line": 1.35})
    textbox(s, 0.95, 1.92, 11.4, 3.35, paras, anchor=MSO_ANCHOR.TOP)

    card(s, 0.62, 5.6, 12.1, 0.92, fill=PANEL)
    rect(s, 0.62, 5.6, 0.06, 0.92, fill=TEAL)
    textbox(s, 0.92, 5.68, 11.6, 0.8,
            [{"t": caption, "size": 11.5, "bold": True, "color": INK, "line": 1.3},
             {"t": caption_sub, "size": 9.5, "color": MUTED, "line": 1.3, "before": 2}])

    textbox(s, 9.4, 6.66, 3.35, 0.26,
            [{"t": back, "size": 8.6, "color": MUTED, "align": PP_ALIGN.RIGHT}])
    return s


def slide_appendix_a(prs):
    lines = [
        ("$ python3 run_e7_a_gate.py --track A", "cmd"),
        ("  unit-tests                     PASS", "out"),
        ("  original-1  original-2  original-3   PASS", "out"),
        ("  fixed                          PASS", "out"),
        ("  build-failed                   PASS", "out"),
        ("  unsupported                    PASS", "out"),
        ("  timeout                        PASS", "out"),
        ("GATE_EXIT = 0", "result"),
    ]
    return appendix(prs, 19, *C.SLIDE_TITLES[19], lines,
                    "8 个 case 全部按预期判定，退出码 0",
                    "任何一个 case 判定不符，退出码就非 0，CI 随即变红。这就是 P5 说的“门禁要能红”的正面与反面。",
                    "回到 P5 · 工程")


def slide_appendix_b(prs):
    lines = [
        ("$ cat work/*/report/md-rd.json", "cmd"),
        ('{ "findings": [', "out"),
        ('    { "kind": "MISSING",   "target": "main.o",', "out"),
        ('      "file": "config.h",', "out"),
        ('      "evidence": "trace/t.17:580" },', "out"),
        ('    { "kind": "REDUNDANT", "target": "main.o",', "out"),
        ('      "file": "unused.h",', "out"),
        ('      "evidence": "make-db.txt 声明行",', "out"),
        ('      "scope": "default profile" } ] }', "out"),
        ("→ 1 条 MD，1 条 RD", "result"),
    ]
    return appendix(prs, 20, *C.SLIDE_TITLES[20], lines,
                    "两条结论，各自指回原始证据",
                    "MD 指到 trace 的具体行号与进程；RD 指到 make-db 的声明行，并带 scope 限定。复核的人不用信我们，翻那两行即可。",
                    "回到 P4 · 机制")


def slide_appendix_c(prs):
    lines = [
        ("$ cat work/e10-A-*/matrix/gate.json", "cmd"),
        ('{ "track": "A", "passed": true,', "out"),
        ('  "rows": 30, "equal": true }', "out"),
        ("", "out"),
        ("$ # 六类变化 × 五次重复，逐行比对三元组", "cmd"),
        ("复用 5.86×     刷新 1.00×", "result"),
    ]
    return appendix(prs, 21, *C.SLIDE_TITLES[21], lines,
                    "30 行相等，判定 MATRIX_PASS",
                    "比的是依赖集合、声明图、发现集合三者的组合，不是条数——只比条数会漏掉“MD 换了个文件、条数仍是 1”这种情况。",
                    "回到 P9 · 结果一")


def build(out_path):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide_cover(prs)
    slide_toc(prs)
    slide_position(prs)
    slide_mechanism(prs)
    slide_engineering(prs)
    slide_incident_env(prs)
    slide_reuse(prs)
    slide_contract(prs)
    slide_e10(prs)
    slide_incident_version(prs)
    slide_incident_collab(prs)
    slide_real_project(prs)
    slide_extra(prs)
    slide_ai(prs)
    slide_e13(prs)
    slide_e14(prs)
    slide_repro(prs)
    slide_closing(prs)
    slide_appendix_a(prs)
    slide_appendix_b(prs)
    slide_appendix_c(prs)

    # 讲稿写进备注：每页标出谁讲，交接页再标出下一句由谁接
    page_map, slide_speaker = {}, {}
    for page, title, text in C.SPEECH:
        speaker = C.SPEAKER_OF.get(page, "")
        for lbl in page.replace("P", "").split("–"):
            index = int(lbl)
            page_map.setdefault(index, []).append(f"〈{title}〉\n{text}")
            slide_speaker[index] = speaker

    for i, slide in enumerate(prs.slides, start=1):
        if i not in page_map:
            continue
        head = f"【{slide_speaker[i]} · 第 {i} 页】" if slide_speaker.get(i) else f"【附录 · 第 {i} 页】"
        body = "\n\n".join(page_map[i])
        text = head + "\n" + body
        if i in C.HANDOFFS:
            prev, nxt, line = C.HANDOFFS[i]
            text += (f"\n\n▶ 交棒：这页讲完 {prev} 结束，下一位 {nxt} 接——\n"
                     f"“{line}”")
        slide.notes_slide.notes_text_frame.text = text

    prs.save(out_path)
    print("saved", out_path, "slides:", len(prs.slides))
    return prs


if __name__ == "__main__":
    build(r"D:\Devops_G10\汇报材料\A10组_项目汇报.pptx")
