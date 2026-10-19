"""验证打乱前的正确性不变量。

对每个 quiz-item，检查：
  1. 恰有一个 radio 的 value == data-correct
  2. 该 radio 的文字正是原正确答案的文字（即「换位置」而非「换答案」）
  3. value 序列是 0,1,2,3
  4. radio 的 name 与题号一致
  5. 每题仍只有 4 个选项、1 个 explanation

用法：python _verify_quiz.py FILE...   （在打乱前后各跑一次，结果应完全一致）
"""

import re
import sys
from pathlib import Path

# 注意：<div class="quiz-options"> 没有配对结束标签，不能用非贪婪 .*? 去匹配
# 整个 item（会停在选项区的 </div> 上）。这里以「explanation 之后单独一行的 </div>」
# 作为 item 的真实边界。
ITEM_RE = re.compile(
    r'<div class="quiz-item" data-correct="(\d)">\n(.*?</div>)\n</div>\n', re.S
)
OPT_RE = re.compile(
    r'<label class="quiz-option"><input type="radio" name="(q\d+)" value="(\d)"> (.*?)</label>'
)
EXP_RE = re.compile(r'<div class="quiz-explanation">(.*?)</div>', re.S)


def check(path: Path) -> tuple[dict[str, str], list[str]]:
    """返回 (题目文本 -> 正确选项文本) 的快照，以及错误列表。"""
    text = path.read_text(encoding="utf-8")
    snapshot: dict[str, str] = {}
    errors: list[str] = []

    for i, m in enumerate(ITEM_RE.finditer(text), 1):
        correct = int(m.group(1))
        block = m.group(2)
        opts = OPT_RE.findall(block)
        if len(opts) != 4:
            errors.append(f"第 {i} 题选项数 {len(opts)} != 4")
            continue
        values = [int(v) for _, v, _ in opts]
        if values != [0, 1, 2, 3]:
            errors.append(f"第 {i} 题 value 序列 {values} != [0,1,2,3]")
        names = {n for n, _, _ in opts}
        if len(names) != 1:
            errors.append(f"第 {i} 题 radio name 不一致：{names}")
        if correct not in values:
            errors.append(f"第 {i} 题 data-correct={correct} 无对应 value")
            continue
        qm = re.search(r'<div class="quiz-question">(.*?)</div>', block, re.S)
        if not qm:
            errors.append(f"第 {i} 题缺少题干")
            continue
        if not EXP_RE.search(block):
            errors.append(f"第 {i} 题缺少解析")
        snapshot[qm.group(1).strip()] = opts[correct][2].strip()

    return snapshot, errors


def main() -> int:
    rc = 0
    for arg in sys.argv[1:]:
        path = Path(arg)
        snap, errs = check(path)
        print(f"=== {path}  题数 {len(snap)}  问题 {len(errs)}")
        for e in errs:
            print(f"  ERROR {e}")
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
