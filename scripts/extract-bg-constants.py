#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-bg-constants.py -- per-member constants of the background-switch family.

For every member of ref/script-bg-family.json this script extracts, from the
decoded bytecode only (no guessing):

  title          : the string pushed right before `call 0x3AAEF`
  g862           : the int pushed right before `popglobal 862`
  variants       : every string starting with "BG" (in file order)
  compares       : every `pushstack S; pushint8/int16 C; [neg]; eq` pair -> (slot, C or -C)
  loader_186     : pc of the `call 0x3DB1F` (if any)
  loader_187     : pc of the `call 0x3DC4A` (if any)
  adds_b         : pc of `pushstring 'b'` (suffix for the second layer), if any
  clear_pc       : pc of `call 0x15486`

Usage:
  python scripts/extract-bg-constants.py               # summary
  python scripts/extract-bg-constants.py --json ref/script-bg-constants.json
  python scripts/extract-bg-constants.py --check

ASCII-only comments on purpose.
"""
import argparse
import bisect
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')
FAM = os.path.join(ROOT, 'ref', 'script-bg-family.json')
OUT = os.path.join(ROOT, 'ref', 'script-bg-constants.json')

BANNER = 0x3AAEF
CLEAR = 0x15486
LOAD186 = 0x3DB1F
LOAD187 = 0x3DC4A
INT8 = ('pushint8',)
INT16 = ('pushint16',)


def build():
    code = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932')
    ins = code.instr
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    bounds = {}
    for i, f in enumerate(inits):
        bounds[f] = inits[i + 1] if i + 1 < len(inits) else pcs[-1] + 1
    pos = {pc: i for i, pc in enumerate(pcs)}
    fam = json.load(io.open(FAM, encoding='utf-8'))['members']
    rows = []
    for m in fam:
        f = int(m['fn'], 16)
        hi = bounds[f]
        body = [pc for pc in pcs if f <= pc < hi]
        title = None
        title_pc = None
        g862 = None
        g862_writes = []
        variants = []
        variant_pcs = []
        compares = []
        load186 = load187 = adds_b = clear_pc = None
        calls = []
        for i, pc in enumerate(body):
            e = ins[pc]
            n, av = e[1], e[2]
            if n == 'call' and av:
                calls.append({'pc': '0x%05X' % pc, 'target': '0x%05X' % av[0]})
                if av[0] == BANNER:
                    # walk back to the nearest pushstring
                    for j in range(i - 1, max(-1, i - 4), -1):
                        if ins[body[j]][1] == 'pushstring':
                            title = ins[body[j]][2][0]
                            title_pc = body[j]
                            break
                elif av[0] == LOAD186 and load186 is None:
                    load186 = pc
                elif av[0] == LOAD187 and load187 is None:
                    load187 = pc
                elif av[0] == CLEAR and clear_pc is None:
                    clear_pc = pc
            elif n == 'popglobal' and av and av[0] == 862:
                src = None
                for j in range(i - 1, max(-1, i - 3), -1):
                    if ins[body[j]][1] in INT8 + INT16:
                        src = ins[body[j]][2][0]
                        break
                g862_writes.append({'pc': '0x%05X' % pc, 'value': src})
                if g862 is None:
                    g862 = src
            elif n == 'pushstring' and av:
                if av[0].startswith('BG'):
                    if av[0] not in variants:
                        variants.append(av[0])
                    variant_pcs.append({'pc': '0x%05X' % pc, 's': av[0]})
                if av[0] == 'b' and adds_b is None:
                    adds_b = pc
            elif n in INT8 + INT16 and av:
                # prev is pushstack, next is neq/eq (possibly after neg)
                if i > 0 and ins[body[i - 1]][1] == 'pushstack':
                    slot = ins[body[i - 1]][2][0]
                    k = 1
                    val = av[0]
                    if i + k < len(body) and ins[body[i + k]][1] == 'neg':
                        val = -val
                        k += 1
                    if i + k < len(body) and ins[body[i + k]][1] in ('eq', 'neq'):
                        is_neq = ins[body[i + k]][1] == 'neq'
                        compares.append({'pc': '0x%05X' % pc, 'slot': slot,
                                         'value': val, 'neq': is_neq})
        rows.append({
            'fn': m['fn'],
            'instr': m['instr'],
            'callers': m['callers'],
            'title': title,
            'title_pc': '0x%05X' % title_pc if title_pc else None,
            'g862': g862,
            'g862_writes': g862_writes,
            'variants': variants,
            'variant_pcs': variant_pcs,
            'compares': compares,
            'calls': calls,
            'clear_pc': '0x%05X' % clear_pc if clear_pc else None,
            'loader_186': '0x%05X' % load186 if load186 else None,
            'loader_187': '0x%05X' % load187 if load187 else None,
            'adds_b': '0x%05X' % adds_b if adds_b else None,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=None)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    rows = build()
    payload = {'schema': 'fvp-script-bg-constants/1',
               'source': 'ref/script-bg-family.json',
               'count': len(rows),
               'members': rows}
    txt = json.dumps(payload, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        old = io.open(OUT, encoding='utf-8').read()
        if old != txt:
            print('check: MISMATCH vs %s' % OUT)
            return 1
        print('check: OK (%d members)' % len(rows))
        return 0
    if a.json:
        io.open(a.json, 'w', encoding='utf-8', newline='\n').write(txt)
        print('wrote', a.json)
    print('members: %d' % len(rows))
    for r in rows[:8]:
        print('  %s title=%r g862=%r variants=%s b=%s' % (
            r['fn'], r['title'], r['g862'], r['variants'][:4], r['adds_b']))
    return 0


if __name__ == '__main__':
    sys.exit(main())