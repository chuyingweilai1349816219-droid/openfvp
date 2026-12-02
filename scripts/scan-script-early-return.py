#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-early-return.py —— 找「入口就是 ret」的**被禁用函数**（第 223 轮）。

发现经过：
  读 `0x4229B`（`initstack[1,1]`）时看到 `0x4229E ret` 紧跟入口 —— 也就是说这个函数
  **一进去就返回**，后面 44 条指令全是不可达代码。这不是我猜的，是字节码直接给的。

规则（严格）：
  函数 = 以 `initstack` 为入口的区间；若入口的下一条指令就是 `ret`/`ret2`，
  则该函数是 **disabled**（永不执行函数体）。区间内剩余指令数一起记下来（= 死代码量）。

产物 `ref/script-early-returns.json`。
用法：
  python scripts/scan-script-early-return.py            # 打印 + 写 json
  python scripts/scan-script-early-return.py --check    # 只比对冻结 json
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

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-early-returns.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    pos = {p: i for i, p in enumerate(pcs)}
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    bounds = inits[1:] + [pcs[-1] + 1]
    targets = Counter(ins[p][2][0] for p in pcs if ins[p][1] == 'call')
    launched = set()
    for p in pcs:
        e = ins[p]
        if e[1] == 'syscall' and e[2] == [136]:
            prev = ins[pcs[pos[p] - 1]]
            if prev[1] in ('pushint16', 'pushint32') and prev[2]:
                launched.add(prev[2][0])

    rows = []
    for i, f in enumerate(inits):
        nxt = pos[f] + 1
        if nxt >= len(pcs):
            continue
        first = ins[pcs[nxt]]
        if first[1] not in ('ret', 'ret2'):
            continue
        body = [p for p in pcs if f <= p < bounds[i]]
        rows.append({
            'fn': '0x%05X' % f,
            'initstack': list(ins[f][2] or []),
            'ret_at': '0x%05X' % pcs[nxt],
            'body_instr': len(body),
            'dead_instr': len(body) - 2,
            'callers': targets.get(f, 0),
            'thread_entry': f in launched,
        })
    # 只看零调用桶里的（收尾阶段相关），其余另计
    zero = [r for r in rows if r['callers'] == 0 and not r['thread_entry']]
    res = {
        'schema': 'fvp-script-early-returns/1',
        'source': 'iroseka.hcb',
        'rule': ('a function is "disabled" when the instruction right after its '
                 'initstack entry is ret/ret2; its remaining body is unreachable'),
        'count_all': len(rows),
        'count_zero_call': len(zero),
        'dead_instr_zero_call': sum(r['dead_instr'] for r in zero),
        'functions': rows,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-early-returns.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        bad = [k for k in ('count_all', 'count_zero_call', 'dead_instr_zero_call')
               if old.get(k) != res.get(k)]
        if bad:
            print('check: FAIL 变化 %r' % bad)
            return 1
        print('check: OK（%d 个被禁用函数，其中零调用 %d 个 / %d 条死指令）'
              % (res['count_all'], res['count_zero_call'],
                 res['dead_instr_zero_call']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('disabled functions (entry then ret): %d total' % res['count_all'])
    print('  in the zero-call bucket: %d / dead instrs %d'
          % (res['count_zero_call'], res['dead_instr_zero_call']))
    for r in sorted(zero, key=lambda x: -x['dead_instr'])[:15]:
        print('  %s init=%r ret@%s body=%d dead=%d'
              % (r['fn'], r['initstack'], r['ret_at'], r['body_instr'],
                 r['dead_instr']))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())