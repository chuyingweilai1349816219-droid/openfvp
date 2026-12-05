#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_globals_format.py -- 两个壳的 --dump-globals 都能被同一个解析器读懂。

背景（2026-12-05，第 472 轮）
----------------------------
`fvp.exe`（桌面）与 `fvp-headless.exe` 的 `--dump-globals` 格式**不一样**：

| 壳 | 每行 | 例子 |
|---|---|---|
| 桌面 | `index type value` | `163 0 2000` |
| headless | `index value` | `163 2000` |

这个差异已经造成一次**错误结论**：按"第 2 列是值"去读桌面 dump，就把 `163 0 2000`
读成 `g163 = 0`，于是误判"桌面壳进不了正文"（实际 `g163 = 2000`）。
本门禁钉两件事：

1. `scripts/read-globals.py` 的 `parse_globals()` 对**两种格式**都能给出同一个值
   （用两份最小的合成样例，不依赖游戏数据）；
2. **同一个游戏状态**下两个壳写出的 `g163` 一致：都进入剧情态（`g163 == 2000`）——
   headless 用 `--frame-every`，桌面用 `--wall-clock`，两边都给真实点击。

可复算：python tests/verify_globals_format.py
"""
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

from fuzz_assets import find_game_dir  # noqa: E402
from read_globals import parse_globals  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'globals-format')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
DESKTOP = os.path.join(ROOT, 'bin', 'fvp.exe')
CURSOR = '1600,530'

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def synthetic():
    os.makedirs(OUT, exist_ok=True)
    desk = os.path.join(OUT, 'synthetic-desktop.txt')
    head = os.path.join(OUT, 'synthetic-headless.txt')
    # 桌面格式：index type value（type 0=int）
    io.open(desk, 'w', encoding='utf-8', newline='\n').write(
        '101 0 1\n163 0 2000\n2799 2 "text"\n')
    # headless 格式：index value
    io.open(head, 'w', encoding='utf-8', newline='\n').write(
        '101 1\n163 2000\n')
    return desk, head


def run_headless(path):
    cmd = [HEADLESS, os.path.join(find_game_dir(), 'iroseka.hcb'),
           '--steps', '1200000', '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', '0x10', '--frame-every',
           '200', '--cursor-jitter', '--dump-globals', path, '--quiet']
    env = dict(os.environ)
    env['FVP_CURSOR'] = CURSOR
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600,
                       env=env)
    return r.returncode


def run_desktop(path):
    cmd = [DESKTOP, '--game', find_game_dir(), '--run-seconds', '16',
           '--typed-bool', '--no-audio', '--click-xy', CURSOR,
           '--click-mask', '0x10', '--auto-click', '120', '--wall-clock',
           '--dump-globals', path, '--log', os.path.join(OUT, 'desk.log')]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600)
    return r.returncode


def main():
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    print('== 1. 同一个解析器必须读懂两种格式（合成样例） ==')
    desk_s, head_s = synthetic()
    a = parse_globals(desk_s)
    b = parse_globals(head_s)
    check(a.get(101) == 1 and b.get(101) == 1,
          'g101 两边都读成 1（桌面 %r / headless %r）' % (a.get(101), b.get(101)))
    check(a.get(163) == 2000 and b.get(163) == 2000,
          'g163 两边都读成 2000（桌面 %r / headless %r）'
          % (a.get(163), b.get(163)))
    check(2799 not in a, '字符串值（type=2）被跳过，不会读成整数')

    if not (os.path.isfile(HEADLESS) and os.path.isfile(DESKTOP)):
        print('SKIP: shell binaries missing (run: make headless / make win32)')
        return 0

    print('== 2. 同样的真实点击下，两个壳都进剧情态（g163 == 2000） ==')
    os.makedirs(OUT, exist_ok=True)
    hp = os.path.join(OUT, 'headless.txt')
    dp = os.path.join(OUT, 'desktop.txt')
    rc_h = run_headless(hp)
    check(rc_h == 0, 'headless 退出码 0（实际 %r）' % (rc_h,))
    hv = parse_globals(hp) if os.path.isfile(hp) else {}
    check(hv.get(163) == 2000, 'headless g163 == 2000（实际 %r）'
          % (hv.get(163),))

    rc_d = run_desktop(dp)
    check(rc_d == 0, '桌面壳退出码 0（实际 %r）' % (rc_d,))
    dv = parse_globals(dp) if os.path.isfile(dp) else {}
    check(dv.get(163) == 2000, '桌面壳 g163 == 2000（实际 %r）'
          % (dv.get(163),))
    check(dv.get(101) is not None, '桌面壳 g101 有值（实际 %r）'
          % (dv.get(101),))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 两种 dump 格式都能被 scripts/read-globals.py 正确解析；'
          '真实点击 + 各自的时间源下，两个壳都到达剧情态（g163=2000）')
    return 0


if __name__ == '__main__':
    sys.exit(main())