#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：MotionMoveS2 四元组的分组是 (sx0, sx1, sy0, sy1)，不是"静态 sx/sy"。

第 51 轮从"四元组两两相等"推成"静态非等比 (sx,sy)"，第 52 轮实测否定
（残差 6.84 → 28.43）。本轮把 exe 的补间结构解出来（`0x42D670`，ret $0x20）：

| 参数 | 写入补间结构 |
|---|---|
| primId | +0x08 (u16) |
| arg1 | +0x0a (u16) |
| arg2 | +0x0c (u16) |
| arg3 | +0x0e (u16) |
| arg4 | +0x10 (u16) |
| time | +0x18 (u32) |
| mode | +0x04 (u8) |
| flag | +0x05 (u8) |

四个 u16 的分组是 **(sx0, sx1, sy0, sy1)**——X 轴起止、Y 轴起止。五彩四层恰好
`sx0 == sy0`、`sx1 == sy1`（A (1300,900,1300,900)…），所以它等价于"等比收缩动画
1300→900"，正是 `titlebg.c` 旧实现的行为（因此 6.84 的残差不是参数误读造成的）。

本门禁校验两份基线自洽：

  1. `ref/exe-tween-struct.json` 存在且 8 个字段映射齐全；
  2. `ref/title-bg-motion.json` 四层按 (sx0,sx1,sy0,sy1) 分组后，X 与 Y 的起止相同；
  3. 逐层打印分组表（便于人工核对）。

缺基线时 SKIP 并返回 0。用法：python tests/verify_motion_s2_args.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
STRUCT = os.path.join(FVP, 'ref', 'exe-tween-struct.json')
MOTION = os.path.join(FVP, 'ref', 'title-bg-motion.json')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(STRUCT) or not os.path.isfile(MOTION):
        print('SKIP: 缺 ref/exe-tween-struct.json 或 ref/title-bg-motion.json')
        return 0
    st = json.load(open(STRUCT, encoding='utf-8'))
    fields = st.get('field_map', {})
    for key in ('prim', 'arg1', 'arg2', 'arg3', 'arg4', 'time', 'mode', 'flag'):
        check(key in fields, 'field_map 里有 %s' % key)
    check(st.get('push_order') == ['flag', 'mode', 'time', 'arg4', 'arg3',
                                   'arg2', 'arg1', 'primId'],
          'push 顺序与 0x43B068..0x43B07D 的反汇编一致')
    check('sx0' in st.get('grouping', ''), '分组结论记为 (sx0, sx1, sy0, sy1)')

    motion = json.load(open(MOTION, encoding='utf-8'))
    game = motion.get('games', {}).get('iroseka', {})
    layers = [m for m in game.get('motions', [])
              if m.get('name') == 'MotionMoveS2']
    check(len(layers) == 4, '四层 MotionMoveS2（实际 %d）' % len(layers))
    print('\n  层      sx0→sx1     sy0→sy1')
    for m in layers:
        a = m['args']
        sx0, sx1, sy0, sy1 = a[1], a[2], a[3], a[4]
        print('  %-6s  %5d→%-5d  %5d→%-5d' % (m['prim'], sx0, sx1, sy0, sy1))
        check(sx0 == sy0 and sx1 == sy1,
              'prim %s 的 X/Y 起止相同（等比）' % m['prim'])
        check(sx0 != sx1, 'prim %s 的缩放确实在动（%d→%d）'
              % (m['prim'], sx0, sx1))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 四元组按 (sx0,sx1,sy0,sy1) 分组，五彩四层是等比收缩；'
          'titlebg.c 的 from→to 读法与之一致，6.84 残差另有原因')
    return 0


if __name__ == '__main__':
    sys.exit(main())