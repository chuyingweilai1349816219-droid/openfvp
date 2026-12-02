#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：`--key-mask` 生效；**满掩码也打不开**脚本侧系统菜单。

背景（2026-12-01，第 45–46 轮）：用户报「ESC 菜单与原版不同」。原版菜单在脚本侧
（装载 `0x54520`、主函数 `0x54C68`，图元 141..164）。本轮先证明"不是键位问题"：

| 固定 `InputGetState` 掩码 | 16 s 内 `0x54C68` |
|---|---|
| 2（脚本最常测的 bit0） | 0 次 |
| 0x90 / 0x60（exe `0x431043` 里"允许输入"的两组掩码） | 0 次 |
| **0xFFFFFFFF（全键按下）** | **0 次** |

所以菜单入口的前置条件在 `global[55]/[83]/[126]/[152]/[158]` 那张状态网里，
不是"按哪一位"。这条门禁把两个事实钉住：

  1. `--key-mask N` 生效（日志 `input: key mask fixed to 0xN`）；
  2. 正文照常推进（掩码不影响普通输入路径）；
  3. mask=2 与 mask=0xFFFFFFFF 两种情况下 `0x54C68` 都是 0 次 —— 将来接上
     菜单入口时这条会显式失败，提醒改基线。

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
MASKS = (2, 0xFFFFFFFF)

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def count_calls(code, trace, target):
    n = 0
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
                    and ins[2][0] == target):
                n += 1
    return n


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

    for mask in MASKS:
        tag = 'full' if mask == 0xFFFFFFFF else '%x' % mask
        log = os.path.join(OUT, 'key-mask-%s.log' % tag)
        trace = os.path.join(OUT, 'key-mask-%s.pctrace' % tag)
        for p in (log, trace):
            if os.path.isfile(p):
                os.remove(p)
        argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb',
                '--opening', '--title-menu', '--pick', '0',
                '--key-mask', '%d' % mask, '--run-seconds', str(RUN_S),
                '--no-audio', '--pctrace', trace, '--log', log]
        print('run mask=0x%s: ' % tag + ' '.join(argv[1:]))
        try:
            proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,
                                  timeout=RUN_S + 90)
        except subprocess.TimeoutExpired:
            print('FAIL: 窗口 %d s 没有退出' % (RUN_S + 90))
            return 1
        check(proc.returncode == 0,
              '0x%s: shell exit 0（实际 %d）' % (tag, proc.returncode))
        text = ''
        if os.path.isfile(log):
            with open(log, 'rb') as f:
                text = f.read().decode('utf-8', 'replace')
        check('input: key mask fixed to 0x%x' % mask in text,
              '0x%s: 日志记录了 key mask' % tag)
        lines = [l for l in text.splitlines() if '] text:' in l]
        check(len(lines) >= 1,
              '0x%s: 正文照常推进（实际 %d 条）' % (tag, len(lines)))
        calls = count_calls(code, trace, MENU_FN) if os.path.isfile(trace) else -1
        check(calls == 0,
              '0x%s: 系统菜单主函数 0x54C68 调用 0 次（实际 %d）'
              % (tag, calls))
        for p in (log, trace):
            if os.path.isfile(p):
                os.remove(p)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: --key-mask 生效；满掩码也打不开脚本侧系统菜单 —— '
          '第 338 轮已定位机制原因：0x3AD0F 的 pushint8 0 + jmpcond 在原版不跳 '
          '(jmpcond 只看类型字节)，我们的默认 VM 跳了，于是 0x3ADE2 的 InputGetDown '
          '与 0x3AF57 的菜单门控整段被跳过；位 9(0x200) 是脚本认定的菜单键，'
          '见 docs/ingame-menu.md 附五')
    return 0


if __name__ == '__main__':
    sys.exit(main())