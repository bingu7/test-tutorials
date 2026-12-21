#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建产物体积预算门禁（P1-5）。

在 `mkdocs build` + `_slim_search_index.py` 之后运行。预算超了改内容/改配置，
不要直接调大常量——先看是哪个页面变胖了。

用法：
    python _check_size_budget.py            # 检查 ./site
    python _check_size_budget.py <site_dir> # 检查指定目录（自测用）
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SEARCH_INDEX_LIMIT = 3_500_000   # 未瘦身是 6.79MB，瘦身后约 3.13MB
HTML_PAGE_LIMIT = 600_000        # 当前单页最大约 575KB（Allure 接口自动化教程）


def _fmt(n: int) -> str:
    return f"{n:,} B ({n / 1_000_000:.2f} MB)"


def main(site: Path) -> int:
    search = site / "search" / "search_index.json"
    htmls = sorted(site.rglob("*.html"), key=lambda p: p.stat().st_size, reverse=True)

    errors: list[str] = []

    if not search.is_file():
        errors.append(f"缺少 {search} —— 请先运行 mkdocs build 和 _slim_search_index.py")
    else:
        size = search.stat().st_size
        print(f"[size-budget] search_index.json: {_fmt(size)} / {_fmt(SEARCH_INDEX_LIMIT)}")
        if size > SEARCH_INDEX_LIMIT:
            errors.append(f"search_index.json {_fmt(size)} 超过预算 {_fmt(SEARCH_INDEX_LIMIT)}")

    if not htmls:
        errors.append(f"{site} 下没有 html —— 是否还没构建？")
    else:
        top = htmls[0]
        size = top.stat().st_size
        print(f"[size-budget] 最大 HTML 页: {_fmt(size)} / {_fmt(HTML_PAGE_LIMIT)}  {top.relative_to(site)}")
        if size > HTML_PAGE_LIMIT:
            errors.append(f"{top.relative_to(site)} {_fmt(size)} 超过预算 {_fmt(HTML_PAGE_LIMIT)}")
        for p in htmls[:5]:
            print(f"  {p.stat().st_size:>9,}  {p.relative_to(site)}")

    if errors:
        print("[size-budget] FAIL:")
        for e in errors:
            print("  - " + e)
        return 1
    print("[size-budget] OK")
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site"
    sys.exit(main(target.resolve()))
