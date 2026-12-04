#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_frame_clock.py -- 外壳时间模型（--frame-every）真的驱动了脚本可见的时钟。

背景（第 458 轮）
----------------
原版的时间推进是**真实墙钟**：帧函数里 `0x43F633 t0 = timeGetTime()`、
`0x43EF8E t1 = timeGetTime()`、`0x43EF94 delta = t1 - t0`，然后把 delta 累加进
转场（`0x43713E add %eax,0x101060`）与线程等待（`0x445459 sub %edx,0x80C`）。
一帧 = 消息泵空一轮调用一次 `Frame()`（`0x4426C7 call 0x43F570`），没有 sleep、
没有固定帧率。

我们的 headless 尽量快地跑，没有真实帧长，所以给了一个**显式外壳模型**：
`--frame-every N` 表示每 N 个 VM 步算一帧，每帧 `--frame-ms M`（默认 16 ms ≈ 60 fps）。
这不是原版语义，是外壳模型；默认 `--frame-every 0` 关闭，冻结基线不受影响。

本门禁钉三件事
--------------
1. 给了 `--frame-every` 就真的推进：跑到 400k 步后 `clock frames>0` 且
   `virtual_ms == frames * frame_ms`；
2. 脚本侧**看得见**这个时钟：`FVP_DBG_TIMER=1` 下出现**非零**的 `timer-get`，
   而且最大值要 **≥100** —— 原版等待助手 `0x23890` 的退出条件之一就是
   `0x238E2 pushint8 100 / ge`，即 `TimerGet(0,100) >= 100`（百分比到 100 = 时间到）。
   只有 max ≥ 100 才能说"计时等待可以靠时间自己结束"；
3. 不给参数时**一行 timer-get 都没有** ⇒ 默认路径没被改动（冻结基线的前提）。

可复算
------
python tests/verify_frame_clock.py
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
STEPS = 400000
EVERY = 200
EVERY_FINE = 50  # 更细的帧：虚拟时间走得更多，用来验证 TimerGet 能到 100% 阈值
FRAME_MS = 16

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run(extra, dbg_timer):
    game = find_game_dir()
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'), '--steps', str(STEPS),
           '--typed-bool', '--quiet'] + extra
    env = dict(os.environ)
    env.pop('FVP_DBG_TIMER', None)
    if dbg_timer:
        env['FVP_DBG_TIMER'] = '1'
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600,
                       env=env)
    out = r.stdout.decode('utf-8', 'replace')
    err = r.stderr.decode('utf-8', 'replace')
    return out + err


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    print('== 1. 给了 --frame-every 就真的推进时钟 ==')
    text = run(['--frame-every', str(EVERY)], False)
    m = re.search(r'clock frames=(\d+) virtual_ms=(\d+)', text)
    check(m is not None, '输出里有 clock frames=/virtual_ms= 统计')
    if m:
        frames = int(m.group(1))
        vms = int(m.group(2))
        check(frames > 0, 'clock frames > 0（实际 %d）' % frames)
        check(vms == frames * FRAME_MS,
              'virtual_ms == frames * %d（实际 %d vs %d）'
              % (FRAME_MS, vms, frames * FRAME_MS))
        check('frame clock %d ms / %d steps' % (FRAME_MS, EVERY) in text,
              'stderr 打出了帧时钟参数')

    print('== 2. 脚本看得见这个时钟（非零 TimerGet，且能到 100% 阈值以上） ==')
    text2 = run(['--frame-every', str(EVERY_FINE)], True)
    hits = re.findall(r'timer-get: step=(\d+) id=(\d+) opt=(\d+) value=(\d+)',
                      text2)
    nonzero = [h for h in hits if int(h[3]) > 0]
    check(len(nonzero) > 0,
          '出现非零 timer-get（共 %d 条，非零 %d 条）' % (len(hits), len(nonzero)))
    if nonzero:
        vals = [int(h[3]) for h in nonzero]
        vmax = max(vals)
        print('       first: step=%s id=%s value=%s / max=%d'
              % (nonzero[0][0], nonzero[0][1], nonzero[0][3], vmax))
        # 0x238E2 `pushint8 100; ge` —— 等待助手（0x23890）就是拿 TimerGet(0,100)
        # 与 100 比较来判"时间到"。只有 max >= 100 才说明"计时等待能靠时间结束"。
        check(vmax >= 100,
              'TimerGet 能到 100%% 阈值以上（max=%d）⇒ 计时等待可以靠时间结束'
              % vmax)

    print('== 3. 不给参数 ⇒ 默认路径不动（冻结基线的前提） ==')
    text3 = run([], True)
    hits3 = re.findall(r'timer-get: step=', text3)
    check(len(hits3) == 0,
          '无 --frame-every 时没有一条 timer-get（实际 %d）' % len(hits3))
    check('clock frames=' not in text3, '无 --frame-every 时不打时钟统计')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 外壳时间模型按 N 步/帧推进虚拟时钟、脚本侧的 TimerGet 因此非零；'
          '默认路径（不给参数）完全不变')
    return 0


if __name__ == '__main__':
    sys.exit(main())