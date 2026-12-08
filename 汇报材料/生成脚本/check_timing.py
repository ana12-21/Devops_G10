# -*- coding: utf-8 -*-
"""按「可发音单元」统计语速：汉字算 1，英文/数字串按音节近似折算。

中文技术汇报里 "BuildChecker" 这样的词占 12 个字符，但只读 4 个音节；
直接数字符会把含英文术语的段落误判为过快。这里按音节折算后再判语速。
"""
import io
import re
import sys

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from content import SCRIPT

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

CJK = re.compile(r"[\u3400-\u9fff]")
LATIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-/:]*")


def units(text):
    text = text.replace("\n", "")
    cjk = len(CJK.findall(text))
    latin = 0.0
    for w in LATIN.findall(text):
        # 粗略音节数：约每 3 个字符一个音节，最少 1
        latin += max(1.0, len(w) / 3.0)
    return cjk + latin


def to_sec(t):
    m, s = t.split(":")
    return int(m) * 60 + int(s)


total_units = 0.0
total_sec = 0
for part in SCRIPT:
    print(f"\n=== {part['speaker']} ({part['sid']})  {part['start']}-{part['end']} ===")
    for st, en, page, title, text in part["segments"]:
        sec = to_sec(en) - to_sec(st)
        u = units(text)
        print(f"  {st}-{en} {page:6}{title:22} {sec:4d}s {u:6.1f}单元  {u / sec * 60:5.0f}单元/分")
        total_units += u
        total_sec += sec

print(f"\n总计：{total_sec}s = {total_sec / 60:.2f} 分钟，{total_units:.0f} 个发音单元")
print(f"平均语速：{total_units / total_sec * 60:.0f} 单元/分钟（目标 240–260）")
