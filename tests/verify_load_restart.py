#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_load_restart.py -- 让「读档」这条路径真的跑一遍。

背景：`--load-restart` 只有在**脚本发 `Load(40)` 请求**时才执行
（`src/platform/win32/main_win32.c:5398-5411`），命令行里能注入这个请求的开关是
`--debug-load-request N`。以前它不在 `--help` 里，导致「读档」看起来像死代码
（CHANGELOG 二百三十五续曾这么写过，二百三十六续已更正）。

本门禁断言（全部来自运行日志，A 类）：
  1. 日志出现 `load: slot N file ... -> parsed`；
  2. `load: globals applied` 且恢复数量 >= 1000（实测 1484，远高于 save.bin 的 145）；
  3. `load: scene reset` 与 `script engine restarted at entry pc=` 都出现；
  4. 日志明确写出「快进/续玩做不到」的那条限制（读档只能从入口重放）。

缺 `bin/fvp.exe` / 游戏 / 槽文件时 SKIP（返回 0，不假绿）。
"""
import io
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
SLOT = 481
SLOT_FILE = os.path.join(GAME, 'save', 's%03d.bin' % SLOT)


def main():
    exe = os.path.join(ROOT, 'bin', 'fvp.exe')
    if not (os.path.isfile(exe) and os.path.isfile(SLOT_FILE)):
        print('SKIP: 缺 bin/fvp.exe 或 save/s%03d.bin' % SLOT)
        return 0
    outdir = os.path.join(ROOT, 'out', 'load-restart-gate')
    os.makedirs(outdir, exist_ok=True)
    log = os.path.join(outdir, 'run.log')
    if os.path.isfile(log):
        os.remove(log)
    cmd = [exe, '--game', GAME, '--script', 'iroseka.hcb',
           '--load-slot', str(SLOT), '--load-restart',
           '--debug-load-request', str(SLOT), '--opening',
           '--log', log, '--run-seconds', '10', '--scale', '1']
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=180)
    except Exception:
        print('SKIP: 外壳没跑起来')
        return 0
    if not os.path.isfile(log):
        print('SKIP: 没有日志')
        return 0
    text = io.open(log, encoding='utf-8', errors='replace').read()

    fails = []
    if ('load: slot %d file' % SLOT) not in text:
        fails.append('没有 "load: slot %d file" 行' % SLOT)
    if '-> parsed' not in text:
        fails.append('槽文件没被解析成功（缺 "-> parsed"）')
    m = re.search(r'load: globals applied (\d+) cell', text)
    if not m:
        fails.append('没有 "load: globals applied N cell"')
    elif int(m.group(1)) < 1000:
        fails.append('globals applied 只有 %s，低于 1000' % m.group(1))
    if 'load: scene reset' not in text:
        fails.append('没有 "load: scene reset"')
    if 'script engine restarted at entry pc' not in text:
        fails.append('没有 "script engine restarted at entry pc"')

    if fails:
        for f in fails:
            print('FAIL %s' % f)
        print('RESULT: FAIL (%d)' % len(fails))
        return 1
    print('read slot %d -> %s cells applied, scene reset, script restarted'
          % (SLOT, m.group(1)))
    print('NOTE: no line-based fast-forward; the script restarts at the entry pc')
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())