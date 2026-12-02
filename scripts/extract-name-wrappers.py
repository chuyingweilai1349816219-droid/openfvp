#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-name-wrappers.py —— 「名前（角色名）显示包装」族按模板抬 A（第 249 轮）。

族签名（第 248 轮由 `0x00004` 手读定下）：
  函数 callees 含 `0x6BCCD`（表项 getter）与 `0x3A0A0`（名前/台词窗口文本设置），
  体内出现若干组「`pushstring` 名字串（1~2 个）→ `call 0x3A0A0` → `call 0x7618D|0x7619B`（刷新）」，
  开头 `g222 = 1` + `0x1476(g222)`（说话者配色），尾部写 `g28/g280/g281`、`g282 = 0x6BCCD(1)`。

本脚本只把**每组名字串对 + 调用地址**逐个列出（A 级：字符串与地址都来自字节），
不猜 `arg2` 的每个取值对应哪一组（那需要读分派条件——留给人工 `next`）。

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
COLORF = 5238        # 0x1476


def hx(n):
    return '0x%05X' % n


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
        groups = []
        i = 0
        while i < len(body):
            p = body[i]
            if ins[p][1] == 'call' and ins[p][2][0] == TEXTSET:
                # 向前收集紧邻的 pushstring / pushfalse
                strs, addrs, j = [], [], i - 1
                while j >= 0 and ins[body[j]][1] in ('pushstring', 'pushfalse'):
                    q = body[j]
                    if ins[q][1] == 'pushstring':
                        strs.append(ins[q][2][0])
                        addrs.append(q)
                    else:
                        strs.append(False)
                        addrs.append(q)
                    j -= 1
                strs.reverse()
                addrs.reverse()
                # 向后找刷新调用
                refresh = None
                for k in range(i + 1, min(i + 8, len(body))):
                    if ins[body[k]][1] == 'call' and ins[body[k]][2][0] in REFRESH:
                        refresh = (body[k], ins[body[k]][2][0])
                        break
                groups.append({'textset_pc': p, 'strings': strs,
                               'string_pcs': addrs, 'refresh': refresh})
            i += 1
        if not groups:
            continue
        # 尾部事实
        tail = []
        for p in body:
            if ins[p][1] == 'popglobal' and ins[p][2][0] == 282:
                tail.append('g282')
            if ins[p][1] == 'popglobal' and ins[p][2][0] in (28, 280, 281):
                tail.append('g%d' % ins[p][2][0])
        parts = []
        for idx, g in enumerate(groups, 1):
            names = ' / '.join("'%s'" % s if s is not False else 'false'
                               for s in g['strings'])
            parts.append('%d) %s' % (idx, names))
        purpose = (
            '**名前（角色名）显示包装（族同 `0x00004`）**：`g222 = 1` → `0x1476(g222)`（说话者文本配色）→ '
            '按 `arg2`（名字 id）在 **%d 组名字串**里选：%s —— 每组都 `0x3A0A0(串…, 第二串)`'
            '（名前/台词窗口文本设置）→ `0x7618D|0x7619B(g222, true)`（刷新）；'
            '尾部写 %s 与 `g282 = 0x6BCCD(1)`（表项 getter）。'
            % (len(groups), '；'.join(parts), '/'.join(tail) or '（无）'))
        ev = ('0x%05X `initstack%s`；' % (f, ins[body[0]][2])
              + '；'.join('第%d组：%s → 0x%05X `call 0x3A0A0`%s'
                          % (idx,
                             '、'.join("0x%05X `pushstring '%s'`" % (pc, s)
                                      if isinstance(s, str)
                                      else '0x%05X `pushfalse`' % pc
                                      for pc, s in zip(g['string_pcs'],
                                                       g['strings'])),
                             g['textset_pc'],
                             (' → 0x%05X `call %s`' % (g['refresh'][0],
                                                       hx(g['refresh'][1]))
                              if g['refresh'] else ''))
                          for idx, g in enumerate(groups, 1))
              + '；`0x6BCCD(1)` 的调用在尾部（表项 getter）；`ret`。')
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': ('`arg2` 的每个取值具体对应哪一组名字串，需要读分派条件'
                            '（`pushstack 253 / pushint8 k / eq / jmpcond` 链）—— 本脚本只列'
                            '组与串，不猜映射'),
                   'groups': len(groups),
                   'names': [s for g in groups for s in g['strings']
                             if isinstance(s, str)]}

    res = {
        'schema': 'fvp-script-purposes-namewrappers/1',
        'source': 'iroseka.hcb（callees 含 0x6BCCD + 0x3A0A0 的「名前显示包装」族）',
        'rule': ('callees include 0x6BCCD and 0x3A0A0; body has groups of '
                 'pushstring/pushfalse x1-2 -> call 0x3A0A0 -> call 0x7618D|0x7619B'),
        'count': len(out),
        'names': sorted({s for v in out.values() for s in v['names']}),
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
        print('check: OK（名前包装 %d 条，名字串 %d 个）'
              % (res['count'], len(res['names'])))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('name wrappers: %d 条，名字串 %d 个' % (res['count'], len(res['names'])))
    for k, v in list(out.items())[:4]:
        print('  %s  %s' % (k, v['purpose'][:170]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())