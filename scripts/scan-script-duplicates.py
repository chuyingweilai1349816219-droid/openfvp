#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-duplicates.py —— 零调用桶里「逐条指令完全相同」的死副本检测。

为什么有用（第 222 轮）：
  零调用桶 1,189 个里，很大一部分不是「未知语义」，而是**活函数的未引用副本**
  （同一段指令流被复制了一份、调用点只指到其中一份）。对这类函数我们不需要重新逆语义：
  只要证明「body 与某个被调用函数逐条相同」，就能把用途写成
  「= <活函数> 的副本」，并把语义继承过来（证据是两个地址区间逐条一致）。

口径（严格，不模糊匹配）：
  * body = [fn, next_initstack) 区间内每条指令的 (opcode 名字, 参数元组)，逐条比较；
  * 只认**完全相等**（不做寄存器/常量归一，不做相似度）；
  * 「活」= 该函数地址至少被一条 `call` 指向，或被 `ThreadStart` 启动。

产物 `ref/script-duplicates.json`：
  groups: [{hash, instr, live: [...], dead: [...]}]
用法：
  python scripts/scan-script-duplicates.py            # 打印摘要 + 写 json
  python scripts/scan-script-duplicates.py --check    # 只比对冻结 JSON
"""
import argparse
import hashlib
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
OUT = os.path.join(ROOT, 'ref', 'script-duplicates.json')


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

    def body(f, i):
        return [(ins[p][1], tuple(ins[p][2] or ()))
                for p in pcs if f <= p < bounds[i]]

    # 单遍构建：按函数归属切段，避免 O(n^2)
    import bisect
    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    bodies = defaultdict(list)
    for p, f in zip(pcs, owner):
        bodies[f].append((ins[p][1], tuple(ins[p][2] or ())))

    groups = defaultdict(list)
    sizes = {}
    for i, f in enumerate(inits):
        b = bodies.get(f, [])
        sizes[f] = len(b)
        key = hashlib.sha1(repr(b).encode('utf-8')).hexdigest()[:16]
        groups[key].append(f)

    live_of = {f: (targets.get(f, 0) > 0 or f in launched) for f in inits}
    out_groups = []
    dead_with_live = 0
    dead_instr = 0
    for key, fns in groups.items():
        if len(fns) < 2:
            continue
        live = sorted(f for f in fns if live_of[f])
        dead = sorted(f for f in fns if not live_of[f])
        if not live or not dead:
            continue
        out_groups.append({'hash': key, 'instr': sizes[fns[0]],
                           'live': ['0x%05X' % f for f in live],
                           'dead': ['0x%05X' % f for f in dead]})
        dead_with_live += len(dead)
        dead_instr += sizes[fns[0]] * len(dead)
    out_groups.sort(key=lambda g: (-g['instr'], -len(g['dead'])))

    # 只有零调用成员互相重复（没有活孪生）的组，单独统计
    dead_only_groups = [k for k, v in groups.items()
                        if len(v) >= 2 and not any(live_of[f] for f in v)]
    res = {
        'schema': 'fvp-script-duplicates/1',
        'source': 'iroseka.hcb',
        'rule': ('function body = every instruction in [fn, next initstack); '
                 'groups are exact byte-equal instruction streams; a zero-call '
                 'member of a group that also has a live member is a dead copy'),
        'groups_with_live_twin': len(out_groups),
        'dead_copies': dead_with_live,
        'dead_copy_instr': dead_instr,
        'dead_only_groups': len(dead_only_groups),
        'groups': out_groups,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-duplicates.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        bad = [k for k in ('groups_with_live_twin', 'dead_copies',
                           'dead_copy_instr', 'dead_only_groups')
               if old.get(k) != res.get(k)]
        if bad:
            print('check: FAIL 字段变化 %r' % bad)
            return 1
        print('check: OK（%d 组含活孪生 / %d 个死副本 / %d 条指令）'
              % (res['groups_with_live_twin'], res['dead_copies'],
                 res['dead_copy_instr']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('groups with a live twin: %d' % res['groups_with_live_twin'])
    print('dead copies: %d functions / %d instrs (%.1f%% of the zero-call bucket)'
          % (res['dead_copies'], res['dead_copy_instr'],
             100.0 * res['dead_copies'] / 1189))
    print('zero-call-only groups (no live twin): %d' % res['dead_only_groups'])
    print('top 10 groups by size:')
    for g in out_groups[:10]:
        print('  %5d instr  live %s  dead %s'
              % (g['instr'], g['live'][:3], g['dead'][:4]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())