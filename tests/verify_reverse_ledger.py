#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_reverse_ledger.py -- keep docs/reverse-ledger.md in sync with the data.

User rule (2026-12-02): every reverse-engineering result must land in the
dedicated reverse-engineering document. This gate makes silently falling
behind impossible:

  1. the document exists and carries the DeepSeek notice;
  2. its "current progress" table numbers match ref/script-functions.json,
     ref/remaining-g-assessment.json and ref/script-evidence-addresses.json;
  3. its per-round table reaches at least the newest round summarised in
     docs/status.md ("### 第 N 轮小结").

ASCII-only comments on purpose.
"""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, 'docs', 'reverse-ledger.md')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
ZERO = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
ASSESS = os.path.join(ROOT, 'ref', 'remaining-g-assessment.json')
EVID = os.path.join(ROOT, 'ref', 'script-evidence-addresses.json')
STATUS = os.path.join(ROOT, 'docs', 'status.md')


def num(s):
    return int(s.replace(',', '').replace('*', '').strip())


def main():
    errs = []
    if not os.path.isfile(DOC):
        print('FAIL: docs/reverse-ledger.md missing')
        return 1
    txt = io.open(DOC, encoding='utf-8').read()
    if u'以下内容由 DeepSeek 生成' not in txt:
        errs.append('missing DeepSeek notice')

    funcs = json.load(io.open(FUNCS, encoding='utf-8'))
    cm = {}
    for r in funcs['functions']:
        c = r.get('purpose_confidence')
        cm[c] = cm.get(c, 0) + 1
    a_main, g_main = cm.get('A', 0), cm.get('G', 0)

    assess = json.load(io.open(ASSESS, encoding='utf-8'))
    evid = json.load(io.open(EVID, encoding='utf-8'))

    m = re.search(r'主索引 A / G \|\s*\*\*([\d,]+) / ([\d,]+)\*\*', txt)
    if not m:
        errs.append('progress row "主索引 A / G" not found')
    else:
        if num(m.group(1)) != a_main or num(m.group(2)) != g_main:
            errs.append('progress A/G %s/%s != actual %d/%d'
                        % (m.group(1), m.group(2), a_main, g_main))

    m = re.search(r'剩余 G \|\s*\*\*([\d,]+) 条 / ([\d,]+) 条指令\*\*', txt)
    if not m:
        errs.append('progress row "剩余 G" not found')
    else:
        if num(m.group(1)) != assess['remaining_g']:
            errs.append('progress remaining G %s != %d' % (m.group(1), assess['remaining_g']))
        if num(m.group(2)) != assess['remaining_g_instr']:
            errs.append('progress remaining instr %s != %d'
                        % (m.group(2), assess['remaining_g_instr']))

    m = re.search(r'证据断言 \|\s*\*\*([\d,]+) 条 / (\d+) 条对不上\*\*', txt)
    if not m:
        errs.append('progress row "证据断言" not found')
    else:
        if num(m.group(1)) != evid['claims']:
            errs.append('progress claims %s != %d' % (m.group(1), evid['claims']))
        if int(m.group(2)) != evid['mismatch']:
            errs.append('progress mismatch %s != %d' % (m.group(2), evid['mismatch']))

    # ledger must not fall behind status.md
    newest_status = 0
    if os.path.isfile(STATUS):
        for mm in re.finditer(u'### 第 (\\d+) 轮小结', io.open(STATUS, encoding='utf-8').read()):
            newest_status = max(newest_status, int(mm.group(1)))
    rounds = [int(x) for x in re.findall(r'^\| (\d{3})(?:–|-)?\d*(?:–|-)?\d* \|', txt, re.M)]
    rounds += [int(x) for x in re.findall(r'^\| (\d{3})–(\d{3}) \|', txt, re.M) for x in x]
    newest_ledger = max(rounds) if rounds else 0
    if newest_status and newest_ledger < newest_status:
        errs.append('ledger newest round %d < status newest round %d'
                    % (newest_ledger, newest_status))
    if u'## 6. ' not in txt:
        errs.append('missing detailed section "## 6. "')

    if errs:
        print('FAIL:')
        for e in errs[:20]:
            print('  -', e)
        return 1
    print('OK: reverse ledger in sync (A %d / G %d; G %d / %d instr; claims %d; newest round %d)'
          % (a_main, g_main, assess['remaining_g'], assess['remaining_g_instr'],
             evid['claims'], newest_ledger))
    return 0


if __name__ == '__main__':
    sys.exit(main())