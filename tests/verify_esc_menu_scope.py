#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：ESC 菜单是**外壳替代品**，且原版正文里没有可用的脚本菜单。

第 58 轮结论（`tests/verify_story_entry_path.py`）：脚本的本編テスト主函数
`0x50B96` 是死代码——`global[0]` 全脚本只在 `0x22F4C` 被 `pushfalse`，门槛分支
`0x23316..0x2331B` 永远不跳。8 项 `sys_*` 环形菜单与 fc_ 分发都在那条链上，
所以原版正文里没有可用的脚本菜单。

外壳的 5 项文字菜单因此是**替代品**。本门禁要求：

  1. `--menu-at 15000` 能自动打开外壳菜单，日志有 `menu: auto-opened`；
  2. 日志明确写出 `placeholder overlay` 与 `shell-side substitute`；
  3. 同一运行的 trace 里 `0x50B96`（原版菜单/分发的宿主）执行 0 次。

缺 `bin/fvp.exe`/游戏数据时 SKIP 并返回 0。

用法：python tests/verify_esc_menu_scope.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
RUN_S = 18
STORY_FN = 0x50B96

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
    if not os.path.isfile(os.path.join(GAME, 'iroseka.hcb')):
        print('SKIP: 缺游戏数据')
        return 0
    os.makedirs(OUT, exist_ok=True)
    log = os.path.join(OUT, 'esc-menu-scope.log')
    trace = os.path.join(OUT, 'esc-menu-scope.pctrace')
    for p in (log, trace):
        if os.path.isfile(p):
            os.remove(p)
    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
            '--title-menu', '--pick', '0', '--menu-at', '15000',
            '--run-seconds', str(RUN_S), '--no-audio',
            '--pctrace', trace, '--log', log]
    print('run: ' + ' '.join(argv[1:]))
    try:
        proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,
                              timeout=RUN_S + 90)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 %d s 没有退出' % (RUN_S + 90))
        return 1
    check(proc.returncode == 0, 'shell exit 0（实际 %d）' % proc.returncode)
    text = ''
    if os.path.isfile(log):
        with open(log, 'rb') as f:
            text = f.read().decode('utf-8', 'replace')
    check('menu: auto-opened' in text, '--menu-at 触发了菜单自动打开')
    check('placeholder overlay' in text and 'shell-side substitute' in text,
          '日志明确标注"占位 / 外壳替代品"')

    calls = 0
    if os.path.isfile(trace):
        with open(trace, 'r', encoding='ascii', errors='replace') as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                try:
                    pc = int(s, 16)
                except ValueError:
                    continue
                if pc == STORY_FN:
                    calls += 1
    check(calls == 0,
          '本編テスト主函数 0x50B96 执行 0 次（原版正文无脚本菜单）')

    for p in (log, trace):
        if os.path.isfile(p):
            os.remove(p)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: ESC 菜单是外壳替代品（日志已标注），原版正文的脚本菜单不可达')
    return 0


if __name__ == '__main__':
    sys.exit(main())