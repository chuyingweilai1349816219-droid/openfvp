#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：右下角快捷命令条（fc_*）的**命中链路**是通的。

用户报「右下角菜单不可用」。这一轮先用证据把问题切成两半：

  1. 图标画在哪、点击判定到不到 —— 已解；
  2. 命中之后脚本有没有执行命令（Load/Save 请求）—— **仍未解**，本门禁只钉 1。

实测（`out/qm.log`，点击画布 (1580,1030)）得到 11 个 fc_ 图元的真实矩形：

    id=55 img=(1585,1010,40,40)  fc_qload_1      ← (1580,1030) 差 5 px，没点到
    id=58 img=(1560,1035,40,40)  fc_qsave_1
    id=52 img=(1710,1035,40,40)  fc_wincls_1
    ...

换成图标中心 (1605,1030) 后 `FVP_DBG_PRIMHIT` 打出 `id=55 hit=1`，`prim hit`
统计从 `0 hit(s)` 变成 `4 hit(s)`。所以 `gfx_prim_hit` 的图头偏移 + 父链 +
UV 判定是对的；**点不动不是命中判定坏了**。

断言：
  1. 退出码 0；
  2. `--dump-prims` 里 11 个 `graph/fc_*` 图元都在，图片 40×40，
     图头坐标落在右下角 (1560..1850, 1000..1080)；
  3. 点击图标中心后 `FVP_DBG_PRIMHIT` 出现 `id=55 ... hit=1`；
  4. 汇总行 `prim hit` 的命中数 > 0。

已知限制（诚实负面，不在断言里锁死）：命中之后脚本没有发起 Load/Save
请求（`save/load request slot=-1`），快捷命令的执行路径仍待定位。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_quick_menu_hit.py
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
RUN_S = 26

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
    os.makedirs(OUT, exist_ok=True)

    log = os.path.join(OUT, 'quick-menu-hit.log')
    dbg = os.path.join(OUT, 'quick-menu-hit.dbg')
    for p in (log, dbg):
        if os.path.isfile(p):
            os.remove(p)

    # cmd 负责重定向 stderr（-mwindows 程序在 PowerShell 里直接 2> 拿不到）
    cmdline = ('set FVP_DBG_PRIMHIT=1&& "%s" --game "%s" --script iroseka.hcb '
               '--opening --title-menu --pick 0 --text-pace off '
               '--auto-click 15000 --click-xy 1605,1030 '
               '--run-seconds %d --no-audio --dump-prims --log "%s" 2> "%s"'
               % (SHELL, GAME, RUN_S, log, dbg))
    print('run: ' + ' '.join(cmdline.split())[:160] + ' ...')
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

    # 2. 11 个 fc_ 图元 + 图头坐标
    icons = {}
    for line in text.splitlines():
        m = re.search(r'prim id=(\d+).*tex=(\d+)x(\d+) name=graph/(fc_\w+)', line)
        if m:
            icons[m.group(4)] = int(m.group(1))
    check(len(icons) >= 11, 'fc_* 图元 ≥ 11 个（实际 %d）' % len(icons))
    base = re.findall(r'primhit\] id=(\d+)(?: flag=\d+)? hit=1[^\n]*img=\((\d+),(\d+),'
                      r'(\d+),(\d+)\)', dbgtext)
    check(len(base) > 0, '命中的图元带 img 偏移记录（实际 %d 条）' % len(base))
    in_corner = [b for b in base
                 if 1500 <= int(b[1]) <= 1900 and 980 <= int(b[2]) <= 1080
                 and int(b[3]) == 40 and int(b[4]) == 40]
    check(len(in_corner) > 0,
          '命中的图元是右下角 40x40 的 fc_ 按钮（实际 %d 条）' % len(in_corner))

    # 3. 点图标中心 → PrimHit 命中
    #    注：`FVP_DBG_PRIMHIT` 第 1b51c80 轮起多打了 `flag=%d`，这里用可容错的正则，
    #    不要求固定格式（否则格式一改门禁就假红）。
    check(re.search(r'id=55(?: flag=\d+)? hit=1', dbgtext) is not None,
          '点击 fc_qload_1 中心后 PrimHit 命中（id=55 hit=1）')

    # 4. 汇总行
    m = re.search(r'prim hit\s+(\d+) call\(s\), (\d+) hit\(s\)', text)
    check(m is not None, '日志里有 prim hit 汇总行')
    if m is not None:
        calls, hits = int(m.group(1)), int(m.group(2))
        check(hits > 0, 'prim hit 命中数 > 0（calls=%d hits=%d）'
              % (calls, hits))
        check(calls > 0, 'prim hit 调用数 > 0（calls=%d）' % calls)

    # 诚实负面：把"脚本没有发出命令"打印出来，但不作为断言（修好之后
    # 这条会自己变，不会把门禁卡成假失败）。
    if 'save/load' in text:
        line = [l for l in text.splitlines() if 'save/load' in l][-1]
        print('  note ' + line.strip())

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 快捷命令条的命中链路通（图头偏移/父链/UV 判定都对）；'
          '命中后的命令分发仍未实现，见 CHANGELOG 一百八十五续')
    return 0


if __name__ == '__main__':
    sys.exit(main())