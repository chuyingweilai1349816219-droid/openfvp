#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`--help` 的可验收性门禁：完整帮助要能打到终端，弹窗版不能再"点不到确定"。

为什么要有这条（2026-11-30 用户实测）：`fvp.exe --help` 原来把**完整**选项列表塞进
一个 MessageBox，内容比 1080p 屏幕还高，OK 按钮被挤到屏幕外面——用户只能按 Enter/Esc
关掉，等于看不到帮助。修法两条：

  1. `--help --console`：把完整列表用 WriteConsoleW 打到启动它的终端（stdout 被
     重定向到管道时改写成 UTF-8 字节，门禁就是这么测的）；
  2. `--help`（不带 console）：弹窗只放"用法 + 最常用 6 个开关"（十几行，一定放得
     下），并把**完整**列表写成 exe 目录下的 `fvp-help.txt`（UTF-8 BOM，记事本能看）。

本门禁：
  A. `--help --console` 必须在 20 s 内退出、退出码 0、stdout ≥ 50 行，且包含
     `--game` / `--title-menu` / `--dump-scene-prim` 这些关键项（说明是完整列表）；
  B. `--help`（不带 console）要写出 `fvp-help.txt`（≥ 50 行、含完整列表的关键项），
     同时进程**仍在等待**（说明确实是弹窗而不是直接退出），最后结束它。

缺 bin/fvp.exe 时 SKIP 并返回 0。

用法：python tests/verify_win32_help.py
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
HELP_TXT = os.path.join(FVP, 'bin', 'fvp-help.txt')
KEYS = ('--game', '--title-menu', '--dump-scene-prim', '--fullscreen',
        '--sprite-anchor')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0

    print('== A. --help --console：完整列表打到 stdout ==')
    try:
        proc = subprocess.run([SHELL, '--help', '--console'],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=20)
    except subprocess.TimeoutExpired:
        print('FAIL: --help --console 20 s 没退出（还在弹窗？）')
        return 1
    out = proc.stdout.decode('utf-8', 'replace')
    lines = [ln for ln in out.splitlines() if ln.strip()]
    check(proc.returncode == 0, '--help --console 退出码 0（实际 %d）'
          % proc.returncode)
    check(len(lines) >= 50, 'stdout 至少 50 行（实际 %d）' % len(lines))
    missing = [k for k in KEYS if k not in out]
    check(not missing, '关键选项都在输出里（缺 %s）' % (missing,))
    check('--help' in out or '用法' in out, '输出里有用法段')

    print('== B. --help（不带 console）：写 fvp-help.txt 并弹短说明 ==')
    if os.path.isfile(HELP_TXT):
        os.remove(HELP_TXT)
    proc = subprocess.Popen([SHELL, '--help'], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    deadline = time.time() + 8.0
    ok_file = False
    while time.time() < deadline:
        if os.path.isfile(HELP_TXT) and os.path.getsize(HELP_TXT) > 0:
            ok_file = True
            break
        time.sleep(0.2)
    alive = proc.poll() is None
    check(ok_file, 'fvp-help.txt 已写出（%s）'
          % (os.path.getsize(HELP_TXT) if os.path.isfile(HELP_TXT) else 'missing'))
    check(alive, '进程在等用户关窗（说明走的是弹窗路径，不是直接退出）')
    if os.path.isfile(HELP_TXT):
        text = open(HELP_TXT, 'rb').read().decode('utf-8-sig', 'replace')
        hl = [ln for ln in text.splitlines() if ln.strip()]
        check(len(hl) >= 50, 'fvp-help.txt 至少 50 行（实际 %d）' % len(hl))
        miss = [k for k in KEYS if k not in text]
        check(not miss, 'fvp-help.txt 里有完整列表的关键项（缺 %s）' % (miss,))
    if alive:
        proc.kill()
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: --help 可验收：终端路径给完整列表、弹窗路径只放短说明并落盘'
          ' fvp-help.txt（不会再出现"按钮在屏幕外点不到"）')
    return 0


if __name__ == '__main__':
    sys.exit(main())