# -*- coding: utf-8 -*-
"""搜索索引瘦身：清理零宽字符 / 冗余空白，并输出体积对比。

中文搜索不需要 U+200B —— 它是 jieba 词典的分隔标记，混进索引后
既占体积又会让用户复制到带隐形字符的结果。
"""
import json
import re
import sys
from pathlib import Path

SRC = Path("site/search/search_index.json")

ZW = re.compile("[\u200b\u200c\u200d\ufeff]")
SPACE = re.compile(r"[ \t\n\r\f\v]+")


def clean(text: str) -> str:
    text = ZW.sub("", text)
    text = text.replace("\u00a0", " ")
    text = SPACE.sub(" ", text).strip()
    # 去掉标签内首尾拼接残留的空标签
    text = re.sub(r"<(\w+)[^>]*>\s*</\1>", "", text)
    return text


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC
    if not src.exists():
        print(f"找不到 {src}，请先执行 mkdocs build", file=sys.stderr)
        return 1

    before_bytes = src.stat().st_size
    data = json.loads(src.read_text(encoding="utf-8"))

    for entry in data["docs"]:
        entry["text"] = clean(entry.get("text", ""))
        if entry.get("title"):
            entry["title"] = clean(entry["title"])

    # 去掉清洗后变空的条目（通常是被折叠的空提示框）
    data["docs"] = [e for e in data["docs"] if e["text"] or e["title"]]

    src.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    after_bytes = src.stat().st_size
    saved = (1 - after_bytes / before_bytes) * 100
    print(
        f"search_index.json: {before_bytes/1e6:.2f} MB → {after_bytes/1e6:.2f} MB"
        f"（-{saved:.1f}%），共 {len(data['docs'])} 条"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
