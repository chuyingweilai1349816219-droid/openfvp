#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-vm-opcodes.py -- dump the engine's bytecode dispatcher table.

The VM executor is 0x445440: it fetches one byte from the thread's code stream and does

    0x4454C7  mov 0x4815e0(,%edx,4),%eax
    0x4454D0  call *%eax

so the opcode-to-handler table lives at 0x4815E0 (256 dwords). That address sits in the
uninitialised gap between .data (ends 0x481400) and .rsrc (starts 0x484000), i.e. the table
is NOT in the file image: it is registered at startup by straight-line code at 0x4463E0:

    0x4463E0  movl $0x41a550,0x4815e0
    0x4463EA  movl $0x445890,0x4815e4
    ...

This script recovers the registration list from the disassembly, so the table becomes
verifiable evidence instead of a claim.

Usage:
  python scripts/extract-exe-vm-opcodes.py            # print summary + write json
  python scripts/extract-exe-vm-opcodes.py --check    # gate mode (compare with ref)
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT = os.path.join(ROOT, 'ref', 'exe-vm-opcodes.json')

BASE = 0x4815E0
COUNT = 256
STORES = re.compile(r'movl\s+\$0x([0-9a-f]{6,8}),(0x481[0-9a-f]{3})\s*$')
DISPATCH = re.compile(r'mov\s+0x4815e0\(,%edx,4\),%eax')


def parse():
    """Walk the registration block in order; stop at the first break.

    The block is a contiguous run of `movl $handler, base+4*k` with k = 0,1,2,...,
    so requiring an exact chain (and stopping when it breaks) rejects unrelated
    `movl $imm, 0x481xxx` stores elsewhere in .text (security cookie, globals).
    """
    regs = {}
    dispatch_pc = None
    next_addr = BASE
    started = False
    with io.open(ASM, encoding='utf-8', errors='replace') as f:
        for line in f:
            if dispatch_pc is None and DISPATCH.search(line):
                dispatch_pc = line.split(':')[0].strip()
            m = STORES.search(line.rstrip())
            if not m:
                continue
            handler = int(m.group(1), 16)
            addr = int(m.group(2), 16)
            if not started:
                if addr != BASE:
                    continue
                started = True
            elif addr != next_addr:
                break
            regs[(addr - BASE) // 4] = handler
            next_addr = addr + 4
    return regs, dispatch_pc


def build():
    regs, dispatch_pc = parse()
    opcodes = {}
    for op in range(COUNT):
        if op in regs:
            opcodes[str(op)] = '0x%06x' % regs[op]
    hist = {}
    for h in regs.values():
        hist[h] = hist.get(h, 0) + 1
    shared = sorted(((n, '0x%06x' % h) for h, n in hist.items() if n > 1),
                    reverse=True)
    return {
        'table_base': '0x%06x' % BASE,
        'dispatch_pc': dispatch_pc or '?',
        'slots': COUNT,
        'registered': len(regs),
        'missing_slots': [op for op in range(COUNT) if op not in regs],
        'distinct_handlers': len(hist),
        'first_opcode': min(regs) if regs else None,
        'last_opcode': max(regs) if regs else None,
        'opcodes': dict(sorted(opcodes.items(), key=lambda kv: int(kv[0]))),
        'shared_handlers': [{'handler': h, 'slots': n} for n, h in shared],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    opt = ap.parse_args(argv)
    if not os.path.isfile(ASM):
        print('SKIP: missing %s (work/ is not in the repo)' % ASM)
        return 0
    data = build()
    if opt.check:
        if not os.path.isfile(OUT):
            print('FAIL: missing baseline %s' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old != data:
            print('FAIL: %s differs from a fresh extraction' % OUT)
            return 1
        print('OK: %s matches (%d slots registered)'
              % (OUT, data['registered']))
        return 0
    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True))
        f.write('\n')
    print('table base %s (dispatch at %s)' % (data['table_base'],
                                              data['dispatch_pc']))
    print('registered %d / %d slots, %d distinct handlers, opcodes %r..%r'
          % (data['registered'], data['slots'], data['distinct_handlers'],
             data['first_opcode'], data['last_opcode']))
    if data['missing_slots']:
        print('missing slots: %r' % (data['missing_slots'][:16],))
    for rec in data['shared_handlers'][:8]:
        print('  shared: %s used by %d slots' % (rec['handler'], rec['slots']))
    print('wrote %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())