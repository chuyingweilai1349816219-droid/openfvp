#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：正文跑的**不是**「本編テスト」入口——快捷条/菜单分发因此全在路径外。

2026-12-01（第 57 轮）用 `--pctrace` 抓三次正文（18/20/22 s），三份 trace 都是：

| pc | 含义 | 执行次数 |
|---|---|---|
| `0x22F48` | 脚本主入口（`hcb.main_start`） | 1 |
| `0x23423` | 调用本編テスト入口的指令 | **0** |
| `0x5004D` | 本編テスト装载（`"本編テスト"` 字符串 ×4） | **0** |
| `0x50B96` | 本編テスト主函数（等待输入 + fc_ 分发 + 系统菜单都在这条链上） | **0** |

也就是说：外壳从 `0x22F48` 启动脚本后，脚本走的是另一条路径（对话循环
`0x366xx..0x39xxx`），**从未调用 `0x50B96`**。第 56 轮发现的 `0x520AB..0x52484`
（fc_ 点击分发）就在 `0x50B96` 内部，自然一次都不执行。

这条门禁钉住当前事实（修好正文入口后，第 2、3 条会显式失败）：

  1. `0x22F48` 执行过；
  2. `0x23423`（本編テスト调用点）执行 0 次；
  3. `0x50B96`（本編テスト主函数）执行 0 次。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_story_entry_path.py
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
MAIN = 0x22F48
CALL_SITE = 0x23423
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
    trace = os.path.join(OUT, 'story-entry.pctrace')
    log = os.path.join(OUT, 'story-entry.log')
    for p in (trace, log):
        if os.path.isfile(p):
            os.remove(p)
    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
            '--title-menu', '--pick', '0', '--run-seconds', str(RUN_S),
            '--no-audio', '--pctrace', trace, '--log', log]
    print('run: ' + ' '.join(argv[1:]))
    try:
        proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,
                              timeout=RUN_S + 90)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 %d s 没有退出' % (RUN_S + 90))
        return 1
    check(proc.returncode == 0, 'shell exit 0（实际 %d）' % proc.returncode)

    counts = {MAIN: 0, CALL_SITE: 0, STORY_FN: 0}
    lines = 0
    if os.path.isfile(trace):
        with open(trace, 'r', encoding='ascii', errors='replace') as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                lines += 1
                try:
                    pc = int(s, 16)
                except ValueError:
                    continue
                if pc in counts:
                    counts[pc] += 1
    check(lines > 100000, 'trace 有足够长的执行序列（实际 %d 行）' % lines)
    check(counts[MAIN] >= 1, '脚本主入口 0x22F48 执行过（%d 次）'
          % counts[MAIN])
    check(counts[CALL_SITE] == 0,
          '本編テスト调用点 0x23423 执行 0 次（实际 %d）' % counts[CALL_SITE])
    check(counts[STORY_FN] == 0,
          '本編テスト主函数 0x50B96 执行 0 次（实际 %d）' % counts[STORY_FN])

    for p in (trace, log):
        if os.path.isfile(p):
            os.remove(p)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 正文脚本从未进入「本編テスト」(0x50B96)——fc_ 分发与系统菜单'
          '都在那条链上，所以点不动（见 CHANGELOG 一百九十九续）')
    return 0


if __name__ == '__main__':
    sys.exit(main())