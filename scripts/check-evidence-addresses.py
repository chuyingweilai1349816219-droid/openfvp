#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check-evidence-addresses.py —— 「地址 + 指令名」断言的机检（零猜测铁律的守卫）。

问题：结论源里到处是「`0x235D2 syscall 79`」这种断言。人写的地址会写错（偏一两条指令、
手算 hex 出错），机器生成的地址也可能因为「假定固定指令长度」（`f+3`/`f+6`）而错位。
只要地址和指令名对不上，这条证据就**追溯不到字节**，等于没证。

本脚本把每条断言抽出来逐个核对：
  1. 取文本里形如 `0xNNNNN` + 指令名的片段（指令名取自 HCB 里真实出现的 opcode 集合）；
  2. 该地址必须是**真实指令起点**，且该处的 opcode 与声称的一致；
  3. 不一致的列出来（附「±16 字节内最近的同 opcode 指令」作为修复建议）。

`--check` 模式：有任一不一致就非零退出。`--fix` 不做（修复要人确认，避免自动改坏语义）。

用法：
  python scripts/check-evidence-addresses.py
  python scripts/check-evidence-addresses.py --check
"""
import argparse
import bisect
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-evidence-addresses.json')

SOURCES = [
    'script-purposes.json',
    'script-zero-purposes.json',
    'script-purposes-lifted.json',
    'script-purposes-tables.json',
    'script-purposes-textwindow.json',
    'script-purposes-assetdispatch.json',
    'script-purposes-multistate.json',
    'script-twin-lifts.json',
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    ops = sorted({ins[p][1] for p in ins})
    opalt = '|'.join(re.escape(o) for o in ops)
    pat = re.compile(r'0x([0-9A-F]{4,6})\s*`?\s*(%s)\b' % opalt)

    total = 0
    bad = []
    for fn in SOURCES:
        p = os.path.join(ROOT, 'ref', fn)
        if not os.path.isfile(p):
            continue
        J = json.load(io.open(p, encoding='utf-8'))
        body = J.get('purposes') or {}
        for k, v in body.items():
            if not isinstance(v, dict):
                continue
            for field, txt in v.items():
                if not isinstance(txt, str):
                    continue
                for m in pat.finditer(txt):
                    pc = int(m.group(1), 16)
                    want = m.group(2)
                    total += 1
                    got = ins.get(pc)
                    if got is not None and got[1] == want:
                        continue
                    i = bisect.bisect_left(pcs, pc - 16)
                    cand = [q for q in pcs[i:i + 40]
                            if -16 <= q - pc <= 16 and ins[q][1] == want]
                    bad.append({
                        'source': fn, 'fn': k, 'field': field,
                        'claim_pc': '0x%05X' % pc, 'claim_op': want,
                        'actual_op': got[1] if got else '(not an instruction)',
                        'suggest': ['0x%05X' % q for q in cand[:4]],
                    })

    res = {
        'schema': 'fvp-script-evidence-addresses/1',
        'note': ('结论源里「地址 + 指令名」断言的机检结果。每条断言必须能落到 HCB 的真实指令起点，'
                 '且 opcode 与声称一致；不一致 = 该证据追溯不到字节。'),
        'sources': SOURCES,
        'claims': total,
        'mismatch': len(bad),
        'rows': bad,
    }
    if a.check:
        if bad:
            print('FAIL: %d / %d 条「地址+指令名」断言对不上字节：' % (len(bad), total))
            for r in bad[:20]:
                print('  %-30s %-8s %s %-10s 实为 %-10s 建议 %s'
                      % (r['source'], r['fn'], r['claim_pc'], r['claim_op'],
                         r['actual_op'], r['suggest']))
            return 1
        print('check: OK（%d 条「地址+指令名」断言全部落在真实指令上，opcode 一致）'
              % total)
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('claims %d, mismatch %d' % (total, len(bad)))
    for r in bad[:20]:
        print('  %-30s %-8s %s %-10s 实为 %-10s 建议 %s'
              % (r['source'], r['fn'], r['claim_pc'], r['claim_op'],
                 r['actual_op'], r['suggest']))
    print('wrote', OUT)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())