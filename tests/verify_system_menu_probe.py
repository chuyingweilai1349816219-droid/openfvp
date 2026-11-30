#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：系统菜单检查所在的 UI 函数在**正文路径里根本不执行**（对第 47 轮的更正）。

第 47 轮把 `0x3BFEC..0x3C052`（`PrimHit(73)` + 一串 global → `global[121]=8`
打开菜单）当成"点图元 73 就能开菜单"。第 48 轮用 pctrace 更正：

| 事实 | 证据 |
|---|---|
| 那个检查在函数 `0x3BBC2` 里，唯一调用者是 `0x5B127`（主循环区） | `initstack` + `call` 扫描 |
| 20 s 正文 trace 里 `0x3BBC2` 调用 **0 次**；`0x5Bxxx` 页 **0 次** | `--pctrace` 统计 |
| `PrimHit(73)` 的 4 次命中来自 hover 表（`0x38239`，`0x37F8B` 函数） | 0x38200..0x38292 反汇编 |
| exe 里没有 `sys_save_1` / `sys_load_1` / `menu_bg` 字符串（`find()` 返回 -1），也没有 `0x54C68`/`0x54520` 的引用 | exe 反汇编 + 字符串扫描 |

所以：菜单检查代码在正文路径里**从没被执行**，"点 73 打开菜单"不成立；
`FVP_DBG_MENU` 打出来的那串 global 是 hover 调用时的快照，不能当作"卡在
g114/g116"的结论。

本门禁钉住当前事实（将来正文路径接上菜单入口时，第 2、3 条会显式失败）：

  1. 点击 (1805,1030) 后 `PrimHit(73)` 命中 >= 4 次（hover 表）；
  2. `0x3BBC2`（含菜单检查的 UI 函数）调用 0 次；
  3. `0x54C68`（菜单主函数）调用 0 次。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_system_menu_probe.py
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
RUN_S = 20
MENU_UI_FN = 0x3BBC2
MENU_MAIN_FN = 0x54C68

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
    log = os.path.join(OUT, 'system-menu-probe.log')
    dbg = os.path.join(OUT, 'system-menu-probe.dbg')
    trace = os.path.join(OUT, 'system-menu-probe.pctrace')
    for p in (log, dbg, trace):
        if os.path.isfile(p):
            os.remove(p)

    cmdline = ('set FVP_DBG_MENU=1&& "%s" --game "%s" --script iroseka.hcb '
               '--opening --title-menu --pick 0 --auto-click 15000 '
               '--click-xy 1805,1030 --run-seconds %d --no-audio '
               '--pctrace "%s" --log "%s" 2> "%s"'
               % (SHELL, GAME, RUN_S, trace, log, dbg))
    print('run: ' + ' '.join(cmdline.split())[:180] + ' ...')
    try:
        proc = subprocess.run(cmdline, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,
                              timeout=RUN_S + 90)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 %d s 没有退出' % (RUN_S + 90))
        return 1
    check(proc.returncode == 0, 'shell exit 0（实际 %d）' % proc.returncode)

    text = ''
    if os.path.isfile(log):
        with open(log, 'rb') as f:
            text = f.read().decode('utf-8', 'replace')
    dbgtext = ''
    if os.path.isfile(dbg):
        with open(dbg, 'rb') as f:
            dbgtext = f.read().decode('utf-8', 'replace')

    check('click edge at canvas (1805,1030)' in text,
          '点击落在 fc_system_1 中心 (1805,1030)')
    m = re.search(r'prim hit\s+(\d+) call\(s\), (\d+) hit\(s\)', text)
    check(m is not None, '日志里有 prim hit 汇总')
    if m is not None:
        check(int(m.group(2)) >= 4,
              'PrimHit(73) 命中 >= 4 次（实际 %s）' % m.group(2))
    check('[menu-dbg] hit73' in dbgtext,
          'FVP_DBG_MENU 打出了 hit73（hover 调用时的 global 快照）')

    ui_calls = 0
    menu_calls = 0
    pages_5b = 0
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
                if pc >> 12 == 0x5B:
                    pages_5b += 1
                ins = code.instr.get(pc)
                if ins is not None and ins[1] == 'call':
                    if ins[2][0] == MENU_UI_FN:
                        ui_calls += 1
                    elif ins[2][0] == MENU_MAIN_FN:
                        menu_calls += 1
    check(ui_calls == 0,
          '含菜单检查的 UI 函数 0x3BBC2 调用 0 次（实际 %d）' % ui_calls)
    check(menu_calls == 0,
          '菜单主函数 0x54C68 调用 0 次（实际 %d）' % menu_calls)
    check(pages_5b <= 2,
          'trace 里 0x5Bxxx 页 <= 2 条（主循环在正文里几乎不执行，实际 %d）'
          % pages_5b)

    for p in (log, dbg, trace):
        if os.path.isfile(p):
            os.remove(p)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 正文路径不执行主循环 UI（0x3BBC2）；PrimHit(73) 的命中来自 '
          'hover 表——"点 73 打开菜单"已被证伪（见 CHANGELOG 一百九十续）')
    return 0


if __name__ == '__main__':
    sys.exit(main())