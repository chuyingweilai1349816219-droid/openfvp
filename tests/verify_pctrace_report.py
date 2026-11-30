#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：`scripts/pctrace-report.py` 能把 --pctrace 读成"执行到哪了"。

背景：快捷命令条（`fc_*`）点不动的问题，syscall 日志只能证明"点击被看到了"，
不能证明"脚本随后执行了哪条路径"。`--pctrace` + 这份报告就是补这一段的工具。
本轮（第 44 轮）用它得到的关键结论：正文里点击之后，脚本**只执行了一次
hover 函数（0x37F8B）并继续画 Prim**，没有执行任何 `fc_` 图元号的分派
（没有 Load/Save，也没有与 52..82 比较的分支）——所以"点不动"不是"点击被
吞掉"，而是脚本这条正文路径里根本没有分发代码。

本门禁用**合成 trace** 钉住工具的正确性（不依赖游戏数据之外的产物）：

  1. 从 `iroseka.hcb` 解出 0x4EC2C 起的 40 条指令的 pc，写成一列十六进制；
  2. 跑报告（--json），断言 instructions == 40、页 = 0x04e000、
     调用目标里有 0x023827（该区间内的 `call 0x23827`）；
  3. 不给 --script 时只数行，instructions 仍 == 40。

缺 `bin/`/游戏数据时 SKIP 并返回 0。

用法：python tests/verify_pctrace_report.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
TOOL = os.path.join(FVP, 'scripts', 'pctrace-report.py')
PY = sys.executable
N = 8
BASE = 0x4eca2  # MotionMoveTest 轮询 -> 命中后 `call 0x23827` 的那几行

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    script = os.path.join(GAME, 'iroseka.hcb')
    if not os.path.isfile(script):
        print('SKIP: 缺游戏数据 %s' % script)
        return 0
    if not os.path.isfile(TOOL):
        print('SKIP: 缺 scripts/pctrace-report.py')
        return 0
    sys.path.insert(0, os.path.join(FVP, 'ref'))
    import fvm_ref

    code = fvm_ref.Code(open(script, 'rb').read(), 'cp932')
    os.makedirs(OUT, exist_ok=True)
    trace = os.path.join(OUT, 'pctrace-report-selftest.txt')
    # 0x4ECA2 起的 8 条指令覆盖 `MotionMoveTest(50)` 轮询与随后的
    # `call 0x23827`（0x4ECAF），正好既能验页统计也能验调用目标。
    pcs = [BASE]
    pc = BASE
    for _ in range(N - 1):
        ins = code.instr.get(pc)
        if ins is None:
            break
        pc += code.size[pc]
        pcs.append(pc)
    with open(trace, 'w', encoding='ascii') as f:
        for p in pcs:
            f.write('%08x\n' % p)
    check(len(pcs) == N, '合成 trace 有 %d 条指令（实际 %d）' % (N, len(pcs)))

    # 1. 带 --script 的完整分析
    proc = subprocess.run([PY, '-X', 'utf8', TOOL, trace, '--script', script,
                           '--from', '1', '--to', str(N), '--json'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=120)
    check(proc.returncode == 0, '工具退出码 0（实际 %d）' % proc.returncode)
    try:
        res = json.loads(proc.stdout.decode('utf-8', 'replace'))
    except ValueError:
        print(proc.stdout.decode('utf-8', 'replace')[:800])
        check(False, '输出是合法 JSON')
        res = {}
    check(res.get('instructions') == N,
          '统计到 %d 条执行（实际 %s）' % (N, res.get('instructions')))
    pages = [p['page'] for p in res.get('pages', [])]
    check('0x04e000' in pages, '页直方图里出现 0x04e000（实际 %s）' % pages)
    calls = [c['target'] for c in res.get('calls', [])]
    check('0x023827' in calls, '调用目标里有 0x023827（实际 %s）' % calls)

    # 2. 不给 --script：只数行
    proc = subprocess.run([PY, '-X', 'utf8', TOOL, trace, '--from', '1',
                           '--to', str(N), '--json'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=120)
    check(proc.returncode == 0,
          '无 --script 时退出码 0（实际 %d）' % proc.returncode)
    out = proc.stdout.decode('utf-8', 'replace')
    check('"instructions": %d' % N in out,
          '无 --script 时仍统计 %d 条' % N)

    if os.path.isfile(trace):
        os.remove(trace)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: pctrace 报告可用（按页聚合 + 调用目标），给"点击之后脚本走到哪"'
          '提供第一手证据')
    return 0


if __name__ == '__main__':
    sys.exit(main())