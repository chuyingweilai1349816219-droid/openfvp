#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""五彩斑斓标题背景的**逐层分解**门禁：把"和原版差 6.84"拆到具体层上，并钉住结论。

为什么要有这条：`verify_vs_original` 只给一个标量（静态 9.98 / 相位冻结后 6.84），
`verify_title_diff` 只按矩形分 logo/menu/copyright/背景四块。要回答"背景这 6.83 是
哪一层的问题"，必须能单独开关每一层。为此外壳新增两个诊断开关（默认不设 → 行为完全
不变）：

    FVP_TITLE_BG_SKIP="B,D"                     跳过指定层（字母 = 资产名末位）
    FVP_TITLE_BG_OVERRIDE="C:scale=800:angle=0" 强制某一层的缩放/角度/OP（多项用 ; 分隔）

本门禁把这些测量固化成基线（全部在 `FVP_TITLE_BG_PHASE=14200` 下，与原版抓帧
`out/orig-title/orig-title-005.png` 比）：

| 配置 | mean abs | 说明 |
|---|---:|---|
| 默认 A,C,D,B | **6.84** | 当前默认 |
| 跳过 C+D | **4.50** | **不画 C/D 反而更好** ⇒ 残差集中在 C、D |
| 跳过 C | 5.96 | |
| 跳过 D | 5.38 | |
| 跳过 B | 8.84 | B（风车那根细条）是净贡献 |
| 跳过 A | 128.6 | A 是底图，跳过等于全毁 |
| 顺序 A,B,C,D（脚本 GraphLoad 创建顺序） | 10.50 | 比默认差 —— 但**相位未冻结时曾测出 C,D,A,B 最好（8.29）**，见下 |
| 顺序 C,D,A,B | 8.30 | 同上：相位冻结后不再是最优 |
| 四层角度全部取反 | 26.77 | ⇒ 旋转**符号约定没反**（A/B 正、全取反明显更差） |
| B/C/D 直接取终态（800‰/0°） | 9.15 | ⇒ `ref/title-bg-motion.json` 里 259–261 的时长歧义（1 或 25000 ms）**取 25000 是对的** |

**一条旧结论要按相位修正**：第 24 轮"24 种叠放顺序全扫"是在**相位未对齐**的静态
渲染下做的（当时 A,C,D,B 9.96 / C,D,A,B 8.29），据此得出"C,D,A,B 略好但无静态依据、
不改默认"。相位冻结后排序反转（A,C,D,B 6.84 / C,D,A,B 8.30 / A,B,C,D 10.50）——
说明那个 8.29 是**相位混淆**的产物，不是顺序结论。默认顺序维持不变。

缺 exe / 游戏数据 / 原版帧 / Pillow 时 SKIP 并返回 0。

用法：python tests/verify_title_bg_layers.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
ORIG = os.path.join(FVP, 'out', 'orig-title', 'orig-title-005.png')
OUT = os.path.join(FVP, 'out', 'title-bg-layers')
OFFSET = (3, 26)
PHASE = '14200'
TOL = 0.30

# 配置：tag → (mean abs, 断言下限, 断言上限说明)
CASES = [
    ('baseline', {}, 6.84),
    ('skip-A', {'FVP_TITLE_BG_SKIP': 'A'}, 128.56),
    ('skip-B', {'FVP_TITLE_BG_SKIP': 'B'}, 8.84),
    ('skip-C', {'FVP_TITLE_BG_SKIP': 'C'}, 5.96),
    ('skip-D', {'FVP_TITLE_BG_SKIP': 'D'}, 5.38),
    ('skip-CD', {'FVP_TITLE_BG_SKIP': 'C,D'}, 4.50),
    ('order-script', {'FVP_TITLE_BG_ORDER': 'A,B,C,D'}, 10.50),
    ('order-CDAB', {'FVP_TITLE_BG_ORDER': 'C,D,A,B'}, 8.30),
    ('angle-flipped', {'FVP_TITLE_BG_OVERRIDE':
                       'A:angle=-27;B:angle=-46;C:angle=-102;D:angle=-233'}, 26.77),
    ('end-state', {'FVP_TITLE_BG_OVERRIDE':
                   'B:scale=800:angle=0;C:scale=800:angle=0;D:scale=800:angle=0'},
     9.15),
    # 第 32 轮加的四组：证明 C/D 的问题不是"强度/平移/缩放可达"
    ('C-alpha-25', {'FVP_TITLE_BG_OVERRIDE': 'C:alpha=25'}, 6.04),
    ('C-shift', {'FVP_TITLE_BG_OVERRIDE': 'C:dx=-60:dy=-60'}, 6.82),
    ('CD-scale-2500', {'FVP_TITLE_BG_OVERRIDE':
                       'C:scale=2500:angle=0;D:scale=2500:angle=0'}, 5.27),
    ('CD-scale-4000', {'FVP_TITLE_BG_OVERRIDE':
                       'C:scale=4000:angle=0;D:scale=4000:angle=0'}, 4.51),
    ('B-scale-1000', {'FVP_TITLE_BG_OVERRIDE': 'B:scale=1000'}, 5.76),
]

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def load_orig():
    import numpy as np
    from PIL import Image

    im = Image.open(ORIG).convert('RGB').crop(
        (OFFSET[0], OFFSET[1], OFFSET[0] + 1920, OFFSET[1] + 1080))
    return np.asarray(im, dtype=np.int16)


def measure(tag, env_extra, orig):
    import numpy as np
    from PIL import Image

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, tag + '.bmp')
    if os.path.isfile(path):
        os.remove(path)
    env = dict(os.environ)
    env['FVP_TITLE_BG_PHASE'] = PHASE
    env.update(env_extra)
    argv = [SHELL, '--no-input', '--game', GAME, '--script', 'iroseka.hcb',
            '--run-seconds', '3', '--no-audio', '--scale', '1',
            '--screenshot', path, '--title-menu',
            '--title-font', 'bin/gfx-font-61.bin',
            '--title-bg-anim', '--title-no-hover']
    proc = subprocess.run(argv, cwd=FVP, env=env, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=180)
    if proc.returncode != 0 or not os.path.isfile(path):
        return None
    b = np.asarray(Image.open(path).convert('RGB'), dtype=np.int16)
    return float(np.abs(orig[::2, ::2] - b[::2, ::2]).mean())


def main():
    try:
        from PIL import Image  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        print('SKIP: 缺 Pillow/numpy')
        return 0
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    if not os.path.isfile(os.path.join(GAME, 'iroseka.hcb')):
        print('SKIP: 缺游戏数据')
        return 0
    if not os.path.isfile(ORIG):
        print('SKIP: 缺原版标题帧 %s（见 docs/original-verification.md §7）' % ORIG)
        return 0

    orig = load_orig()
    got = {}
    for tag, env_extra, want in CASES:
        d = measure(tag, env_extra, orig)
        if d is None:
            print('FAIL: %s 没跑出截图' % tag)
            fails.append(tag)
            continue
        got[tag] = d
        check(abs(d - want) <= TOL,
              '%-13s mean abs %6.2f（基线 %.2f ± %.2f）' % (tag, d, want, TOL))

    # 关系断言：这些是"诊断结论"，数字漂了也要红，而不只是数值对不上。
    if 'baseline' in got and 'skip-CD' in got:
        check(got['skip-CD'] < got['baseline'] - 1.0,
              '不画 C+D 明显更好（%.2f < %.2f − 1）⇒ 残差集中在 C、D'
              % (got['skip-CD'], got['baseline']))
    if 'baseline' in got and 'skip-B' in got:
        check(got['skip-B'] > got['baseline'],
              '跳过 B 更差（%.2f > %.2f）⇒ B 是净贡献'
              % (got['skip-B'], got['baseline']))
    if 'baseline' in got and 'angle-flipped' in got:
        check(got['angle-flipped'] > got['baseline'] + 5.0,
              '四层角度全取反明显更差（%.2f > %.2f + 5）⇒ 旋转符号约定没反'
              % (got['angle-flipped'], got['baseline']))
    if 'baseline' in got and 'end-state' in got:
        check(got['end-state'] > got['baseline'] + 1.0,
              '直接取终态更差（%.2f > %.2f + 1）⇒ 25000 ms 的时长是对的'
              % (got['end-state'], got['baseline']))
    # 第 32 轮的四条：C/D 的问题"不是强度、不是平移、缩放也救不回来"。
    if 'C-alpha-25' in got and 'skip-C' in got and 'baseline' in got:
        # 强度确实有影响（6.84 → 6.04），但**任何正强度都不如不画**（6.04 > 5.96）：
        # 所以 C 的"正确画法"不是"淡一点"，而是位置/变换本身不对。
        check(got['C-alpha-25'] < got['baseline'] - 0.5 and
              got['C-alpha-25'] > got['skip-C'] + 0.03,
              'C 降到 alpha 25 有改善（%.2f < %.2f）但**仍不如不画**'
              '（%.2f > %.2f）⇒ 不是"太浓"，而是内容不在对的位置'
              % (got['C-alpha-25'], got['baseline'],
                 got['C-alpha-25'], got['skip-C']))
    if 'baseline' in got and 'C-shift' in got:
        check(abs(got['C-shift'] - got['baseline']) < 0.15,
              'C 整体平移 (−60,−60) 几乎没变化（%.2f vs %.2f）⇒ 不是平移'
              % (got['C-shift'], got['baseline']))
    if 'skip-CD' in got and 'CD-scale-4000' in got:
        check(abs(got['CD-scale-4000'] - got['skip-CD']) < 0.10,
              'C/D 放大到 4000‰ 与"不画"打平（%.2f vs %.2f）'
              '⇒ 内容被推出屏幕，不是"放大到正确位置"'
              % (got['CD-scale-4000'], got['skip-CD']))
    if 'baseline' in got and 'B-scale-1000' in got:
        check(got['B-scale-1000'] < got['baseline'] - 1.0,
              'B 用 1000‰（不缩放）反而更好（%.2f < %.2f − 1）'
              '⇒ 相位 14200 ms 对叠加层来说"太晚"：A 与 B/C/D 的时基不同'
              % (got['B-scale-1000'], got['baseline']))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 五彩斑斓标题背景的逐层分解可复现：残差集中在 C、D（不画 C+D 4.50 < '
          '默认 6.84），B 是净贡献，旋转符号与 25000 ms 时长都被反证确认；'
          '旧"C,D,A,B 最好"的顺序结论是相位混淆（相位冻结后 A,C,D,B 更优）')
    return 0


if __name__ == '__main__':
    sys.exit(main())