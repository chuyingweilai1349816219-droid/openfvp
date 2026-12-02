#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""dump-script-fn.py -- dump decoded script bytecode of one or more functions.

Usage:
  python scripts/dump-script-fn.py 0x42E9C 0x3F720 [--json out.json] [--limit N]

Function extent rule (same as scripts/scan-script-functions.py):
  a function starts at every `initstack` pc and ends right before the next
  `initstack` pc in file order.

All comments in this file are ASCII on purpose: writing CJK comments here has
previously produced silent mojibake, so keep it ASCII.
"""
import argparse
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


def load():
    data = io.open(HCB, 'rb').read()
    code = fvm_ref.Code(data, 'cp932')
    tab = {e['id']: e['name'] for e in
           json.load(io.open(os.path.join(ROOT, 'ref', 'cmd_table.json'), encoding='utf-8'))}
    return code, tab


def render(e, tab):
    op, name, args = e
    if name == 'syscall' and args:
        return '%s %d  ; %s' % (name, args[0], tab.get(args[0], '?'))
    if name == 'call' and args:
        return 'call 0x%05X' % args[0]
    if name == 'jmp' and args:
        return 'jmp 0x%05X' % args[0]
    if name == 'jmpcond' and args:
        return 'jmpcond 0x%05X' % args[0]
    if name == 'pushstring' and args:
        return 'pushstring %r' % (args[0],)
    if name in ('pushglobal', 'popglobal') and args:
        return '%s g%d' % (name, args[0])
    if name in ('pushstack', 'copystack') and args:
        return '%s slot%d' % (name, args[0])
    if name in ('garr_read', 'garr_write') and args:
        return '%s garr%d' % (name, args[0])
    if name in ('larr_read', 'larr_write') and args:
        return '%s [%d]' % (name, args[0])
    if name == 'initstack' and len(args) == 2:
        return 'initstack argc=%d locals=%d' % (args[0], args[1])
    if args:
        return '%s %s' % (name, ' '.join(str(a) for a in args))
    return name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('addrs', nargs='+')
    ap.add_argument('--json', default=None)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--skeleton', action='store_true',
                    help='only structural instructions')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    code, tab = load()
    ins = code.instr
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    bounds = {}
    for i, f in enumerate(inits):
        bounds[f] = inits[i + 1] if i + 1 < len(inits) else pcs[-1] + 1
    out = {}
    for s in a.addrs:
        f = int(s, 16)
        if f not in bounds:
            print('!! 0x%05X is not a function entry' % f)
            continue
        hi = bounds[f]
        body = [pc for pc in pcs if f <= pc < hi]
        if a.skeleton:
            keep = set()
            for i, pc in enumerate(body):
                n = ins[pc][1]
                if n in ('initstack', 'pushstring', 'call', 'jmp', 'jmpcond',
                         'syscall', 'popglobal', 'pushglobal'):
                    keep.add(pc)
                elif (n in ('pushint8', 'pushint16', 'pushint32') and i > 0
                      and ins[body[i - 1]][1] == 'pushstack'):
                    keep.add(pc)
                    keep.add(body[i - 1])
            body = sorted(keep)
        rows = []
        print('=== 0x%05X  instr=%d' % (f, len(body)))
        last = len(body) if not a.limit else min(len(body), a.limit)
        for pc in body[:last]:
            rows.append({'pc': '0x%05X' % pc, 'offset': pc,
                         'text': render(ins[pc], tab), 'args': ins[pc][2]})
            print('  0x%05X  %s' % (pc, render(ins[pc], tab)))
        if last < len(body):
            print('  ... (%d more)' % (len(body) - last))
        out['0x%05X' % f] = rows
    if a.json:
        io.open(a.json, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(out, ensure_ascii=False, indent=1))
        print('wrote', a.json)
    return 0


if __name__ == '__main__':
    sys.exit(main())