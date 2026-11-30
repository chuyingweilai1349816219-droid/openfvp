#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：`--key-mask` 能把 InputGetState(34) 固定成指定掩码；单键**不**打开系统菜单。

背景（2026-12-01，第 45 轮）：用户报「ESC 菜单与原版不同」。原版的系统菜单在
脚本侧：装载函数 `0x54520`（44 个 `sys_*`，图元 141..）＋主函数 `0x54C68`
（打开→阻塞→关闭）。exe 记录的主循环打开点 `0x5B596` 与正文调用点 `0x3D21B`
都在「满足一长串 global 状态（`global[55]/[83]/[126]/[158]`…）后」才走到。

本轮加了 `--key-mask N` 直接固定 `InputGetState` 的返回值，实测 1/2/4/8 四个位
**都不会**打开菜单（`0x54C68`/`0x54520` 调用 0 次）——所以菜单不是"按一个键就开"，
而是状态机的产物。这条门禁把两个事实钉住：

  1. `--key-mask N` 生效（日志 `input: key mask fixed to 0xN`）；
  2. 掩码固定成 2 时正文照常推进（说明它不破坏正常输入路径）；
  3. 16 s 内 `0x54C68`（系统菜单主函数）调用 0 次 —— 当前实现下正文里确实
     不会打开脚本侧菜单。将来接上真正的菜单入口，这条会显式失败，提醒改基线。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_key_mask.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
RUN_S = 16
MENU_FN = 0x54C68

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
    script = os.path.join(GAME, 'iroseka.hcb')
    if not os.path.isfile(script):
        print('SKIP: 缺游戏数据 %s' % script)
        return 0
    sys.path.insert(0, os.path.join(FVP, 'ref'))
    import fvm_ref

    code = fvm_ref.Code(open(script, 'rb').read(), 'cp932')
    os.makedirs(OUT, exist_ok=True)
    log = os.path.join(OUT, 'key-mask.log')
    trace = os.path.join(OUT, 'key-mask.pctrace')
    for p in (log, trace):
        if os.path.isfile(p):
            os.remove(p)

    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
            '--title-menu', '--pick', '0', '--key-mask', '2',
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
    check('input: key mask fixed to 0x2' in text,
          '日志记录了 key mask = 0x2')
    lines = [l for l in text.splitlines() if '] text:' in l]
    check(len(lines) >= 1, '正文照常推进（实际 %d 条）' % len(lines))

    menu_calls = 0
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
                ins = code.instr.get(pc)
                if (ins is not None and ins[1] == 'call'
                        and ins[2][0] == MENU_FN):
                    menu_calls += 1
    check(menu_calls == 0,
          '系统菜单主函数 0x54C68 调用 0 次（实际 %d）——单键不打开菜单'
          % menu_calls)

    for p in (log, trace):
        if os.path.isfile(p):
            os.remove(p)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: --key-mask 生效；单键不会打开脚本侧系统菜单，入口在状态机里')
    return 0


if __name__ == '__main__':
    sys.exit(main())