# 生成脚本

这三份文件用来重新生成汇报材料，改完内容跑一次即可，不需要手工改 PPT 或 Word。

| 文件 | 作用 |
| --- | --- |
| `content.py` | **唯一的内容源**：讲稿正文、幻灯片标题、目录、组员信息。要改说法只需改这里。 |
| `build_deck.py` | 读 `content.py`，生成 15 页 PPTX（每页附演讲者备注）。 |
| `build_docx.py` | 读 `content.py`，生成讲稿 DOCX。 |
| `check_timing.py` | 统计字数与语速，用于自查篇幅（汇报材料本身不标时间）。 |

## 重新生成

```powershell
$py = "C:\Users\ll241\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
& $py 生成脚本\check_timing.py      # 看篇幅是否合适
& $py 生成脚本\build_deck.py        # 输出 汇报材料\A10组_项目汇报.pptx
& $py 生成脚本\build_docx.py        # 输出 汇报材料\A10组_项目汇报_讲稿.docx
```

PDF 由 LibreOffice 从 PPTX 导出，改完 PPTX 后重新导出一次即可。

## 改内容时的注意

- `content.py` 的 `SPEECH` 是 `(页码, 小节标题, 正文)`，页码要与 `SLIDE_TITLES` 对得上；
  一节讲稿对应一页或两页幻灯片，改完对照附录 A 的清单检查一遍。
- 幻灯片上出现的数字（30 行、177、5.86× 等）在 `build_deck.py` 里硬编码，改数据时两处都要动。
