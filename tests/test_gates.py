"""门禁脚本自测（P2）。

给本轮新增/改动的纯函数写几个 tmp_path 级的回归用例：一旦阈值、正则或
去代码逻辑被改坏，pytest 会先红。不依赖构建产物，可在 `_gate_all.py` 里跑。

用法：python -m pytest tests/test_gates.py -q
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import _check_document_structure as cds  # noqa: E402
import _check_size_budget as csb  # noqa: E402
import _slim_search_index as ssi  # noqa: E402


def test_document_structure_accepts_one_h1(tmp_path, monkeypatch):
    monkeypatch.setattr(cds, "ROOT", tmp_path)
    p = tmp_path / "ok.md"
    p.write_text("---\ntitle: x\n---\n\n# 标题\n正文\n", encoding="utf-8")
    assert cds.check_page(p) == []

    html = tmp_path / "home.md"
    html.write_text("---\ntitle: 首页\n---\n\n<h1 class=\"t\">首页</h1>\n", encoding="utf-8")
    assert cds.check_page(html) == []


def test_document_structure_ignores_code(tmp_path, monkeypatch):
    monkeypatch.setattr(cds, "ROOT", tmp_path)
    p = tmp_path / "code.md"
    p.write_text(
        "# 真标题\n\n行内代码 `<h1>假</h1>` 不算。\n\n```\n# 围栏里的假标题\n```\n",
        encoding="utf-8",
    )
    assert cds.check_page(p) == []


def test_document_structure_reports_missing_and_multiple(tmp_path, monkeypatch):
    monkeypatch.setattr(cds, "ROOT", tmp_path)
    none = tmp_path / "none.md"
    none.write_text("没有标题\n", encoding="utf-8")
    errs = cds.check_page(none)
    assert any("H1 数量 = 0" in e for e in errs)

    two = tmp_path / "two.md"
    two.write_text("# 一\n# 二\n", encoding="utf-8")
    errs = cds.check_page(two)
    assert any("H1 数量 = 2" in e for e in errs)

    empty = tmp_path / "empty.md"
    empty.write_text("# \n", encoding="utf-8")
    assert any("空标题" in e for e in cds.check_page(empty))


def test_size_budget_pass_then_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(csb, "SEARCH_INDEX_LIMIT", 100)
    monkeypatch.setattr(csb, "HTML_PAGE_LIMIT", 100)
    (tmp_path / "search").mkdir()
    (tmp_path / "search" / "search_index.json").write_bytes(b"x" * 50)
    (tmp_path / "index.html").write_bytes(b"x" * 50)
    assert csb.main(tmp_path) == 0

    (tmp_path / "index.html").write_bytes(b"x" * 101)
    assert csb.main(tmp_path) == 1


def test_slim_search_index_clean():
    assert ssi.clean("a\u200bb \t c") == "ab c"
    assert ssi.clean("a\u00a0b") == "a b"
    assert ssi.clean("<p>   </p>") == ""
