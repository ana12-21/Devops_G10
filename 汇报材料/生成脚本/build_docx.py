# -*- coding: utf-8 -*-
"""生成 A10 组期末汇报讲稿 DOCX：封面 + 时间轴 + 三段正文 + 证据索引 + 排练提示。"""
import io
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import content as C

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

NAVY = RGBColor(0x11, 0x1F, 0x35)
INK = RGBColor(0x1A, 0x24, 0x33)
MUTED = RGBColor(0x5E, 0x6A, 0x7B)
TEAL = RGBColor(0x0E, 0x6B, 0x7D)
AMBER = RGBColor(0x9A, 0x5B, 0x06)
GREEN = RGBColor(0x1C, 0x6B, 0x49)
RED = RGBColor(0xA3, 0x32, 0x3F)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "微软雅黑"
MONO = "Consolas"


# ------------------------------------------------------------------ 工具
def style_run(run, size=11, bold=False, color=INK, font=FONT, italic=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.name = font
    run.font.color.rgb = color
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), font)
    rFonts.set(qn("w:ascii"), font)
    rFonts.set(qn("w:hAnsi"), font)


def para(doc, text="", size=11, bold=False, color=INK, font=FONT, align=None,
         before=0, after=6, line=1.5, indent_first=0, left=0, keep=False):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if indent_first:
        pf.first_line_indent = Pt(indent_first)
    if left:
        pf.left_indent = Cm(left)
    if align is not None:
        p.alignment = align
    if keep:
        pf.keep_with_next = True
    if text:
        r = p.add_run(text)
        style_run(r, size, bold, color, font)
    return p


def rich_para(doc, pieces, size=11, align=None, before=0, after=6, line=1.5,
              left=0, indent_first=0, keep=False):
    """pieces: [(text, bold, color), ...]"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if left:
        pf.left_indent = Cm(left)
    if indent_first:
        pf.first_line_indent = Pt(indent_first)
    if align is not None:
        p.alignment = align
    if keep:
        pf.keep_with_next = True
    for text, bold, color in pieces:
        r = p.add_run(text)
        style_run(r, size, bold, color)
    return p


def fixed_table(table, widths):
    """关闭自动伸缩，按给定列宽固定，否则 Word/LibreOffice 会重算列宽导致错行。"""
    table.autofit = False
    tblPr = table._tbl.tblPr
    for tag in ("w:tblLayout",):
        for el in tblPr.findall(qn(tag)):
            tblPr.remove(el)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    total = sum(w.twips for w in widths)
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:type"), "dxa")
    tblW.set(qn("w:w"), str(total))
    grid = table._tbl.find(qn("w:tblGrid"))
    if grid is not None:
        for col, w in zip(grid.findall(qn("w:gridCol")), widths):
            col.set(qn("w:w"), str(w.twips))
    for row in table.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = w


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def cell_text(cell, text, size=9.5, bold=False, color=INK, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    r = p.add_run(text)
    style_run(r, size, bold, color)


def hrule(doc, color="D6DDE8", space_before=6, space_after=10):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    pPr.append(pbdr)
    return p


def section_label(doc, kicker, title, color=NAVY, new_page=False):
    p0 = para(doc, kicker, size=9, bold=True, color=TEAL, after=2, line=1.2)
    if new_page:
        p0.paragraph_format.page_break_before = True
    para(doc, title, size=17, bold=True, color=color, after=4, line=1.25)
    hrule(doc, space_before=2, space_after=12)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    style_run(run, 9, False, MUTED)


# ------------------------------------------------------------------ 内容
def cover(doc):
    for _ in range(3):
        para(doc, "", after=0, line=1.0)
    para(doc, "南京大学  ·  DevOps 2026 秋  ·  期末项目汇报", size=11, bold=True,
         color=TEAL, after=10)
    para(doc, "BuildChecker 增量依赖检测平台", size=26, bold=True, color=NAVY, after=4, line=1.25)
    para(doc, "项目汇报讲稿", size=20, bold=True, color=NAVY, after=10, line=1.2)
    para(doc, "从 Makefile 里「写错的一条依赖」，到四个容器跑通的候选版本",
         size=11.5, color=MUTED, after=24, line=1.5)

    table = doc.add_table(rows=4, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    widths = [Cm(4.2), Cm(11.4)]
    fixed_table(table, widths)
    rows = [
        ("汇报单位", "A10 组（第 10 组，A 轨道 BuildChecker + EChecker）"),
        ("项目", "BuildChecker 增量依赖检测平台（TSE BuildChecker + ISSTA EChecker）"),
        ("仓库", C.REPO),
        ("页数", "15 页幻灯片"),
    ]
    for i, (k, v) in enumerate(rows):
        cell_text(table.cell(i, 0), k, 10, True, TEAL)
        cell_text(table.cell(i, 1), v, 10, False, INK)

    para(doc, "", after=18, line=1.0)
    para(doc, "小组成员", size=10, bold=True, color=TEAL, after=6)

    t2 = doc.add_table(rows=4, cols=3)
    t2.style = "Table Grid"
    head = ["姓名", "学号", "负责内容"]
    widths2 = [Cm(3.2), Cm(3.0), Cm(9.4)]
    fixed_table(t2, widths2)
    for j, h in enumerate(head):
        cell_text(t2.cell(0, j), h, 9.5, True, WHITE)
        shade(t2.cell(0, j), "111F35")
    for i, (name, sid, role, _item) in enumerate(C.MEMBERS, start=1):
        cell_text(t2.cell(i, 0), name, 9.5, True, INK)
        cell_text(t2.cell(i, 1), sid, 9.5, False, INK)
        cell_text(t2.cell(i, 2), role, 9.5, False, INK)

    para(doc, "", after=0, line=1.0)
    para(doc, "2026 年 11 月", size=10, color=MUTED, before=16)


def body(doc):
    section_label(doc, "正文", "讲稿全文", new_page=True)

    para(doc, "分工与交接", size=11, bold=True, color=GREEN, after=4)
    table = doc.add_table(rows=4, cols=3)
    table.style = "Table Grid"
    widths = [Cm(3.4), Cm(3.0), Cm(10.2)]
    fixed_table(table, widths)
    for j, h in enumerate(["讲者", "负责页", "负责内容"]):
        cell_text(table.cell(0, j), h, 8.8, True, WHITE)
        shade(table.cell(0, j), "111F35")
    for i, (name, sid, role, labels) in enumerate(C.SPEAKER_BLOCKS, start=1):
        span = labels[0].replace("P", "") if len(labels) == 1 else \
            labels[0].replace("P", "").split("–")[0] + "–" + labels[-1].replace("P", "")
        cell_text(table.cell(i, 0), name, 9, True, INK)
        cell_text(table.cell(i, 1), f"P{span}", 9, False, MUTED)
        cell_text(table.cell(i, 2), role, 9, False, INK)
        if i % 2 == 0:
            for j in range(3):
                shade(table.cell(i, j), "F7F9FC")

    para(doc, "两个交接点：P6 讲完由杨宗乔接，P10 讲完由秦林炜接。交接语写在各节末尾，下一句就是接的人开口。",
         size=9.5, color=MUTED, before=6, after=10, line=1.5)

    for si, (page, title, text) in enumerate(C.SPEECH):
        end_slide = int(page.replace("P", "").split("–")[-1])
        speaker = C.SPEAKER_OF.get(page, "")
        rich_para(doc, [
            (f"P{page[1:]}", True, TEAL),
            ("　", False, MUTED),
            (title, True, NAVY),
            ("　·　", False, MUTED),
            (speaker, False, AMBER),
        ], size=12, before=6 if si == 0 else 18, after=6, keep=True)

        for chunk in text.split("\n"):
            if chunk.strip():
                para(doc, chunk.strip(), size=11.2, after=7, line=1.55)

        if end_slide in C.HANDOFFS:
            prev, nxt, line = C.HANDOFFS[end_slide]
            hp = rich_para(doc, [
                ("【交接】", True, AMBER),
                (f"{prev} 讲到这里结束，{nxt} 接下一句：", False, MUTED),
                (f"“{line}”", True, NAVY),
            ], size=10, before=8, after=6, line=1.45)
            hp.paragraph_format.keep_together = True

def slide_index(doc):
    section_label(doc, "附录 A", "二十一页幻灯片清单", new_page=True)
    table = doc.add_table(rows=TOTAL_ROWS + 1, cols=3)
    table.style = "Table Grid"
    head = ["页", "栏目", "标题"]
    widths = [Cm(1.4), Cm(4.4), Cm(10.8)]
    fixed_table(table, widths)
    for j, h in enumerate(head):
        cell_text(table.cell(0, j), h, 9, True, WHITE)
        shade(table.cell(0, j), "111F35")
    for i in range(1, TOTAL_ROWS + 1):
        kicker, title = C.SLIDE_TITLES[i]
        cell_text(table.cell(i, 0), f"{i:02d}", 9, False, MUTED, WD_ALIGN_PARAGRAPH.CENTER)
        cell_text(table.cell(i, 1), kicker, 9, False, MUTED)
        cell_text(table.cell(i, 2), title, 9, True, INK)
        if i % 2 == 0:
            for j in range(3):
                shade(table.cell(i, j), "F7F9FC")

    rich_para(doc, [("■ ", True, TEAL), ("放映时的三个习惯", True, NAVY)],
              size=12, before=20, after=6)
    for t, d in [
        ("每节标题对齐一页幻灯片。", "讲稿里的 P 编号就是该翻到的那一页，念完一节再翻下一页。"),
        ("数字念完停半拍。", "让听众看清 P9 的 30 行表与 P15 的 177 个产物，这两页最容易被追问。"),
        ("结论未落定就说未落定。", "C4 与 v0.9-rc 的边界照实说，不要用含糊措辞带过。"),
    ]:
        rich_para(doc, [("· ", True, TEAL), (t, True, INK), (d, False, MUTED)],
                  size=10.5, before=4, after=4, line=1.5)

def evidence_index(doc):
    section_label(doc, "附录 B", "数字与证据索引", new_page=True)
    para(doc, "汇报里出现的每个数字都能追到仓库里的文件。答辩被追问时直接翻这一页。",
         size=10, color=MUTED, after=10)

    rows = [
        ("MD / RD 的样例与危害", "fixtures/md-rd/", "e8-e10 个人报告 §E8"),
        ("make: 'app' is up to date", "docs/students/241880335/e11-e12/个人报告.md", "「真实项目暴露的 MD 危害」"),
        ("30 行 equal=True、5.86× / 0.98×", "docs/students/241880335/e8-e10/个人报告.md", "「性能统计」"),
        ("契约测试 13 → 14 项（合并后）", "labs/e11e12/test_contract.py", "E11–E12 个人报告「新增契约测试」"),
        ("103 产物（C1 A 测 B10）", "docs/students/241880515/e13-e14/个人报告.md", "「实测矩阵」C1"),
        ("5106×2 / 22706 条回执哈希", "docs/students/241880515/e13-e14/B10回执核验.md", "「第二轮补充核验」"),
        ("STALE_REPORT / ARTIFACT_HASH_MISMATCH", "evidence/B10-followup-verification.json", "runs[2]、runs[3]"),
        ("C5 的 rollback / source_unchanged", "evidence/…/c5-validation/validation.json", "accepted=false"),
        ("5089 产物哈希匹配（C7）", "docs/students/241880515/e13-e14/个人报告.md", "「实测矩阵」C7"),
        ("162 / 153 / 36 / 162 产物（E14）", "docs/students/241880335/e13-e14/候选发布说明.md", "「E2E 与故障注入」"),
        ("3485 个文本文件 hits = 0", "docs/students/241880335/e13-e14/个人报告.md", "「C6」"),
        ("四容器 18081–18084、十秒 healthy", "docs/students/241880335/e13-e14/候选发布说明.md", "「Compose」"),
        ("PR #19 c3325b2、#21 c765136", "git log origin/main", "合并提交与三项既有 CI 记录"),
        ("v0.9-rc 未发布", "docs/students/241880515/e13-e14/候选发布说明草稿.md", "「发布判定」"),
        ("52.68% / 2660 万次构建", "_TSE__BuildChecker.pdf", "摘要与第 1 节（论文原文）"),
    ]
    table = doc.add_table(rows=len(rows) + 1, cols=2)
    table.style = "Table Grid"
    head = ["汇报中的说法", "出处"]
    widths = [Cm(6.0), Cm(10.6)]
    fixed_table(table, widths)
    for j, h in enumerate(head):
        cell_text(table.cell(0, j), h, 9, True, WHITE)
        shade(table.cell(0, j), "111F35")
    for i, (a, b, note) in enumerate(rows, start=1):
        cell_text(table.cell(i, 0), a, 9, True, INK)
        cell = table.cell(i, 1)
        cell.text = ""
        p = table.cell(i, 1).paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r1 = p.add_run(b)
        style_run(r1, 8.2, False, INK)
        r2 = p.add_run("　" + note)
        style_run(r2, 8.2, False, MUTED)
        if i % 2 == 0:
            for j in range(2):
                shade(table.cell(i, j), "F7F9FC")

    rich_para(doc, [("■ ", True, TEAL), ("现场可复现的三条命令", True, NAVY)],
              size=12, before=18, after=6)
    para(doc, "被要求「现场跑一下」时用这三条：都在几秒内出结果，不需要重新构建镜像。",
         size=10, color=MUTED, after=8)
    for cmd, expect in [
        ("python3 run_e11e12.py test", "契约测试全过，末行 OK"),
        ("python3 labs/e13e14/scan_runtime_logs.py work", "打印 text_files 与 hits=0，退出码 0"),
        ("git -C data/real-project log --oneline -3", "C0 / C1 / C2 三个原始提交仍在"),
    ]:
        p = para(doc, "", after=6, line=1.3, left=0.5)
        r1 = p.add_run("$ ")
        style_run(r1, 9.5, True, TEAL, MONO)
        r2 = p.add_run(cmd)
        style_run(r2, 9.5, False, INK, MONO)
        r3 = p.add_run("　→　" + expect)
        style_run(r3, 9, False, MUTED)


def qa_block(doc, rows, label):
    table = doc.add_table(rows=len(rows) + 1, cols=2)
    table.style = "Table Grid"
    widths = [Cm(6.6), Cm(10.0)]
    fixed_table(table, widths)
    for j, h in enumerate([f"{label} · 问题", "回答要点"]):
        cell_text(table.cell(0, j), h, 8.8, True, WHITE)
        shade(table.cell(0, j), "111F35")
    for i, (q, a) in enumerate(rows, start=1):
        cell_text(table.cell(i, 0), q, 8.8, True, INK)
        cell_text(table.cell(i, 1), a, 8.4, False, MUTED)
        if i % 2 == 0:
            for j in range(2):
                shade(table.cell(i, j), "F7F9FC")

    # 跨页时重复表头，并禁止单行被拆开
    for r in table.rows:
        trPr = r._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
    head_trPr = table.rows[0]._tr.get_or_add_trPr()
    head_trPr.append(OxmlElement("w:tblHeader"))


def rehearsal(doc):
    section_label(doc, "附录 C", "现场提示与追问准备", new_page=True)
    para(doc, "左边是问题，右边是能直接说的答案。答不上来的，宁可说“这一点没有证据”，也不要现场编。",
         size=10, color=MUTED, after=8, line=1.4)

    para(doc, "演示与备份", size=11, bold=True, color=GREEN, before=6, after=3)
    for t in [
        "优先用幻灯片里的表格与截图，不依赖网络。docker compose ps 与 /health 的返回提前截图存本地。",
        "被要求现场跑时，用 python3 run_e11e12.py test（13 → 14 项，几秒出结果）最稳；不要在答辩现场做完整四容器构建。",
    ]:
        para(doc, "· " + t, size=9.8, color=INK, left=0.4, after=3, line=1.45)

    groups = [
        ("一、检测机制", TEAL, [
            ("为什么实际图一定要跑 strace，只用 gcc -MM 不行吗？",
             "gcc -MM 回答“预处理器会读什么”，实际图要回答“这次构建真的读了什么”。生成文件、条件编译、include 路径差异都会让两者分叉，所以两条都跑，不一致就报错。"),
            ("两条路径不一致时你信谁？",
             "都不直接信。基线取真实执行，投影到对象目标后必须与 gcc -MM 一致，否则任务失败、只留证据，不产出结论。"),
            ("为什么只投影到 main.o / helper.o，链接目标 app 不算？",
             "app 是链接产物，它依赖的是 .o 而不是头文件。混进来会让 MD/RD 判定错位，所以比较前先投影到对象目标，链接目标单独排除。"),
            ("复用条件到底是几个？",
             "三个：有上一轮缓存、key 相同、缓存里含该目标。少一个就重算。"),
            ("key 为什么把文件名集合也算进去？",
             "directives 字典以文件名为键。增删一个 .c/.h，键集合变了，key 就不等；否则新加的头文件不会被发现。"),
            ("RD 为什么只报告不修？",
             "论文的 MDFixer 只处理缺失依赖。删冗余可能改变构建语义，风险高于收益，所以只报给人工判断。"),
            ("RD 会不会误报？条件编译里没读到的头文件呢？",
             "会。我们的结论带作用域，只说“在当前构建配置下未观察到读取”，不外推成“永远不需要”。"),
            ("key 这么粗，一个头文件改了全部刷新，不浪费吗？",
             "是保守策略：宁可多算，不漏算。代价量化过，刷新场景加速比 1.0，等于没有收益。改进方向是把 key 细化到每个目标的翻译单元闭包。"),
        ]),
        ("二、门禁与发布", AMBER, [
            ("门禁判“部分通过”，那这个门禁还有意义吗？",
             "有。它把“哪几项真跑过、哪几项没条件跑”分开记账。七项已通过，只有 C4 证据不完整，这个边界本身就是可交付的结论。"),
            ("C4 到底差什么？",
             "客户端超时、日志尾部、事后容器与进程检查都有；缺的是 daemon 何时真正终止构建。客户端停了不能证明后台停了。"),
            ("C5 验证到什么程度？",
             "不可应用的补丁和可应用但编译失败的补丁都返回 accepted=false，且 rollback=true、source_unchanged=true，源工作区前后 SHA 一致。"),
            ("为什么没打 v0.9-rc？",
             "门禁没有整体判定。手册规定未完成不得宣布 RC 已发布，打了标签就是虚构发布状态。"),
            ("CI 通过但 e13e14.yml 没跑过，算不算 CI 没做全？",
             "分开说：main 上三条既有工作流在 PR #19、#21 合并后通过；E13–E14 那条专用工作流没进 main，所以没有它的运行记录，我们不把它算进“已通过”。"),
        ]),
        ("三、DevOps 工程实践", GREEN, [
            ("怎么保证构建可重复？",
             "基础镜像按 digest 固定，Python 依赖用带哈希的锁文件；apt 包没锁版本，toolchain.lock 是安装后的实测记录。所以是“提高复现能力”，不是逐字节可复现。"),
            ("为什么 apt 不锁版本？",
             "Debian 源里同名包会被替换或移除，锁死反而在镜像源不可达时直接构建失败。取舍是能锁的锁死，锁不住的记录实测版本。"),
            ("为什么用异步 Job，不用同步接口？",
             "一次检测几十秒到几分钟，同步会断链；异步还能并发提交、状态可查。代价是要维护六态状态机和一个任务存储。"),
            ("幂等键怎么做的？同键不同输入为什么返回 409？",
             "同键同输入返回原 job_id（202），不重复执行；同键不同输入说明客户端误用，返回 409 而不是静默覆盖，避免一个键对应两种结果。"),
            ("服务重启后正在跑的任务怎么办？",
             "状态落盘。重启后未完成的标成 FAILED + SERVER_RESTARTED，提示换新键重提；已完成的任务仍可查、产物仍可下。"),
            ("artifact 为什么用 URI 加 sha256，不直接返回内容？",
             "日志、镜像、依赖图很大，塞进响应会让服务强耦合。URI 加哈希可以离线取用，也能校验传输有没有被改。"),
            ("契约测试和集成测试差在哪？",
             "契约测试只校验字段、错误码、状态机不变量，不起服务；集成测试让相邻服务用真实产物交接。前者防接口漂移，后者能发现字段对但语义不对。"),
            ("怎么验证测试本身有效？",
             "变异检验：故意把实现改坏，看测试会不会红。E8–E10 三处、E11 三处全部被捕获。"),
            ("四个容器怎么编排？为什么只有 draft 挂 docker.sock？",
             "compose 起四个角色，端口只绑 127.0.0.1。只有 draft 要真跑 docker build，所以只有它挂 socket，其余角色拿不到宿主 docker 权限。"),
            ("超时之后会不会留脏容器、脏镜像？",
             "超时路径用 --cidfile 记录并在退出时 docker rm -f。注入 0.01 秒之后检查过：没有残留的 docker build 客户端，四个容器仍 healthy。"),
            ("密钥怎么防泄漏？",
             "扫描器覆盖工作区、Git 历史、镜像层和环境变量。C6 用假 Key 验证过：命中退出 1、清理后退出 0；扫 3485 个文本文件 hits=0。真实 Key 只走环境变量。"),
            ("失败隔离怎么证明？",
             "先制造一次失败，再跑一次正常任务。两个 job_id 与 trace_id 不同，成功任务 5089 个产物的 URI 前缀都是自己的 job_id，失败任务的产物一条没混进来。"),
            ("work/ 目录会不会无限增长？",
             "每轮一个时间戳目录，不覆盖历史，这是刻意的：失败证据要留。代价是磁盘会涨，实际做法是归档后清理，没有自动轮转。"),
        ]),
        ("四、论文、边界与反思", AMBER, [
            ("你们的复现和论文数字差多少？",
             "没有可比性。论文是 30 个真实项目、13579 个依赖错误、29 个误报；我们是一个两目标的教学样例，5.8 倍只说明省掉了两次 gcc 子进程。"),
            ("刷新场景加速比 1.0，这算失败吗？",
             "不算失败，是策略的代价。配置一变就全刷，增量和全量做的是同一批工作，本来就没有收益。"),
            ("这套东西能直接上生产吗？",
             "不能。边界很明确：单 Make 进程、显式规则、CFLAGS 白名单、只认 main.c / helper.c 这样的双目标结构。真实项目要处理模式规则、多目标和生成文件。"),
            ("如果重做一遍，先改什么？",
             "先改 key 的粒度，现在一个头文件让所有目标失效，这是最大的浪费；其次补 C4 的证据，超时要能从 daemon 侧证明终止。"),
            ("误报率怎么算？样例这么小会不会过拟合？",
             "没有算误报率。样例只有两条已知错误，样本量谈不了统计意义；我们做的是逐条对 oracle，而不是算比例。"),
            ("为什么不用现成工具，比如 CMake 的 depfile 或 Ninja 的 deps？",
             "课程要求复现论文的机制：用真实执行去对照声明。直接拿编译器生成的 depfile 等于跳过检测这一步，被检测的对象就没有了。"),
            ("模式规则、多目标项目支持吗？",
             "不支持。遇到 %、| 或未定义变量直接抛 UNSUPPORTED_DECLARATION，不猜。这是我们主动收窄的范围。"),
            ("整个流程里最费时间的是哪一步？",
             "镜像构建和 apt 安装，检测本身在 10 毫秒量级。所以 E4 把环境固定下来，收益最大。"),
        ]),
    ]

    for title, color, rows in groups:
        rich_para(doc, [("■ ", True, color), (title, True, NAVY)],
                  size=11.5, before=12, after=5, line=1.25, keep=True)
        qa_block(doc, rows, title.split("、")[1])
        para(doc, "", size=4, after=0, line=1.0)

TOTAL_ROWS = 21


def build(out_path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(2.4)
    sec.right_margin = Cm(2.4)
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.0)

    # 默认样式
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    header = sec.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = header.add_run("A10 组 · DevOps 2026 秋 · 期末项目汇报讲稿")
    style_run(r, 8.5, False, MUTED)

    footer = sec.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer)

    cover(doc)
    body(doc)
    slide_index(doc)
    evidence_index(doc)
    rehearsal(doc)

    doc.save(out_path)
    print("saved", out_path)


if __name__ == "__main__":
    build(r"D:\Devops_G10\汇报材料\A10组_项目汇报_讲稿.docx")
