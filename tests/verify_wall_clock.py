#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_wall_clock.py -- 桌面壳的墙钟（--wall-clock）真的推进了脚本可见的时间。

背景（第 459 轮）
----------------
原版的时间推进是真实墙钟：帧函数里 `0x43F633 t0 = timeGetTime()`、
`0x43EF8E t1 = timeGetTime()`、`0x43EF94 delta = t1 - t0`，delta 既喂转场
（`0x43713E add %eax,0x101060`）也喂线程等待（`0x445459 sub %edx,0x80C`）。

桌面壳 `fvp.exe` 原来只有 `--timeline`（只加 `virtual_ms`、不唤醒定时线程），
脚本侧的 `TimerGet` 仍然读不到"走过的时间"。本轮加 `--wall-clock`：每帧把实测
经过的毫秒交给 `fvp_vm_clock_add()`（加时钟 + 唤醒到期线程），与原版同一套动作。

本门禁钉两件事
--------------
1. 打开 `--wall-clock` 后，`FVP_DBG_TIMER=1` 下出现**非零**的 `timer-get`
   （原版 TimerGet 读的就是墙钟推导的已过毫秒，见 docs/vm-commands.md §5）；
2. 不打开时**一条都没有** ⇒ 默认行为没被改动（现有桌面门禁不受影响）。

可复算：python tests/verify_wall_clock.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

FVP = os.path.join(ROOT, 'bin', 'fvp.exe')
OUT = os.path.join(ROOT, 'out', 'wall-clock')
RUN_SECONDS = 6

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run(tag, extra):
    os.makedirs(OUT, exist_ok=True)
    log = os.path.join(OUT, '%s.log' % tag)
    cmd = [FVP, '--game', find_game_dir(), '--title-menu', '--pick', '0',
           '--run-seconds', str(RUN_SECONDS), '--typed-bool', '--no-audio',
           '--log', log] + extra
    env = dict(os.environ)
    env['FVP_DBG_TIMER'] = '1'
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=300,
                           env=env)
    except Exception as e:  # pragma: no cover
        return None, 0, 'launch failed: %s' % e
    err = r.stderr.decode('utf-8', 'replace')
    return r.returncode, err.count('timer-get'), None


def main():
    if not os.path.isfile(FVP):
        print('SKIP: bin/fvp.exe missing (run: make win32)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    print('== 1. 默认（不开 --wall-clock）：TimerGet 恒 0 ==')
    rc, n, err = run('nowall', [])
    check(err is None, '桌面壳启动成功%s' % ('' if err is None else '：' + err))
    check(rc == 0, 'exit 0（实际 %r）' % (rc,))
    check(n == 0, '没有一条 timer-get（实际 %d）' % n)

    print('== 2. 打开 --wall-clock：出现非零 TimerGet ==')
    rc2, n2, err2 = run('wall', ['--wall-clock'])
    check(err2 is None, '桌面壳启动成功%s'
          % ('' if err2 is None else '：' + err2))
    check(rc2 == 0, 'exit 0（实际 %r）' % (rc2,))
    check(n2 > 0, '出现非零 timer-get（实际 %d 条）' % n2)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 桌面壳 --wall-clock 把真实帧间隔喂进虚拟时钟，脚本侧 TimerGet 因此非零；'
          '默认路径完全不变')
    return 0


if __name__ == '__main__':
    sys.exit(main())