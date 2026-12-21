#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全量文档结构检查（P0-2 备注「可选的全量 H1 结构检查」的落地）。

`_verify_content.py` 的标题检查只对比 git diff 里改动的那几个文件，
管不到「从没改过的旧页本来就没有 H1」这类存量问题。本脚本一次扫全站：

  - 每页恰好 1 个 H1（Markdown `# ` 或 HTML `<h1>` 二选一，首页用的是 `<h1>`）
  - 没有空标题（`#` 后面没文字）

代码块（``` / ~~~）与行内代码里的内容不算标题。
用法：python _check_document_structure.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"

_FENCE = re.compile(r"^\s*(```|~~~)")
_MD_HEADING = re.compile(r"^(#{1,6})\s*(.*)$")
_H1_OPEN = re.compile(r"<h1(?:\s[^>]*)?>", re.IGNORECASE)
_INLINE_CODE = re.compile(r"`[^`]*`")


def check_page(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break

    in_fence = False
    md_h1 = 0
    html_h1 = 0
    empties: list[int] = []
    for lineno, line in enumerate(lines[start:], start + 1):
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        bare = _INLINE_CODE.sub("", line)  # 行内代码里的 `# ...` / `<h1>` 不算
        m = _MD_HEADING.match(bare)
        if m:
            level, title = m.group(1), m.group(2).strip()
            if not title:
                empties.append(lineno)
            if len(level) == 1:
                md_h1 += 1
        html_h1 += len(_H1_OPEN.findall(bare))

    errs: list[str] = []
    total = md_h1 + html_h1
    if total != 1:
        errs.append(f"{path.relative_to(ROOT)}: H1 数量 = {total}（md {md_h1} + html {html_h1}），应恰好 1")
    for n in empties:
        errs.append(f"{path.relative_to(ROOT)}:{n}: 空标题")
    return errs


def main() -> int:
    pages = sorted(DOCS.rglob("*.md"))
    errors: list[str] = []
    for p in pages:
        errors.extend(check_page(p))
    if errors:
        print(f"[document-structure] FAIL（{len(errors)} 条，共 {len(pages)} 页）")
        for e in errors[:100]:
            print("  - " + e)
        return 1
    print(f"[document-structure] OK：{len(pages)} 页，每页恰好 1 个 H1，无空标题")
    return 0


if __name__ == "__main__":
    sys.exit(main())
