"""一次性跑完所有内容完整性校验。

用法: python _verify_content.py
退出码: 0 = 全部通过, 1 = 有问题

检查项：
  1. 标题不丢失：改动文档相对 git HEAD 未少任何 ## 级标题
     （edit 工具曾多次静默吞掉相邻标题行，此检查用于兜住这类回归）
  2. 计数一致：见 _check_counts.py
  3. 站内锚点有效：见 _check_anchors.py（无需构建，直接读 docs/）
"""
import re
import subprocess
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = None
import pathlib
ROOT = pathlib.Path(__file__).resolve().parent

# 已声明的「刻意改名」：{文件路径: {旧标题, ...}}
# 只有写在这里的旧标题才允许消失；其余一律按「丢失」报错。
# 之所以默认严格：本门禁的存在意义就是抓住「编辑器误吞相邻标题行」，
# 而误报的代价（多写一行声明）远小于漏报的代价（内容静默丢失）。
RENAMES = {
    'docs/专项测试/AI辅助测试教程-软件测试版.md': {
        '### 1.1 2025 年行业趋势',                # → 1.1 行业现状
        '### 10.3 Red Teaming（对抗性测试）',     # → 10.4（因新增 10.3 OWASP 小节而顺延）
        '### 10.4 LLM 输出一致性测试',            # → 10.5
        '## 十二、自愈测试（Self-Healing Tests）', # → 十二、自愈测试与官方测试 Agent
        '### 12.2 Playwright 的 AI 定位',         # → 12.2 定位策略的稳定度排序
        '### 12.3 自愈测试实践建议',              # → 12.4
    },
    'README.md': {
        # README 的分区标题带篇数，篇数变动时标题会随之改名
        '### 面试专题（18 篇）',                  # → ### 面试专题（19 篇）
        '### 工具操作（24 篇）',                  # → ### 工具操作（25 篇）
    },
    'docs/学习中心/第5阶段-项目面试通关.md': {
        # 新增「四、求职落地」章节后，原第四至第八节编号顺延一位
        '## 四、测验入口',                        # → 五、测验入口
        '## 五、作品集模板',                      # → 六、作品集模板
        '## 六、面试表达模板',                    # → 七、面试表达模板
        '## 七、通关判断',                        # → 八、通关判断
        '## 八、下一步',                          # → 九、下一步
        # 2026 整页重写：补齐「不合格 vs 合格」对照与验收判据
        '### 项目介绍',                          # → ### 项目介绍（2 分钟版本）
        '### 缺陷案例',                          # → ### 缺陷案例（面试高频，务必准备 2-3 个）
    },
    'docs/学习中心/学习进度说明.md': {
        # 2026 整页重写：原文的「数据恢复」只是让用户看之前的截图，没有真正的备份方法
        '## 一、进度保存机制',                    # → 一、进度到底保存在哪里
        '### 保存方式',                          # → ### 存储位置
        '### 保存内容',                          # → ### 里面存了什么
        '### 数据说明',                          # → ### 字段表（并入「里面存了什么」）
        '## 二、如何使用',                        # → 二、什么情况下进度会丢
        '### 标记教程为已学习',                   # → 并入 §四 三种计入规则
        '### 查看学习进度',                      # → 并入 §四
        '### 查看阶段详情',                      # → 并入 §四
        '## 三、注意事项',                        # → 二、什么情况下进度会丢
        '### 数据安全',                          # → ## 六、隐私说明
        '### 数据备份',                          # → ### 手动备份（推荐，跨浏览器通用）
        '### 数据恢复',                          # → ### 恢复（换浏览器 / 换设备后）
        '## 四、常见问题',                        # → 七、遇到问题怎么办
        '### Q: 为什么我的进度没有保存？',         # → 并入 §二 的「会丢/不丢」对照表
        '### Q: 可以在多台设备间同步进度吗？',      # → 并入 §二
        '### Q: 清除浏览器缓存会丢失什么？',        # → 并入 §二
        '### Q: 如何导出学习进度？',               # → ### 手动备份
        '## 五、技术细节',                        # → 一、进度到底保存在哪里
        '### 存储限制',                          # → 并入 §一
        '### 数据格式',                          # → §一 的 JSON 示例
        '### 数据收集',                          # → ## 六、隐私说明
        '### 数据使用',                          # → ## 六、隐私说明
        '## 七、联系支持',                        # → 七、遇到问题怎么办
    },
    'docs/学习路线.md': {
        # 2026 整页重写：补「你属于哪类人」起手路径与可验证的达成标准
        '## 一、适合人群',                        # → 一、先判断你是哪类人，再决定怎么走
        '## 九、学习建议',                        # → 九、时间怎么排才现实
        '### 学习顺序',                          # → 并入 §九
        '### 学习方法',                          # → 并入 §九 的每周投入占比
        '### 时间安排',                          # → §九 的总体节奏
    },
    'docs/学习验收与通关路径.md': {
        # 每阶段验收表新增「怎样才算拿到这 N 分」判据列
        '### 验收标准',                          # → ### 验收标准与判据（5 处，见 _check_tasks 的计数）
    },
    'docs/阶段学习检查清单.md': {
        # 2026 整页重写：勾选持久化到 localStorage，能力项按阶段重组
        '### 你应该能说清楚',                     # → 并入各阶段 progress-tracker 清单
        '### 你应该能做出来',                     # → 并入
        '### 你应该能执行',                       # → 并入
        '### 你应该能解释',                       # → 并入
        '### SQL',                              # → 并入第 2 阶段清单
        '### Linux',                            # → 并入
        '### Git',                              # → 并入
        '### Docker',                           # → 并入
        '### Postman / 抓包',                    # → 并入
        '### 网络知识',                          # → 并入
        '### 禅道与 Jira',                       # → 并入
        '### 接口测试',                          # → 并入第 3 阶段清单
        '### 性能测试',                          # → 并入
        '### 安全测试',                          # → 并入
        '### 小程序与 H5',                       # → 并入
        '### Python 基础',                       # → 并入第 4 阶段清单
        '### 接口自动化',                        # → 并入
        '### Web 自动化',                        # → 并入
        '### 自动化自查',                        # → 并入
        '### 测试框架设计',                       # → 并入
        '### 项目实战',                          # → 并入第 5 阶段清单
        '### 面试表达',                          # → 并入
        '### 求职落地',                          # → 并入
    },
    'docs/CHANGELOG.md': {
        # 2026-12-21：旧版本（v2.2.0 及以前）的标题已移到仓库根目录 CHANGELOG-archive.md 归档（不进站点）
        '## [2.2.0] - 2026-08-24',
        '## [2.1.0] - 2026-06-16',
        '## [2.0.0] - 2026-06-15',
        '## [1.5.0] - 2026-06-10',
        '## [1.4.0] - 2026-06-05',
        '## [1.3.0] - 2026-05-28',
        '## [1.2.0] - 2026-05-20',
        '## [1.1.0] - 2026-05-15',
        '## [1.0.0] - 2026-05-10',
        '### 更新',
        '### 基础设施',
    },
}


def run(args, cwd=None):
    r = subprocess.run(args, capture_output=True, encoding='utf-8',
                       errors='replace', cwd=cwd)
    return r.stdout


def _norm_heading(h: str) -> str:
    """归一化标题：去掉尾部的 attr_list 属性块。

    给标题加 id（`## 标题 { #my-id }`）不是「改标题内容」，
    不应触发本门禁。属性块必须紧跟标题且以 : / . / # 开头。
    """
    return re.sub(r'\s*\{[:\s]*[.#][^}]*\}\s*$', '', h).strip()


def check_headings():
    # -z: NUL 分隔且不对非 ASCII 路径做八进制转义
    raw = run(['git', 'diff', '--name-only', '-z'], cwd=ROOT)
    files = [p for p in raw.split('\0') if p.strip().lower().endswith('.md')]
    bad = []
    print('--- 标题完整性 ---')
    if not files:
        print('  (无改动 .md 文件)')
        return bad

    for path in files:
        old = run(['git', 'show', f'HEAD:{path}'], cwd=ROOT)
        if not old.strip():
            print(f'  SKIP(新文件) {path}')
            continue
        try:
            new = (ROOT / path).read_text(encoding='utf-8')
        except OSError:
            print(f'  SKIP(读取失败) {path}')
            continue

        old_h = [_norm_heading(m.strip())
                 for m in re.findall(r'^#{2,} .*$', old, re.M)]
        new_h = [_norm_heading(m.strip())
                 for m in re.findall(r'^#{2,} .*$', new, re.M)]

        lost = [h for h in old_h if h not in new_h]
        if not lost:
            print(f'  OK   {path}')
            continue

        # 「改名」与「丢失」无法从标题文本自动区分（两者都是"原文不见了"）。
        # 因此采用**严格默认 + 显式放行**：
        #   默认按丢失处理（宁可误报，也不能漏报——本门禁的存在意义就是
        #   抓住编辑器误吞标题行这类事故）；
        #   确实是刻意改名的，写进 RENAMES 显式声明。
        allowed = RENAMES.get(path, set())
        real_lost = [h for h in lost if h not in allowed]
        renamed = [h for h in lost if h in allowed]

        if renamed:
            print(f'  （已声明改名 {len(renamed)} 处）')

        if real_lost:
            bad.append(path)
            print(f'  FAIL {path}')
            for h in real_lost:
                print(f'        丢失标题: {h}')
            print(f'        → 若是刻意改名，请把旧标题加入 _verify_content.py 的 RENAMES')
        else:
            print(f'  OK(改名 {len(renamed)} 处) {path}')

    return bad


def check_counts():
    print('\n--- 计数一致性 ---')
    r = subprocess.run([sys.executable, str(ROOT / '_check_counts.py')],
                       capture_output=True, encoding='utf-8', errors='replace',
                       cwd=ROOT)
    tail = [l for l in r.stdout.splitlines() if l.strip()][-6:]
    for l in tail:
        print('  ' + l)
    return r.returncode


def check_anchors():
    """站内锚点检查。CI 由 lychee --include-fragments 覆盖，
    本地原先没有对应检查，导致锚点错误只能在推送后被发现。"""
    print('\n--- 站内锚点 ---')
    r = subprocess.run([sys.executable, str(ROOT / '_check_anchors.py')],
                       capture_output=True, encoding='utf-8', errors='replace',
                       cwd=ROOT)
    out = [l for l in r.stdout.splitlines() if l.strip()]
    for l in out:
        print('  ' + l)
    return r.returncode


if __name__ == '__main__':
    bad_h = check_headings()
    rc = check_counts()
    rc_anchor = check_anchors()
    print()
    if bad_h or rc != 0 or rc_anchor != 0:
        print('校验失败')
        sys.exit(1)
    print('全部内容完整性校验通过')
