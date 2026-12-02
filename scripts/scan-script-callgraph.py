#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-callgraph.py —— 统计 iroseka.hcb 的函数规模与调用图。

用途：回答「穷尽逆向要多少工作量」的分母问题（见 docs/script-scale.md）。

口径：
  * 函数 = 以 `initstack` 指令为入口，区间到下一个入口为止
  * 调用边 = `call` 指令的立即数目标（不处理间接调用；实测 100% 目标落在入口上）
  * 「线程入口」= 被 `ThreadStart`（syscall 136）当常量压栈的函数地址，即
    `pushint8 <id>; pushint32 <addr>; syscall 136` 里的 addr（39/39 实测）

用法：
  python scripts/scan-script-callgraph.py            # 打印摘要
  python scripts/scan-script-callgraph.py --json F   # 另存 JSON
"""
import argparse
import bisect
import io
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=None)
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0

    data = io.open(HCB, 'rb').read()
    ins = fvm_ref.Code(data, 'cp932').instr
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    funcset = set(inits)
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}

    def fsize(f):
        lo, hi = inits[idx[f]], bounds[idx[f]]
        return bisect.bisect_right(pcs, hi - 1) - bisect.bisect_right(pcs, lo - 1)

    calls = [(pc, ins[pc][2][0]) for pc in pcs if ins[pc][1] == 'call']
    targets = Counter(t for _, t in calls)
    entry_targets = {t for t in targets if t in funcset}

    # 「线程入口」口径（第 219 轮订正）：
    # 旧口径 = 任意 pushint16/32 的立即数恰好等于某函数入口。这会误判数值巧合，
    #   例如 `pushint16 776` 的 776 == 0x308 被当成入口 0x00308（实为
    #   `initstack[3,0]` thunk → 0x117，见 docs/script-map.md §10）。
    # 新口径 = 只认 `ThreadStart`（syscall 136，argc=2）的前一条指令：
    #   `call` 约定 arg1 = 最后压栈，所以地址就是紧邻的那条 pushint16/32。
    #   实测 39 处 ThreadStart 全部是 `pushint8 <id>; pushint32 <addr>; syscall 136`。
    pos = {pc: i for i, pc in enumerate(pcs)}
    pushed = set()
    thread_start_sites = 0
    for pc in pcs:
        e = ins[pc]
        if e[1] != 'syscall' or not e[2] or e[2][0] != 136:
            continue
        j = pos[pc] - 1
        if j < 0:
            continue
        prev = ins[pcs[j]]
        if prev[1] in ('pushint16', 'pushint32') and prev[2]:
            thread_start_sites += 1
            if prev[2][0] in funcset:
                pushed.add(prev[2][0])

    called = [f for f in inits if targets.get(f, 0) > 0]
    never = [f for f in inits if targets.get(f, 0) == 0]
    never_only = [f for f in never if f not in pushed]

    dist = Counter()
    for f in inits:
        c = targets.get(f, 0)
        dist['0' if c == 0 else '1' if c == 1 else '2-5' if c <= 5 else
             '6-20' if c <= 20 else '21+'] += 1

    res = {
        'hcb_bytes': len(data),
        'instructions': len(pcs),
        'functions': len(inits),
        'call_instructions': len(calls),
        'distinct_call_targets': len(targets),
        'entry_targets': len(entry_targets),
        'instr_total': len(pcs),
        'instr_called': sum(fsize(f) for f in called),
        'instr_never_called': sum(fsize(f) for f in never),
        'never_called': len(never),
        'thread_start_sites': thread_start_sites,
        'thread_entries': len(pushed),
        'never_but_pushed': len(never) - len(never_only),
        'never_only': len(never_only),
        'instr_never_only': sum(fsize(f) for f in never_only),
        'caller_distribution': dict(dist),
    }
    res['share_called_pct'] = round(100.0 * res['instr_called'] / res['instr_total'], 1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if a.json:
        io.open(a.json, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())