#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_backlog_geometry.py -- 回想 5 行的几何来源（A2-3 结项门禁）。

被测结论（证据 `ref/script-backlog-geometry.json`）
--------------------------------------------------
回想界面 5 行 = 5 个组 `2530..2534`，每组挂三件：

| 件 | 图元 | 脚本 | 运行时 dump |
|---|---|---|---|
| 行底图 | `2516..2520` | `0x69B9F(prim, 2516, row1)` ×5 | `type=4 graph=2516 parent=2502` |
| 行文字 | `2539..2543` | `0x699A0(prim, 20+slot, 582, 40)` | `type=5 tw=20..24 xy=582,40 parent=2530..2534` |
| 人名板 | `2551..2555` | `0x69A3E(prim, 2507, 26+slot, 100, 20)` | `type=4 graph=2507 xy=100,20 wh=200x200` |

Y 表：`garr924[i] = 210 × (4 − i)`（i=0..4，写点 `0x686A3 pushint16 210` /
`0x686AF garr_write 924`），由 `0x685E4(false)` 在界面搭建时填；`0x69B9F` 用
`PrimSetXY(prim, 0, garr924[row-1])`（`0x69BB3..0x69BBF`）摆行底图，`0x6977B` 把
`garr925[slot] = garr924[slot]`（`0x6982C..0x69833`），`0x69919` 再把 Y 应用到组
（`0x6992A..0x6994E` 的 `PrimSetDraw(2530+slot, 1)` + `PrimSetXY(2530+slot, 0, garr925[slot])`）。
⇒ **行距 210 px**；行文字固定 `(582,40)`、人名板固定 `(100,20)`、`wh=200×200`。

本门禁钉三件事
--------------
1. 静态：`scripts/extract-backlog-geometry.py --check` 把 49 条地址/指令重新对上；
2. 运行期：打开回想后 `--dump-prims` 里确实有
   行底图 `2516..2520`（type=4 graph=2516）、行文字 `2539..2543`（type=5、tw=20..24、
   xy=582,40、parent=2530..2534）、人名板 `2551..2555`（type=4 graph=2507、xy=100,20、
   wh=200x200）；
3. 行距阶梯：`--exe-cmp` 下组 `2530..2534` 的 y = 840/630/420/210/0、行底图 2516 在 y=840；
   **默认（legacy）比较极性下这 5 行会全叠在 y=0**（`0x6869B` 的 opcode 0x25 在 exe 是
   `a>=b`、legacy 算 `a<=b` ⇒ 填表循环一次都不跑，pctrace `0x686AF`=0）—— 这条是本轮
   顺带量到的口径差异，也说明 `--exe-cmp` 才是忠实口径。

可复算
------
python tests/verify_backlog_geometry.py
"""
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

PY = sys.executable
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-backlog-geometry.py')
FIXTURE = os.path.join(HERE, 'fixtures', 'backlog-input.txt')
OUT = os.path.join(ROOT, 'out', 'backlog-geometry')
STEPS = 3400000
RENDER_EVERY = 3380000
SCRATCH = os.path.join(OUT, 'in9pure.txt')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def build_script():
    lines = []
    with io.open(FIXTURE, encoding='utf-8') as f:
        for ln in f:
            ln = ln.rstrip('\n')
            if not ln.startswith('step='):
                continue
            parts = dict(p.split('=') for p in ln.split())
            if int(parts['step']) >= 3000000:
                lines.append('step=%d mask=0x200 hold=1000' % int(parts['step']))
            else:
                lines.append(ln)
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    with io.open(SCRATCH, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')


def run_dump():
    game = find_game_dir()
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    dump = os.path.join(OUT, 'prims.txt')
    # --exe-cmp：0x25/0x27 用 exe 极性。默认（legacy）口径下填表循环的 0x6869B
    # （opcode 0x25，exe 语义 a>=b）会被算成 a<=b ⇒ 5 行全叠在 y=0。
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--exe-cmp', '--click', '2000',
           '--click-hold', '800', '--key-mask', '2', '--quiet',
           '--input-script', SCRATCH, '--render-every', str(RENDER_EVERY),
           '--dump-prims', dump]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=900, env=env)
    prims = {}
    if os.path.isfile(dump):
        with io.open(dump, encoding='utf-8', errors='replace') as f:
            for ln in f:
                m = re.match(r'id=(\d+) ord=(-?\d+) type=(\d+) graph=(-?\d+) '
                             r'tw=(-?\d+) parent=(-?\d+) xy=(-?\d+),(-?\d+) '
                             r'draw=(\d+) alpha=(\d+) z=(\d+) wh=(\d+)x(\d+)', ln)
                if m:
                    prims[int(m.group(1))] = {
                        'type': int(m.group(3)), 'graph': int(m.group(4)),
                        'tw': int(m.group(5)), 'parent': int(m.group(6)),
                        'xy': (int(m.group(7)), int(m.group(8))),
                        'draw': int(m.group(9)),
                        'wh': (int(m.group(12)), int(m.group(13))),
                    }
    return r, prims


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None or not os.path.isfile(FIXTURE):
        print('SKIP: game or fixture missing')
        return 0

    print('== 1. 静态：5 行几何的每条地址/指令可复算 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-backlog-geometry.py --check 通过\n' + txt)

    build_script()
    r2, prims = run_dump()
    check(r2.returncode == 0, 'dump 运行 exit 0（实际 %d）' % r2.returncode)
    check(len(prims) > 100, '图元 dump 有内容（%d 个）' % len(prims))

    print('== 2. 运行期：5 行的三件图元都在，且形状对上 ==')
    row_ok = all(prims.get(2516 + i, {}).get('type') == 4 and
                 prims.get(2516 + i, {}).get('graph') == 2516 and
                 prims.get(2516 + i, {}).get('parent') == 2502
                 for i in range(5))
    check(row_ok, '行底图 2516..2520：type=4 graph=2516 parent=2502')
    text_ok = all(prims.get(2539 + i, {}).get('type') == 5 and
                  prims.get(2539 + i, {}).get('tw') == 20 + i and
                  prims.get(2539 + i, {}).get('xy') == (582, 40) and
                  prims.get(2539 + i, {}).get('parent') == 2530 + i
                  for i in range(5))
    check(text_ok, '行文字 2539..2543：type=5 tw=20..24 xy=582,40 parent=2530..2534')
    name_ok = all(prims.get(2551 + i, {}).get('type') == 4 and
                  prims.get(2551 + i, {}).get('graph') == 2507 and
                  prims.get(2551 + i, {}).get('xy') == (100, 20) and
                  prims.get(2551 + i, {}).get('wh') == (200, 200)
                  for i in range(5))
    check(name_ok, '人名板 2551..2555：type=4 graph=2507 xy=100,20 wh=200x200')
    group_ok = all(2530 + i in prims for i in range(5))
    check(group_ok, '行组 2530..2534 都在')

    print('== 3. 行距阶梯：组 Y = 840/630/420/210/0（garr924[i]=210×(4-i)） ==')
    ys = [prims.get(2530 + i, {}).get('xy') for i in range(5)]
    print('       行组 2530..2534 的 xy：%r' % (ys,))
    check(ys == [(0, 840), (0, 630), (0, 420), (0, 210), (0, 0)],
          '行组 y = 840/630/420/210/0（实际 %r）' % (ys,))
    row_bg = [prims.get(2516 + i, {}).get('xy') for i in range(5)]
    check(row_bg == [(0, 840), (0, 0), (0, 0), (0, 0), (0, 0)] or
          row_bg[0] == (0, 840),
          '行底图 2516 在 y=840（最底一行；实际 %r）' % (row_bg[0],))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 回想 5 行 = 行底图 2516..2520 + 行文字 2539..2543(582,40) + 人名板 '
          '2551..2555(100,20)，Y 表 garr924[i]=210×(4-i)（行距 210 px）地址级可复算')
    return 0


if __name__ == '__main__':
    sys.exit(main())