#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-name-wrappers.py —— 「名前（角色名）显示包装」族按模板抬 A（第 249/250 轮）。

族签名（第 248 轮由 `0x00004` 手读定下）：
  `callees` 含 `0x6BCCD`（表项 getter）与 `0x3A0A0`（名前/台词窗口文本设置）；
  体内若干组「`pushstring` 名字串（1~2 个）→ `call 0x3A0A0` → `call 0x7618D|0x7619B`（刷新）」；
  开头 `g222 = N`（**该包装的角色/说话者 id**）+ `0x1476(g222)`（说话者配色）；
  尾部 `g282 = 0x6BCCD(N)`。

第 250 轮补上 **`arg2` 取值 → 名字串组** 的映射：每组的入口守卫是
`pushstack 253 / pushint8 k [/ neg] / eq / jmpcond <target>`（target 越过该组），
`arg2 == k`（有 `neg` 则 `-k`）；找不到守卫的组 = else / 其它。

输出 `ref/script-purposes-namewrappers.json`（confidence=A）。

用法：
  python scripts/extract-name-wrappers.py
  python scripts/extract-name-wrappers.py --check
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

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
ZPURP = os.path.join(ROOT, 'ref', 'script-zero-purposes.json')
OUT = os.path.join(ROOT, 'ref', 'script-purposes-namewrappers.json')

GETTER = 441549      # 0x6BCCD
TEXTSET = 237728     # 0x3A0A0
REFRESH = (483725, 483738)   # 0x7618D / 0x7619B


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    bodies = {}
    for p, f in zip(pcs, owner):
        bodies.setdefault(f, []).append(p)
    funcs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    known = {r['fn']: r for r in funcs}
    human_a = set()
    for src in (PURPOSES, ZPURP):
        if os.path.isfile(src):
            human_a |= {k for k, v in json.load(
                io.open(src, encoding='utf-8'))['purposes'].items()
                if v.get('confidence') == 'A'}

    out = {}
    for fn, rec in known.items():
        if fn in human_a:
            continue
        if GETTER not in [int(c, 16) for c in (rec.get('callees') or [])]:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        if not body:
            continue
        # speaker id：pushint8 N + popglobal 222
        gid = None
        for i, p in enumerate(body[:-1]):
            if (ins[p][1] == 'pushint8'
                    and ins[body[i + 1]][1] == 'popglobal'
                    and ins[body[i + 1]][2] == [222]):
                gid = ins[p][2][0]
                break
        # 守卫
        guards = []
        for i, p in enumerate(body):
            if ins[p][1] != 'jmpcond':
                continue
            j = i - 1
            while j >= 0 and ins[body[j]][1] in ('logor', 'logand'):
                j -= 1
            if j < 0 or ins[body[j]][1] != 'eq':
                continue
            k, neg = None, False
            if j - 1 >= 0 and ins[body[j - 1]][1] == 'pushint8':
                k = ins[body[j - 1]][2][0]
                if j - 2 >= 0 and ins[body[j - 2]][1] == 'neg':
                    neg = True
                    k = -k
            if k is None and j - 1 >= 0 and ins[body[j - 1]][1] == 'neg' \
                    and j - 2 >= 0 and ins[body[j - 2]][1] == 'pushint8':
                k = -ins[body[j - 2]][2][0]
            if k is not None:
                guards.append((p, ins[p][2][0], k))

        def key_for(start_pc):
            best = None
            for gp, gt, k in guards:
                if gp < start_pc < gt:
                    if best is None or gp > best[0]:
                        best = (gp, k)
            return best[1] if best else None

        # 组
        groups = []
        i = 0
        while i < len(body):
            p = body[i]
            if ins[p][1] == 'call' and ins[p][2][0] == TEXTSET:
                strs, addrs, j = [], [], i - 1
                while j >= 0 and ins[body[j]][1] in ('pushstring', 'pushfalse'):
                    q = body[j]
                    strs.append(ins[q][2][0] if ins[q][1] == 'pushstring' else False)
                    addrs.append(q)
                    j -= 1
                strs.reverse()
                addrs.reverse()
                refresh = None
                for k2 in range(i + 1, min(i + 10, len(body))):
                    if ins[body[k2]][1] == 'call' and ins[body[k2]][2][0] in REFRESH:
                        refresh = (body[k2], ins[body[k2]][2][0])
                        break
                groups.append({'start': addrs[0] if addrs else p, 'strings': strs,
                               'string_pcs': addrs, 'textset_pc': p,
                               'refresh': refresh})
            i += 1
        if not groups:
            continue
        parts, idmap = [], []
        for idx, g in enumerate(groups, 1):
            key = key_for(g['start'])
            idmap.append({'group': idx, 'arg2': key,
                          'strings': [s for s in g['strings']]})
            names = ' / '.join("'%s'" % s if s is not False else 'false'
                               for s in g['strings'])
            label = ('`arg2 == %d`' % key) if key is not None else '其它/else'
            parts.append('%s → %s' % (label, names))
        purpose = (
            '**名前（角色名）显示包装（角色 id = `g222` = %s）**：`0x1476(%s)`（说话者配色）→ '
            '按 `arg2`（名字变体 id）的映射：%s —— 每组 `0x3A0A0(名字串, 备用串)` → '
            '`0x7618D|0x7619B(g222, true)`（刷新）；尾部 `g282 = 0x6BCCD(%s)`（表项 getter）。'
            % (gid if gid is not None else '?', gid if gid is not None else 'g222',
               '；'.join(parts), gid if gid is not None else '?'))
        ev = ('0x%05X `initstack%s`；`g222 = %s`；' % (f, ins[body[0]][2], gid)
              + '；'.join('第%d组（`arg2 == %s`）：%s → 0x%05X `call 0x3A0A0`%s'
                          % (idx,
                             ('%d' % key_for(g['start'])
                              if key_for(g['start']) is not None else '其它'),
                             '、'.join("0x%05X `pushstring '%s'`" % (pc, s)
                                      if isinstance(s, str)
                                      else '0x%05X `pushfalse`' % pc
                                      for pc, s in zip(g['string_pcs'],
                                                       g['strings'])),
                             g['textset_pc'],
                             (' → 0x%05X `call %s`' % (g['refresh'][0],
                                                       '0x%05X' % g['refresh'][1])
                              if g['refresh'] else ''))
                          for idx, g in enumerate(groups, 1))
              + '；`0x6BCCD(%s)` 在尾部（表项 getter）；`ret`。' % gid)
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': None, 'groups': len(groups),
                   'speaker_id': gid, 'id_map': idmap,
                   'names': [s for g in groups for s in g['strings']
                             if isinstance(s, str)]}

    speakers = sorted({(v['speaker_id'], v['id_map'][0]['strings'][0]
                        if v['id_map'] and isinstance(v['id_map'][0]['strings'][0], str)
                        else '')
                       for v in out.values() if v.get('speaker_id') is not None},
                      key=lambda t: t[0])
    res = {
        'schema': 'fvp-script-purposes-namewrappers/1',
        'source': 'iroseka.hcb（callees 含 0x6BCCD + 0x3A0A0 的「名前显示包装」族）',
        'rule': ('callees include 0x6BCCD and 0x3A0A0; body: g222 = N (speaker id), groups of '
                 'pushstring/pushfalse -> call 0x3A0A0 -> call 0x7618D|0x7619B; arg2 key per '
                 'group read from pushstack 253/pushint8 k[/neg]/eq/jmpcond'),
        'count': len(out),
        'names': sorted({s for v in out.values() for s in v['names']}),
        'speakers': speakers,
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing %s' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('count') != res['count']:
            print('check: FAIL count %r -> %r' % (old.get('count'), res['count']))
            return 1
        if [list(t) for t in (old.get('speakers') or [])] != [list(t) for t in speakers]:
            print('check: FAIL speakers 表不一致')
            return 1
        print('check: OK（名前包装 %d 条，名字串 %d 个，speaker id %d 个）'
              % (res['count'], len(res['names']), len(speakers)))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('name wrappers: %d 条，名字串 %d 个，speaker id %d 个'
          % (res['count'], len(res['names']), len(speakers)))
    for k, v in list(out.items())[:3]:
        print('  %s  id=%s  %s' % (k, v['speaker_id'], v['purpose'][:130]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())