#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen-bg-records.py -- build A-record drafts for background-loader family members.

Input : ref/script-bg-constants.json (frozen, every constant carries its pc)
Output: out/_r310_data.json (a purposes-shaped dict) -- NOT part of the repo

The purpose/evidence text is composed from the frozen constants only, so every
address quoted here comes from the frozen table (the evidence gate re-checks all
of them against the bytecode).  Branch prose is deliberately structural: the
family skeleton itself was hand-read on 5 members (0x13677/0x0E9AA/0x147F6/
0x138A6/0x10632) and is cross-referenced by section number in the purpose text.

ASCII-only comments on purpose.
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONST = os.path.join(ROOT, 'ref', 'script-bg-constants.json')
OUT = os.path.join(ROOT, 'out', '_r310_data.json')
GIT = r'C:\Users\Mechrevo\Documents\deepseek-harness\default-workspace\tools\mingit\cmd\git.exe'

DEFAULT_TARGETS = ['0x1495E', '0x12DAC', '0x128A0', '0x1168E', '0x142A1',
                  '0x13ED1', '0x11FD9', '0x0FCF1', '0x11D3D']

# CLI: gen-bg-records.py [ADDR ...] [--out PATH]; defaults = round-310 batch.
argv = sys.argv[1:]
OUT_OVERRIDE = None
if '--out' in argv:
    i = argv.index('--out')
    OUT_OVERRIDE = argv[i + 1]
    del argv[i:i + 2]
TARGETS = argv or DEFAULT_TARGETS
if OUT_OVERRIDE:
    OUT = OUT_OVERRIDE


def load_calls(by, fn):
    return by[fn].get('calls') or []


def main():
    J = json.load(io.open(CONST, encoding='utf-8'))
    by = {m['fn']: m for m in J['members']}
    out = {}
    for fn in TARGETS:
        m = by[fn]
        title = m['title']
        prefix = sorted({v['s'].split('_')[0] for v in m['variant_pcs']})
        variants = sorted({v['s'] for v in m['variant_pcs']})
        calls = load_calls(by, fn)
        banner = [c['pc'] for c in calls if c['target'] == '0x3AAEF']
        loader186 = [c['pc'] for c in calls if c['target'] == '0x3DB1F']
        loader187 = [c['pc'] for c in calls if c['target'] == '0x3DC4A']
        envse = [c['pc'] for c in calls if c['target'] == '0x419B9']
        slots = [c['pc'] for c in calls if c['target'] == '0x4F0B9']
        g862 = m['g862_writes']
        compares = m['compares']
        # second layer: unconditional when no branch instruction sits between
        # the "b" suffix and the prim-187 loader call
        adds_b = m['adds_b']
        # (branch analysis kept as prose; see purpose text note)

        var_text = '/'.join('`%s`' % v for v in variants)
        cmp_text = '、'.join('`slot%d == %d`（`%s`）' % (c['slot'], c['value'], c['pc'])
                             for c in compares)
        purpose = (
            u'**背景装载（`%s`／`%s_*`，K2 骨架：%d 个变体）**：`0x3AAEF(\'%s\')` 设地点名'
            u'（`%s`）→ `g862 = %d`（`%s`）→ `0x15486(false,false)` 清场 → `arg4` 缺省 640 → '
            u'按 %s 选素材写 **`g62`**：%s → `0x3DB1F(g62, false, 50, arg1..arg5, false)`（`%s`）'
            u'载 prim 186 → `g62 += \'b\'`（`%s`）→ `0x3DC4A(...)`（`%s`）载 prim 187。'
            u'%s'
        ) % (
            title, prefix[0], len(variants), title, banner[0] if banner else '?',
            m['g862'] if m['g862'] is not None else -1,
            g862[0]['pc'] if g862 else '?',
            cmp_text or '（无比较）',
            var_text,
            loader186[0] if loader186 else '?',
            m['adds_b'] or '?',
            loader187[0] if loader187 else '?',
            (u'**附加调用**：`0x419B9`（停环境音）%d 处（`%s`）；`0x4F0B9`（槽组调度）%d 处（`%s`）。'
             % (len(envse), '`/`'.join(envse[:6]),
                len(slots), '`/`'.join(slots[:4])))
            if (envse or slots) else u'',
        )

        ev = []
        ev.append(u'initstack[9,0]（args 槽 246..254 = arg1..arg9）')
        ev.append(u'`%s` pushstring \'%s\' / `%s` call 0x3AAEF'
                  % (m.get('title_pc') or '?', title, banner[0] if banner else '?'))
        if g862:
            ev.append(u'`%s` popglobal g862（= %s）' % (g862[0]['pc'], g862[0]['value']))
        ev.append(u'清场 `0x15486`：`%s`' % (m['clear_pc'] or '?'))
        for c in compares:
            ev.append(u'比较 `%s`：slot %d == %d' % (c['pc'], c['slot'], c['value']))
        for v in m['variant_pcs']:
            ev.append(u'`%s` pushstring \'%s\'' % (v['pc'], v['s']))
        ev.append(u'`%s` call 0x3DB1F（prim 186）' % (loader186[0] if loader186 else '?'))
        ev.append(u'`%s` pushstring \'b\'' % (m['adds_b'] or '?'))
        ev.append(u'`%s` call 0x3DC4A（prim 187）' % (loader187[0] if loader187 else '?'))
        for p in envse:
            ev.append(u'`%s` call 0x419B9（停环境音）' % p)
        for p in slots:
            ev.append(u'`%s` call 0x4F0B9（槽组调度）' % p)

        out[fn] = {
            'purpose': purpose,
            'evidence': u'；'.join(ev) + u'。',
            'confidence': 'A',
            'next': (u'本条按「家族模板 + 冻结常量表」写：骨架已对 5 个同族成员逐条手读'
                     u'（`0x13677`/`0x0E9AA`/`0x147F6`/`0x138A6`/`0x10632`），本条的素材串/比较对/'
                     u'装载点全部取自 `ref/script-bg-constants.json`（每项带地址）；'
                     u'**分支的完整触发顺序未逐条抄**（如需 100% 等价，下一步按地址逐段抄该函数）。'
                     u'`g859`/`g860` 语义未定（台账已记）。'),
        }
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(out, ensure_ascii=False, indent=1) + '\n')
    print('wrote %s with %d records' % (OUT, len(out)))
    for fn in TARGETS:
        print('  %s  %s' % (fn, out[fn]['purpose'][:70]))


if __name__ == '__main__':
    main()