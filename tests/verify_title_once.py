#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：点一次 New Game 只进一次正文——标题菜单不许在正文上浮回来。

用户报的 bug（2026-11-30）：
    "点击 new game 过后不会直接进入正文，而是先跳出这样的界面（标题菜单）"

实测日志（修复前）：

    [0.168] title: picked New Game ...          <- --title-hover 0 + auto-click 首帧
    [0.597] vm: started at pc=0x22f48
    [3.942] opening: finished in 3815 ms (6 layers) -> title menu on
    [5.206] title: picked New Game ...
    [5.782] vm: started at pc=0x22f48           <- 第二次启动，正文被标题盖回去

根因两处，都在 `src/platform/win32/main_win32.c`：
  1. `--opening` 播放期间标题菜单仍吃点击（菜单其实 alpha=0 不可见）；
  2. 开场序列结束处无条件 `title_active = opts.title_menu ? 1 : 0`，
     把标题菜单浮回到已经启动的 VM 上。

这条门禁钉住两件事：
  A. 开场（厂商 logo）期间点击**不能**启动 VM（4 s 窗口内 `vm: started` 0 次）；
  B. 开场结束后点 New Game：`vm: started` 恰好 1 次、`title: picked New Game`
     恰好 1 次、`title: script entrance started` 恰好 1 次（不重放标题进场）。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_title_once.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run_shell(tag, extra_argv, run_s):
    log = os.path.join(OUT, 'title-once-%s.log' % tag)
    if os.path.isfile(log):
        os.remove(log)
    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb',
            '--opening', '--title-menu', '--no-audio',
            '--run-seconds', str(run_s), '--log', log] + extra_argv
    print('run: ' + ' '.join(argv[1:]))
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              timeout=float(run_s) + 90)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 %s s 没有退出' % run_s)
        return None, ''
    text = ''
    if os.path.isfile(log):
        with open(log, 'rb') as f:
            text = f.read().decode('utf-8', 'replace')
    if not text:
        text = proc.stdout.decode('utf-8', 'replace')
    check(proc.returncode == 0, '%s: shell exit 0（实际 %d）'
          % (tag, proc.returncode))
    return proc, text


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    script = os.path.join(GAME, 'iroseka.hcb')
    if not os.path.isfile(script):
        print('SKIP: 缺游戏数据 %s' % script)
        return 0
    os.makedirs(OUT, exist_ok=True)

    # A. 开场期间点击不能启动 VM。auto-click 从首帧开始每 3 s 一次，
    #    3.2 s 窗口里的两次点击都落在 opening（3800 ms 时间轴）之内。
    proc, text = run_shell('opening-click', ['--title-hover', '0',
                                             '--auto-click', '3000'], '3.2')
    if proc is None:
        return 1
    check('vm: started at pc=' not in text,
          'A: 开场期间的点击没有启动 VM（启动次数 0）')
    check('opening: finished' not in text,
          'A: 3.2 s 窗口内开场还没结束（时间轴 3800 ms），符合预期')

    # B. 开场结束后点击：只能进正文一次，标题不能浮回来。
    proc, text = run_shell('click-story', ['--title-hover', '0',
                                           '--auto-click', '2500'], 40)
    if proc is None:
        return 1
    n_start = text.count('vm: started at pc=')
    n_pick = text.count('title: picked New Game')
    n_entrance = text.count('title: script entrance started')
    check(n_start == 1, 'B: VM 只启动 1 次（实际 %d）' % n_start)
    check(n_pick == 1, 'B: New Game 只被选中 1 次（实际 %d）' % n_pick)
    check(n_entrance == 1, 'B: 标题进场只播 1 次（实际 %d）' % n_entrance)

    # 开启后不应再出现 "title menu on"（脚本已经接手正文）
    tail = text[text.find('vm: started at pc='):]
    check('title menu on' not in tail,
          'B: VM 启动之后没有再出现 title menu on')
    check('title: script entrance started' not in tail,
          'B: VM 启动之后没有再重放标题进场')

    lines = [l for l in text.splitlines() if '] text:' in l]
    check(len(lines) >= 1, 'B: 40 s 内出现了正文（实际 %d 条）' % len(lines))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: New Game 只把标题消费一次；开场期间点击不再把 VM 提前拉起来')
    return 0


if __name__ == '__main__':
    sys.exit(main())