#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：五彩标题背景四层的 MotionMoveS2 缩放参数是**静态、非等比**的，
`titlebg.c` 的 `IROSEKA_LAYERS` 却把它们读成了"from→to 等比动画"。

脚本事实（`ref/title-bg-motion.json`，hcb `0x59143..0x591D3`）：

| 图元 | 层 | MotionMoveS2 四元组 | MotionMoveR |
|---|---|---|---|
| 258 | A | (1300, 900, 1300, 900) | 150 → 0 |
| 259 | B | (1600, 800, 1600, 800) | 250 → 0 |
| 260 | C | (2500, 800, 2500, 800) | 550 → 0 |
| 261 | D | (4000, 800, 4000, 800) | 1250 → 0 |

四元组**两两相等**→ 缩放是静态的；sx≠sy → 非等比。所以这四层的正确状态是
"每层固定 (sx,sy) 缩放 + 角度从各自起始值缓动到 0"。

而 `src/titlebg.c` 的 `IROSEKA_LAYERS` 把 (1300,900) 当成 `scale_from→scale_to`
的**等比动画**（`scale_x = scale_from + (scale_to-scale_from)*e`，`scale_y = scale_x`）。
这就是标题背景残差 6.84 的直接嫌疑：C/D 层本该是放大 2.5×/4× 的静态层，实现却在
把它们从 2.5×/4× **缩到** 0.8×，相位 14200 ms（62%）时 C≈1460、D≈2020，与静态值差
很远 —— 这也解释了为什么"跳过 C+D 反而更好（4.50）""C/D 放大到 4000‰ 与不画打平"。

本门禁钉住脚本事实（实现修好后这条仍然成立）。等高线：
  1. 四层 MotionMoveS2 的 `args[1] == args[3]`、`args[2] == args[4]`（静态）；
  2. 缩放对恰好是 {(1300,900),(1600,800),(2500,800),(4000,800)}；
  3. 四层 MotionMoveR 的起止角不同（说明动画确实只在角度上）。

缺 `ref/title-bg-motion.json` 时 SKIP 并返回 0。

用法：python tests/verify_title_bg_motion_static.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
REF = os.path.join(FVP, 'ref', 'title-bg-motion.json')
EXPECT = {(1300, 900), (1600, 800), (2500, 800), (4000, 800)}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(REF):
        print('SKIP: 缺 ref/title-bg-motion.json')
        return 0
    data = json.load(open(REF, encoding='utf-8'))
    game = data.get('games', {}).get('iroseka')
    check(game is not None, '基线里有 iroseka')
    if game is None:
        return 1
    motions = game.get('motions', [])
    s2 = [m for m in motions if m.get('name') == 'MotionMoveS2']
    mr = [m for m in motions if m.get('name') == 'MotionMoveR']
    check(len(s2) == 4, '四层 MotionMoveS2（实际 %d）' % len(s2))
    check(len(mr) == 4, '四层 MotionMoveR（实际 %d）' % len(mr))

    pairs = set()
    for m in s2:
        a = m['args']
        check(a[1] == a[3] and a[2] == a[4],
              'prim %s 的缩放四元组两两相等（%s）' % (m['prim'], a[1:5]))
        pairs.add((a[1], a[2]))
    check(pairs == EXPECT,
          '缩放对恰好是静态非等比集合（实际 %s）' % sorted(pairs))

    for m in mr:
        a = m['args']
        check(a[1] != a[2],
              'prim %s 的旋转是动画（%s→%s）' % (m['prim'], a[1], a[2]))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 脚本四层缩放是静态非等比 (1300,900)/(1600,800)/(2500,800)/(4000,800)，'
          '只有角度在做 150/250/550/1250 → 0 的缓动；titlebg.c 的 from→to 解释是误读')
    return 0


if __name__ == '__main__':
    sys.exit(main())