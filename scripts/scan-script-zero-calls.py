#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零调用桶画像：1,189 个既不被 call 也不被 ThreadStart 启动的函数。

只做「盘点」，不下语义结论：
  * 每个函数的规模、是否读/写全局、syscall 簇、体内字符串、是否读参数栈
  * 按「像入口」（有 syscall / 写全局 / 用参数）与「纯计算/死代码」分档
  * 输出 ref/script-zero-calls.json 供收尾阶段逐个填用途
"""
import io
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-zero-calls.json')


def main():
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    tab = {e['id']: e['name'] for e in
           json.load(io.open(os.path.join(ROOT, 'ref', 'cmd_table.json'),
                             encoding='utf-8'))}
    pcs = sorted(ins)
    pos = {p: i for i, p in enumerate(pcs)}
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    funcset = set(inits)
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}

    targets = Counter(ins[p][2][0] for p in pcs if ins[p][1] == 'call')
    launched = set()
    for p in pcs:
        e = ins[p]
        if e[1] == 'syscall' and e[2] == [136]:
            prev = ins[pcs[pos[p] - 1]]
            if prev[1] in ('pushint16', 'pushint32') and prev[2]:
                launched.add(prev[2][0])

    zero = [f for f in inits if targets.get(f, 0) == 0 and f not in launched]
    recs = []
    for f in zero:
        lo, hi = f, bounds[idx[f]]
        body = [p for p in pcs if lo <= p < hi]
        syscalls = Counter()
        greads, gwrites, garrs, strs = set(), set(), set(), []
        argc = ins[f][2][0] if ins[f][2] else 0
        locals_n = ins[f][2][1] if len(ins[f][2]) > 1 else 0
        arg_uses = set()
        calls = []
        for p in body:
            op, name, argv = ins[p]
            if name == 'syscall':
                syscalls[tab.get(argv[0], 'cmd%d' % argv[0])] += 1
            elif name == 'pushglobal':
                greads.add(argv[0])
            elif name == 'popglobal':
                gwrites.add(argv[0])
            elif name in ('garr_read', 'garr_write'):
                garrs.add(argv[0])
            elif name == 'pushstring' and len(strs) < 3:
                strs.append(argv[0])
            elif name == 'pushstack' and argv and argv[0] >= 247:
                arg_uses.add(argv[0])
            elif name == 'call':
                calls.append(argv[0])
        recs.append({
            'fn': '0x%05X' % f,
            'instr': len(body),
            'argc': argc,
            'locals': locals_n,
            'arg_slots_used': sorted('0x%05X' % s for s in arg_uses),
            'calls': sorted('0x%05X' % c for c in set(calls))[:8],
            'syscalls': dict(syscalls),
            'globals_written': ['g%d' % g for g in sorted(gwrites)][:10],
            'globals_read_n': len(greads),
            'garr': sorted(garrs),
            'strings': strs,
            'purpose': None,
            'purpose_evidence': None,
            'purpose_confidence': '?',
            'purpose_next': None,
        })

    recs.sort(key=lambda r: -r['instr'])
    bucket = Counter()
    for r in recs:
        if r['syscalls']:
            bucket['有 syscall'] += 1
        elif r['globals_written']:
            bucket['无 syscall 但写全局'] += 1
        elif r['instr'] >= 20:
            bucket['纯计算（≥20 条）'] += 1
        else:
            bucket['极小/空函数（<20 条）'] += 1
    total_instr = sum(r['instr'] for r in recs)
    out = {
        'schema': 'fvp-script-zero-calls/1',
        'source': 'iroseka.hcb',
        'rule': ('never called: no `call` targets it, and its address is not the '
                 'literal pushed right before `syscall 136 ThreadStart`'),
        'count': len(recs),
        'instr_total': total_instr,
        'profile': dict(bucket),
        'functions': recs,
    }
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(out, ensure_ascii=False, indent=1))
    print('zero-call bucket: %d functions / %d instrs (%.1f%% of 948,219)'
          % (len(recs), total_instr, 100.0 * total_instr / 948219))
    print('profile:', dict(bucket))
    print('top 15 by size:')
    for r in recs[:15]:
        print('  %s %5d instr argc=%d syscalls=%s globals_w=%d strings=%s'
              % (r['fn'], r['instr'], r['argc'],
                 ','.join(list(r['syscalls'])[:3]) or '-',
                 len(r['globals_written']),
                 (r['strings'][0][:24] if r['strings'] else '-')))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())