#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：`src/titlebg.c` 的 IROSEKA_LAYERS 表与脚本 `MotionMoveS2` 实参一致。

背景（第 54 轮）：补间结构解出来后，四元组的分组是 `(sx0, sx1, sy0, sy1)`，
五彩四层恰好 X/Y 起止相同 → 等比收缩动画。`titlebg.c` 的表用
`scale_from / scale_to` 两个字段承载 `sx0 / sx1`（`sy` 与 `sx` 相同，所以不需要
单独字段），旧实现 `scale_y = scale_x` 因此是正确的。

本门禁把"表 ↔ 脚本"的一致性钉死：解析 `src/titlebg.c` 的 4 行表项，与
`ref/title-bg-motion.json` 里对应图元的 `(a1, a2)` 比对。任何一边改动而另一边
没跟上，这里会红。

缺文件时 SKIP 并返回 0。用法：python tests/verify_titlebg_table_matches_ref.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
SRC = os.path.join(FVP, 'src', 'titlebg.c')
REF = os.path.join(FVP, 'ref', 'title-bg-motion.json')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(SRC) or not os.path.isfile(REF):
        print('SKIP: 缺 src/titlebg.c 或 ref/title-bg-motion.json')
        return 0
    text = open(SRC, encoding='utf-8', errors='replace').read()
    m = re.search(r'IROSEKA_LAYERS\[FVP_TITLEBG_MAX_LAYERS\]\s*=\s*\{(.*?)\};',
                  text, re.S)
    check(m is not None, 'titlebg.c 里有 IROSEKA_LAYERS 表')
    if m is None:
        return 1
    rows = re.findall(r'\{"(title_bg1_[ABCD])",\s*[^}]*?,\s*(\d+),\s*(\d+),'
                      r'\s*(\d+),\s*(\d+)\s*\}', m.group(1), re.S)
    check(len(rows) == 4, '表里有 4 行（实际 %d）' % len(rows))
    if len(rows) != 4:
        print(m.group(1)[:400])
        return 1

    ref = json.load(open(REF, encoding='utf-8'))
    motions = {mm['prim']: mm['args']
               for mm in ref['games']['iroseka']['motions']
               if mm['name'] == 'MotionMoveS2'}
    # 脚本层名 → 图元：A=258、B=259、C=260、D=261（ref/title-scene.json 的 loads）
    layer_to_prim = {'title_bg1_A': 258, 'title_bg1_B': 259,
                     'title_bg1_C': 260, 'title_bg1_D': 261}
    for name, sf, st, af, at in rows:
        prim = layer_to_prim[name]
        args = motions.get(prim)
        check(args is not None, '%s（prim %d）在 ref 里' % (name, prim))
        if args is None:
            continue
        check(int(sf) == args[1] and int(st) == args[2],
              '%s scale %s→%s 与脚本 a1/a2=%d→%d 一致'
              % (name, sf, st, args[1], args[2]))
        check(int(sf) != int(st),
              '%s 缩放确实在动（%s→%s），不是静态' % (name, sf, st))

    # 角度来自 MotionMoveR，单独比对
    rots = {mm['prim']: mm['args']
            for mm in ref['games']['iroseka']['motions']
            if mm['name'] == 'MotionMoveR'}
    for name, sf, st, af, at in rows:
        prim = layer_to_prim[name]
        args = rots.get(prim)
        check(args is not None, '%s（prim %d）有 MotionMoveR' % (name, prim))
        if args is None:
            continue
        check(int(af) == args[1] and int(at) == args[2],
              '%s 角度 %s→%s 与脚本 %d→%d 一致'
              % (name, af, at, args[1], args[2]))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: titlebg.c 的 IROSEKA_LAYERS 与脚本 MotionMoveS2/MoveR 实参一致；'
          '四层是等比收缩 + 角度缓动')
    return 0


if __name__ == '__main__':
    sys.exit(main())