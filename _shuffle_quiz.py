"""打乱测验页的答案位置分布。

动机：三个测验页有 67%–87% 的正确答案落在第 2 个选项（value="1"），
只靠猜就能拿到远高于 25% 的期望分，测验失去区分度。

做法：对每题的选项文本做置换，保持 <input value="0..3"> 的书写顺序不变
（JS 依赖 value 下标取答案），只交换标签文字，并同步改写 data-correct。

用法：
    python _shuffle_quiz.py --check          # 只报告分布，不写文件
    python _shuffle_quiz.py --write          # 实际改写
    python _shuffle_quiz.py --write FILE...  # 只处理指定文件
"""

import argparse
import random
import re
import sys
from pathlib import Path

# 正确答案目标占比：均衡到接近 1/4，同时避免出现「全站答案都在某一位」的新模式
TARGET_SHARE = 0.25
# 单个位置允许的偏差（相对 25%）
TOLERANCE = 0.10

ITEM_RE = re.compile(
    r'(<div class="quiz-item" data-correct=")(\d)(">\n)(.*?</div>)(\n</div>\n)',
    re.S,
)
OPTION_RE = re.compile(
    r'(<label class="quiz-option"><input type="radio" name=")(q\d+)(" value=")(\d)(">) (.*?)(</label>)'
)


def find_quiz_files() -> list[Path]:
    return sorted(Path("docs").rglob("*测验.md"))


def describe(path: Path) -> tuple[dict[int, int], int]:
    text = path.read_text(encoding="utf-8")
    dist: dict[int, int] = {i: 0 for i in range(4)}
    total = 0
    for m in ITEM_RE.finditer(text):
        dist[int(m.group(2))] += 1
        total += 1
    return dist, total


def shuffle_file(path: Path, rng: random.Random, write: bool) -> tuple[bool, dict, dict]:
    """返回 (是否改动, 原分布, 新分布)。"""
    text = path.read_text(encoding="utf-8")
    before: dict[int, int] = {i: 0 for i in range(4)}
    after: dict[int, int] = {i: 0 for i in range(4)}

    # 先给这一页排一个目标答案序列，保证分布均衡（不随机到全挤一位）
    items = list(ITEM_RE.finditer(text))
    n = len(items)
    if n == 0:
        return False, before, after
    slots = [i % 4 for i in range(n)]
    rng.shuffle(slots)

    changed = False
    out = text
    # 逆序替换，避免偏移量失效
    for item, target in zip(reversed(items), reversed(slots)):
        old_correct = int(item.group(2))
        before[old_correct] += 1
        after[target] += 1

        block = item.group(0)
        opts = list(OPTION_RE.finditer(block))
        if len(opts) != 4:
            print(f"  ! 跳过一题：选项数 {len(opts)} != 4", file=sys.stderr)
            continue

        texts = [o.group(6) for o in opts]
        # 把原正确答案的文字挪到 target 位置，其余保持相对顺序填进剩余槽位
        correct_text = texts[old_correct]
        rest = [t for i, t in enumerate(texts) if i != old_correct]
        new_texts = rest[:target] + [correct_text] + rest[target:]

        # 重建 block：保持 value 顺序 0,1,2,3，只换文字和 data-correct
        new_block = block.replace(
            f'data-correct="{old_correct}"', f'data-correct="{target}"', 1
        )
        for o, new_text in zip(opts, new_texts):
            new_block = new_block.replace(o.group(0), o.group(0)[: o.start(6) - o.start(0)] + new_text + o.group(7), 1)

        if new_block != block:
            changed = True
        out = out[: item.start()] + new_block + out[item.end():]

    if changed and write:
        path.write_text(out, encoding="utf-8", newline="\n")
    return changed, before, after


def pct(d: dict[int, int]) -> str:
    total = sum(d.values()) or 1
    return "  ".join(f"{k}:{v}({v / total:.0%})" for k, v in sorted(d.items()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("files", nargs="*")
    args = ap.parse_args()

    files = [Path(f) for f in args.files] if args.files else find_quiz_files()
    rng = random.Random(args.seed)

    flagged = []
    for path in files:
        dist, total = describe(path)
        if total == 0:
            continue
        worst = max(dist.values()) / total
        if worst > TARGET_SHARE + TOLERANCE:
            flagged.append((path, dist, total))

    if not flagged:
        print("所有测验页答案分布均衡（无位置超过 35%）")
        return 0

    print(f"需要打乱的测验页：{len(flagged)}")
    rc = 0
    for path, dist, total in flagged:
        changed, before, after = shuffle_file(path, rng, args.write)
        print(f"\n{path}")
        print(f"  题数 {total}")
        print(f"  原分布 {pct(before)}")
        print(f"  新分布 {pct(after)}")
        worst = max(after.values()) / total
        if worst > TARGET_SHARE + TOLERANCE:
            print(f"  ! 仍在 {worst:.0%}，超出容差", file=sys.stderr)
            rc = 1
        print(f"  {'已写入' if args.write else '未写入（--check）'}")

    return rc


if __name__ == "__main__":
    sys.exit(main())
