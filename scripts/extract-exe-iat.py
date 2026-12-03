#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-iat.py -- dump the Import Address Table of iroseka_HD.exe.

The engine calls Win32 through absolute IAT slots (e.g. `call *0x45d2ec`). The
disassembly (work/iroseka_HD.asm) shows only the slot address, not the symbol,
so every "what is this call" statement needs this table to be A-level instead
of a call-shape guess.

Usage:
  python scripts/extract-exe-iat.py                # print a summary + write json
  python scripts/extract-exe-iat.py --check        # compare with ref/exe-iat.json
  python scripts/extract-exe-iat.py --exe PATH     # other exe
  python scripts/extract-exe-iat.py --dump PATH    # reuse an objdump -p output

Output: ref/exe-iat.json
  {
    "exe": "<name>", "image_base": 4194304, "count": N,
    "dlls": ["IMM32.dll", ...],
    "entries": {"0x45d2ec": {"name": "timeGetTime", "dll": "WINMM.dll"}, ...}
  }

Notes
-----
* objdump prints thunk addresses as RVAs; this script adds the PE image base so
  the keys are the same absolute VAs that appear in the disassembly.
* All comments here are ASCII on purpose (CJK comments in scripts have produced
  silent mojibake before, see scripts/dump-script-fn.py).
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-iat.json')
DEFAULT_DUMP = os.path.join(ROOT, 'work', 'iroseka_imports.txt')
DEFAULT_EXE = os.path.join(os.path.expanduser('~'), 'Downloads',
                           '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD',
                           'iroseka_HD.exe')

IMAGE_BASE = re.compile(r'^ImageBase\s+([0-9a-fA-F]+)\s*$')
DLL_NAME = re.compile(r'^\s*DLL Name:\s*(\S+)\s*$')
ENTRY = re.compile(r'^\s*([0-9a-f]{8})\s+(.*)$')


def run_objdump(exe):
    """Return objdump -p text for exe (UTF-8, no locale surprises)."""
    out = subprocess.check_output(['objdump', '-p', exe],
                                  stderr=subprocess.STDOUT)
    return out.decode('utf-8', 'replace')


def read_text(path):
    with io.open(path, 'rb') as f:
        raw = f.read()
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return raw.decode('utf-16')
    return raw.decode('utf-8', 'replace')


def parse(text):
    base = 0x400000
    dlls = []
    entries = {}
    dll = None
    for line in text.splitlines():
        m = IMAGE_BASE.match(line.strip())
        if m:
            base = int(m.group(1), 16)
            continue
        m = DLL_NAME.match(line)
        if m:
            dll = m.group(1)
            if dll not in dlls:
                dlls.append(dll)
            continue
        m = ENTRY.match(line)
        if not m:
            continue
        rva = int(m.group(1), 16)
        parts = m.group(2).replace('\t', ' ').split()
        if len(parts) < 3:
            continue
        # columns: [Ordinal] [Hint] [Member-Name] [Bound-To]
        if parts[0] == '<none>' and len(parts) >= 3 and parts[2] != '<none>':
            name = parts[2]        # <none>  hint  Member-Name
        elif parts[0].isdigit() and parts[1] == '<none>':
            name = 'ordinal#%s' % parts[0]
        else:
            continue
        entries['0x%08x' % (base + rva)] = {'name': name, 'dll': dll}
    return base, dlls, entries


def build(exe):
    text = run_objdump(exe)
    base, dlls, entries = parse(text)
    return {
        'exe': os.path.basename(exe),
        'image_base': base,
        'count': len(entries),
        'dlls': dlls,
        'entries': entries,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--exe', default=DEFAULT_EXE)
    ap.add_argument('--dump', default=None,
                    help='reuse a saved objdump -p output instead of running it')
    ap.add_argument('--check', action='store_true',
                    help='only compare with ref/exe-iat.json (gate mode)')
    args = ap.parse_args(argv)

    if args.dump:
        text = read_text(args.dump)
        base, dlls, entries = parse(text)
        data = {'exe': os.path.basename(args.dump), 'image_base': base,
                'count': len(entries), 'dlls': dlls, 'entries': entries}
    else:
        if not os.path.isfile(args.exe):
            print('SKIP: exe not found: %s' % args.exe)
            return 0
        data = build(args.exe)

    if args.check:
        if not os.path.isfile(OUT_JSON):
            print('FAIL: %s missing' % OUT_JSON)
            return 1
        old = json.load(io.open(OUT_JSON, encoding='utf-8'))
        bad = 0
        for va, ent in sorted(old.get('entries', {}).items()):
            now = data['entries'].get(va)
            if now is None or now['name'] != ent['name']:
                bad += 1
                print('MISMATCH %s: %r -> %r' % (va, ent.get('name'),
                                                 (now or {}).get('name')))
        if bad:
            print('FAIL: %d mismatch(es)' % bad)
            return 1
        print('OK: %d IAT entries match ref/exe-iat.json' %
              len(old.get('entries', {})))
        return 0

    with io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True))
        f.write('\n')
    print('image base 0x%x, %d entries, dlls: %s'
          % (data['image_base'], data['count'], ', '.join(data['dlls'])))
    for va in ('0x0045d2ec', '0x0045d060', '0x0045d270'):
        ent = data['entries'].get(va)
        if ent:
            print('  %s %s (%s)' % (va, ent['name'], ent['dll']))
    print('wrote %s' % OUT_JSON)
    return 0


if __name__ == '__main__':
    sys.exit(main())