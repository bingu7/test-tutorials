#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一门禁入口（P2）：本地和 CI 跑同一条命令，避免「CI 漏了两道门禁」这类漂移。

用法：
    python _gate_all.py          # 全部源码类门禁（不需要先构建）
    python _gate_all.py --list   # 只列步骤

如果当前目录已有 mkdocs build 的 site/，会顺带跑体积预算门禁（P1-5）。
CI 的构建后阶段同样是这一个命令，所以请保证 site/ 已生成。

返回码：0 = 全部通过；1 = 至少一步失败。
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable or "python"


def _quiz_files() -> list[str]:
    return [str(p) for p in sorted((ROOT / "docs").rglob("*.md")) if "测验" in p.stem]


def _steps() -> list[tuple[str, list[str]]]:
    steps: list[tuple[str, list[str]]] = [
        ("标题完整性 + 计数一致 + 站内锚点 (_verify_content)", [PY, str(ROOT / "_verify_content.py")]),
        ("全量文档结构：每页 1 个 H1 (_check_document_structure)", [PY, str(ROOT / "_check_document_structure.py")]),
        ("动手任务结构 (_check_tasks)", [PY, str(ROOT / "_check_tasks.py")]),
        ("在线练习 lab-id (_check_labs)", [PY, str(ROOT / "_check_labs.py")]),
        ("表格 HTML (_check_table_html)", [PY, str(ROOT / "_check_table_html.py")]),
        ("测验题结构 (_verify_quiz，41 个测验文件)", [PY, str(ROOT / "_verify_quiz.py"), *_quiz_files()]),
        ("测验答案分布 (_shuffle_quiz --check)", [PY, str(ROOT / "_shuffle_quiz.py"), "--check"]),
    ]

    if importlib.util.find_spec("pytest") is not None:
        steps.append(
            (
                "门禁脚本自测 (pytest tests/test_gates.py)",
                [PY, "-m", "pytest", str(ROOT / "tests" / "test_gates.py"), "-q"],
            )
        )
    else:
        print("[gate_all] 未找到 pytest，跳过门禁自测（pip install -r requirements-dev.txt）")

    node = shutil.which("node")
    if node:
        js = sorted((ROOT / "docs" / "javascripts").glob("*.js"))
        steps.append(("JS 语法 (node --check)", [node, "--check", *map(str, js)]))
    else:
        print("[gate_all] 未找到 node，跳过 JS 语法检查（CI 里有 node）")

    site = ROOT / "site" / "search" / "search_index.json"
    if site.is_file():
        steps.append(("构建产物体积预算 (_check_size_budget)", [PY, str(ROOT / "_check_size_budget.py")]))
    else:
        print("[gate_all] 未发现 site/search/search_index.json，跳过体积预算（先 mkdocs build 再跑可见）")

    return steps


def main(argv: list[str]) -> int:
    steps = _steps()
    if "--list" in argv:
        for i, (name, _cmd) in enumerate(steps, 1):
            print(f"{i}. {name}")
        return 0

    failed: list[str] = []
    for i, (name, cmd) in enumerate(steps, 1):
        print(f"\n===== [{i}/{len(steps)}] {name} =====", flush=True)
        t0 = time.time()
        try:
            rc = subprocess.run(cmd, cwd=str(ROOT)).returncode
        except OSError as exc:  # 可执行文件不存在等
            print(f"  ERROR: {exc}")
            rc = 1
        print(f"  -> {'OK' if rc == 0 else 'FAIL'} ({time.time() - t0:.1f}s)", flush=True)
        if rc != 0:
            failed.append(name)

    print("\n" + "=" * 60)
    if failed:
        print(f"门禁结果：FAIL（{len(failed)}/{len(steps)} 失败）")
        for name in failed:
            print("  ✗ " + name)
        return 1
    print(f"门禁结果：全部通过（{len(steps)} 步）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
