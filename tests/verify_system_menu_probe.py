#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：点右下角「系统」图标（fc_system_1, 图元 73）能走到菜单打开链的最后一道检查。

背景（2026-12-01，第 47 轮）：原版打开系统菜单**不是按 ESC/右键**，而是
点击图元 73（`fc_system_1`，图头 (1785,1010,40,40)，中心 (1805,1030)）。
脚本 `0x3BFEC..0x3C052`：

```
PrimHit(73) && global[131]!=true && global[1566]==0 && global[124]!=true
            && global[150]==true  && global[24]!=true
            && global[114]!=true  && global[116]!=true
            && (InputGetState/Down bit0)
=> global[121] = 8        # 进入系统菜单 UI 场景（0x3D17D -> 0x54C68）
```

实测（本门禁，`FVP_DBG_MENU=1` 打印那串 global）：

    [menu-dbg] hit73 g131=t0/0 g1566=t0/0 g124=t3/0 g150=t4/0 g24=t0/0
               g114=t4/0 g116=t4/0 ...
    PrimHit(73) 命中 4 次，但 0x54C68 调用 0 次

类型表：0=int、3=null、4=true。所以 `g150` 是 true（✓），**`g114`/`g116` 也是
true（✗）** —— 它们是"对话显示中"的忙标志，把菜单挡在最后一道门上。

本门禁钉住当前事实（将来修好 `g114/g116` 的清除时机时，第 3 条会显式失败）：

  1. 点击坐标进日志，`PrimHit(73)` 命中 >= 4 次；
  2. `FVP_DBG_MENU` 打出 `g150=t4`（true）与 `g114=t4`/`g116=t4`（挡路）；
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
RUN_S = 18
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
              'PrimHit 命中 >= 4 次（实际 %s）' % m.group(2))

    # FVP_DBG_MENU 打出的条件值
    check('[menu-dbg] hit73' in dbgtext, 'FVP_DBG_MENU 打出了 hit73 诊断')
    check('g150=t4/' in dbgtext, 'g150 是 true（允许输入的标志已就绪）')
    check('g114=t4/' in dbgtext, 'g114 是 true（对话显示中，挡住菜单）')
    check('g116=t4/' in dbgtext, 'g116 是 true（同上）')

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
          '系统菜单主函数 0x54C68 调用 0 次（实际 %d）——被 g114/g116 挡住'
          % menu_calls)

    for p in (log, dbg, trace):
        if os.path.isfile(p):
            os.remove(p)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 系统菜单的打开链定位到"最后一道门"——PrimHit(73) 命中、'
          'g150 已就绪，但 g114/g116（对话忙标志）把菜单挡住')
    return 0


if __name__ == '__main__':
    sys.exit(main())