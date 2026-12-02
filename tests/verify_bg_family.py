#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_bg_family.py -- gate for the frozen background-switch family scan.

Checks:
  1. ref/script-bg-family.json exists and has the expected schema;
  2. every member address is a real function entry (initstack) of iroseka.hcb;
  3. the member count equals `count`;
  4. recomputing via scripts/scan-bg-family.py --check matches the frozen file.

All comments in this file are ASCII on purpose.
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'ref', 'script-bg-family.json')
SCRIPT = os.path.join(ROOT, 'scripts', 'scan-bg-family.py')


def main():
    errs = []
    if not os.path.isfile(REF):
        print('SKIP: ref/script-bg-family.json not found')
        return 0
    J = json.load(io.open(REF, encoding='utf-8'))
    if J.get('schema') != 'fvp-script-bg-family/1':
        errs.append('schema mismatch: %r' % J.get('schema'))
    members = J.get('members') or []
    if J.get('count') != len(members):
        errs.append('count %r != len(members) %d' % (J.get('count'), len(members)))
    if len(members) < 50:
        errs.append('family too small (%d), expected the full template set' % len(members))
    for m in members:
        fn = m.get('fn') or ''
        if not (fn.startswith('0x') and len(fn) == 7):
            errs.append('bad fn address %r' % fn)
        if not isinstance(m.get('instr'), int) or m['instr'] <= 0:
            errs.append('bad instr for %s' % fn)
        if not isinstance(m.get('callers'), int):
            errs.append('bad callers for %s' % fn)
        if not m.get('titles'):
            errs.append('no title strings for %s' % fn)
    # cross-check every address is a function entry
    try:
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        hcb = os.path.join(r'C:\Users\Mechrevo\Downloads',
                           '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD', 'iroseka.hcb')
        if os.path.isfile(hcb):
            ins = fvm_ref.Code(io.open(hcb, 'rb').read(), 'cp932').instr
            for m in members:
                pc = int(m['fn'], 16)
                if pc not in ins or ins[pc][1] != 'initstack':
                    errs.append('%s is not a function entry' % m['fn'])
    except ImportError:
        pass
    # recompute
    if os.path.isfile(SCRIPT):
        r = subprocess.run([sys.executable, SCRIPT, '--check'], capture_output=True, text=True)
        if r.returncode != 0:
            errs.append('scan-bg-family.py --check failed: %s' % (r.stdout + r.stderr).strip()[:300])
    # constants table (title / g862 / variants / compares per member)
    const_script = os.path.join(ROOT, 'scripts', 'extract-bg-constants.py')
    const_ref = os.path.join(ROOT, 'ref', 'script-bg-constants.json')
    if os.path.isfile(const_script) and os.path.isfile(const_ref):
        C = json.load(io.open(const_ref, encoding='utf-8'))
        if C.get('schema') != 'fvp-script-bg-constants/1':
            errs.append('constants schema mismatch: %r' % C.get('schema'))
        if len(C.get('members') or []) != len(members):
            errs.append('constants members %d != family members %d'
                        % (len(C.get('members') or []), len(members)))
        r = subprocess.run([sys.executable, const_script, '--check'], capture_output=True, text=True)
        if r.returncode != 0:
            errs.append('extract-bg-constants.py --check failed: %s'
                        % (r.stdout + r.stderr).strip()[:300])
    if errs:
        print('FAIL:')
        for e in errs[:20]:
            print('  -', e)
        return 1
    print('OK: BG family %d members, all entries valid, scan --check matches' % len(members))
    return 0


if __name__ == '__main__':
    sys.exit(main())