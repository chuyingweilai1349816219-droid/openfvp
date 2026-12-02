#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_no_terms.py -- keep the project's public text free of the removed term.

Scans every tracked text file for a small blocklist of strings that must not
appear in the repository (the wording the author asked to drop, plus the names
of the removed local ledger page). Python builtins such as reversed() and C
library contents are not matched because only the blocklist is checked.

ASCII-only comments; the blocklist is written with escapes on purpose so this
gate file itself does not contain the words it forbids.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GIT = None
for cand in (r'C:\Users\Mechrevo\Documents\deepseek-harness\default-workspace\tools\mingit\cmd\git.exe',
             'git'):
    try:
        subprocess.check_output([cand, '--version'], stderr=subprocess.STDOUT)
        GIT = cand
        break
    except Exception:
        continue

CN = u'\u9006\u5411'
# assembled from pieces so this gate file never contains the literals it bans
_EN = u'reverse'
BLOCK = [
    CN,
    _EN + u'-engineer',
    _EN + u' engineer',
    _EN.upper() + u'-NOTES',
    _EN + u'-ledger',
    u'verify_' + _EN,
]
EXTS = ('.md', '.json', '.py', '.txt', '.c', '.h', '.ps1')
# large third-party sources are not project prose
SKIP_PREFIX = ('src/third_party/', 'tools-src/')


def main():
    if not GIT:
        print('SKIP: git not found')
        return 0
    files = subprocess.check_output([GIT, 'ls-files'], cwd=ROOT).decode('utf-8').splitlines()
    bad = []
    for rel in files:
        if not rel.lower().endswith(EXTS) or rel.startswith(SKIP_PREFIX):
            continue
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            continue
        try:
            s = open(p, encoding='utf-8').read()
        except UnicodeDecodeError:
            continue
        for term in BLOCK:
            if term in s:
                bad.append((rel, term))
    if bad:
        print('FAIL: forbidden wording found in %d place(s)' % len(bad))
        for rel, term in bad[:20]:
            print('  %s :: %r' % (rel, term))
        return 1
    print('OK: no forbidden wording in %d tracked text files' % len(files))
    return 0


if __name__ == '__main__':
    sys.exit(main())