#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-bg-family.py -- find the "background switch wrapper" function family.

Criterion (structural, no guessing):
  a function that calls 0x3AAEF (place-name banner) AND at least one of
  0x3DB1F (prim 186 background loader) / 0x3DC4A (prim 187 background loader).

Usage:
  python scripts/scan-bg-family.py            # print summary
  python scripts/scan-bg-family.py --json ref/script-bg-family.json
  python scripts/scan-bg-family.py --check    # recompute and compare frozen json

All comments in this file are ASCII on purpose (CJK comments have previously
caused silent mojibake writes).
"""
import argparse
import bisect
import io
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-bg-family.json')

NAME_BANNER = 0x3AAEF
LOADERS = (0x3DB1F, 0x3DC4A)


def build():
    data = io.open(HCB, 'rb').read()
    code = fvm_ref.Code(data, 'cp932')
    ins = code.instr
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    bounds = {}
    for i, f in enumerate(inits):
        bounds[f] = inits[i + 1] if i + 1 < len(inits) else pcs[-1] + 1

    def owner(pc):
        i = bisect.bisect_right(inits, pc) - 1
        return inits[i] if i >= 0 else None

    callees = defaultdict(set)
    calls = defaultdict(int)
    for pc in pcs:
        e = ins[pc]
        if e[1] == 'call':
            o = owner(pc)
            if o is not None:
                callees[o].add(e[2][0])
                calls[e[2][0]] += 1

    fam = []
    for f in sorted(bounds):
        s = callees.get(f, set())
        if NAME_BANNER in s and (set(LOADERS) & s):
            body = [pc for pc in pcs if f <= pc < bounds[f]]
            titles = []
            for pc in body:
                e = ins[pc]
                if e[1] == 'pushstring' and e[2]:
                    titles.append(e[2][0])
            fam.append({
                'fn': '0x%05X' % f,
                'instr': len(body),
                'callers': calls.get(f, 0),
                'titles': titles[:4],
                'uses_186': 0x3DB1F in s,
                'uses_187': 0x3DC4A in s,
            })
    return fam


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=None)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    fam = build()
    payload = {'schema': 'fvp-script-bg-family/1',
               'criterion': 'calls 0x3AAEF and (0x3DB1F or 0x3DC4A)',
               'count': len(fam),
               'members': fam}
    txt = json.dumps(payload, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        old = io.open(OUT, encoding='utf-8').read()
        if old != txt:
            print('check: MISMATCH vs %s' % OUT)
            return 1
        print('check: OK (%d members)' % len(fam))
        return 0
    if a.json:
        io.open(a.json, 'w', encoding='utf-8', newline='\n').write(txt)
        print('wrote', a.json)
    print('background-switch family: %d functions' % len(fam))
    for m in fam[:10]:
        print('  %s  instr=%d callers=%d titles=%s' % (m['fn'], m['instr'], m['callers'], m['titles']))
    return 0


if __name__ == '__main__':
    sys.exit(main())