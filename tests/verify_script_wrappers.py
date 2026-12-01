#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_wrappers.py -- 第 144 轮「生成包装器四族」门禁。

全部断言来自 iroseka.hcb 字节码（不跑游戏、不抓帧）。四族的判据是**精确指令形状**：

  W1 立绘显示语句包装（674）：`initstack[9,0]` + 4 个 pushint8 + `pushstack 246..254`
     + `call 0x474AD` + `ret`。
  W2 BGM 播放包装（42）：`initstack[1,0]` + `pushtrue/popglobal <flag>` + `pushint8 <track>`
     + 两个 false + `pushstack 254` + `false` + `call 0x41C24` + `ret`。
  W3 全局置常量 setter（9）：`initstack[0,0]` + 字面量 + `popglobal <id>` + `ret`。
  W4 空函数占位（10）：`initstack` + 只有 `ret`。

并核对：冻结 JSON 计数、每个函数的常量/目标/flag 全局与字节码一致、用途已合并进索引。
没有游戏数据时只校验冻结 JSON 一致性，打印 SKIP。
"""
import bisect
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')
DISPATCH = 0x474AD
BGM = 0x41C24
SF = os.path.join(ROOT, 'ref', 'script-wrappers.json')
PF = os.path.join(ROOT, 'ref', 'script-purposes-wrappers.json')

_INS = None


def _load():
    global _INS
    if _INS is None:
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
        pcs = sorted(ins)
        inits = [p for p in pcs if ins[p][1] == 'initstack']
        bounds = inits[1:] + [pcs[-1] + 1]
        _INS = (ins, pcs, inits, bounds, {f: i for i, f in enumerate(inits)})
    return _INS


def check_frozen():
    fails = []
    d = json.load(io.open(SF, encoding='utf-8'))
    fam = d['families']
    want = {'W1_display_statement': 674, 'W2_bgm': 42, 'W3_global_setter': 9, 'W4_noop': 10}
    for k, n in want.items():
        if fam[k]['count'] != n or len(fam[k]['functions']) != n:
            fails.append('%s: expected %d, got %s' % (k, n, fam[k]['count']))
    g = json.load(io.open(PF, encoding='utf-8'))['purposes']
    if len(g) != 735:
        fails.append('wrapper purposes: expected 735, got %d' % len(g))
    flags = [r['flag_global'] for r in fam['W2_bgm']['functions']]
    if len(flags) != len(set(flags)):
        fails.append('W2 flag globals are not unique')
    idx = {r['fn']: r for r in json.load(io.open(
        os.path.join(ROOT, 'ref', 'script-functions.json'), encoding='utf-8'))['functions']}
    for k in want:
        for r in fam[k]['functions']:
            rec = idx.get(r['fn'])
            if not rec or not rec.get('purpose'):
                fails.append('%s from %s missing purpose in the index' % (r['fn'], k))
                return fails
    # 每族抽查用途文字含关键信息
    for r in fam['W1_display_statement']['functions'][:5]:
        p = g[r['fn']]['purpose']
        if '0x474AD' not in p:
            fails.append('%s W1 purpose lacks 0x474AD' % r['fn'])
    for r in fam['W2_bgm']['functions'][:5]:
        p = g[r['fn']]['purpose']
        if str(r['track']) not in p:
            fails.append('%s W2 purpose lacks track %d' % (r['fn'], r['track']))
    return fails


def check_hcb():
    fails = []
    ins, pcs, inits, bounds, idx = _load()
    d = json.load(io.open(SF, encoding='utf-8'))
    fam = d['families']

    def body(f):
        return pcs[bisect.bisect_left(pcs, f):bisect.bisect_left(pcs, bounds[idx[f]])]

    def ops(f):
        return [ins[p][1] for p in body(f)]

    # W1
    for r in fam['W1_display_statement']['functions']:
        f = int(r['fn'], 16)
        o = ops(f)
        want = ['initstack'] + ['pushint8'] * 4 + ['pushstack'] * 9 + ['call', 'ret']
        if o != want:
            fails.append('%s W1 shape %r' % (r['fn'], o))
            break
        b = body(f)
        consts = [ins[b[i]][2][0] for i in (1, 2, 3, 4)]
        if consts != r['consts']:
            fails.append('%s W1 consts %r != %r' % (r['fn'], r['consts'], consts))
            break
        slots = [ins[b[i]][2][0] for i in range(5, 14)]
        if slots != list(range(246, 255)):
            fails.append('%s W1 slots %r' % (r['fn'], slots))
            break
        if ins[b[14]][2][0] != DISPATCH:
            fails.append('%s W1 target != 0x%05X' % (r['fn'], DISPATCH))
            break

    # W2
    for r in fam['W2_bgm']['functions']:
        f = int(r['fn'], 16)
        o = ops(f)
        if o != ['initstack', 'pushtrue', 'popglobal', 'pushint8', 'pushfalse',
                 'pushfalse', 'pushstack', 'pushfalse', 'call', 'ret']:
            fails.append('%s W2 shape %r' % (r['fn'], o))
            break
        b = body(f)
        if ins[b[2]][2][0] != r['flag_global'] or ins[b[3]][2][0] != r['track']:
            fails.append('%s W2 flag/track mismatch' % r['fn'])
            break
        if ins[b[8]][2][0] != BGM:
            fails.append('%s W2 target != 0x%05X' % (r['fn'], BGM))
            break

    # W3
    for r in fam['W3_global_setter']['functions']:
        f = int(r['fn'], 16)
        b = body(f)
        o = ops(f)
        if not (o[0] == 'initstack' and o[2] == 'popglobal' and set(o[3:]) == {'ret'}):
            fails.append('%s W3 shape %r' % (r['fn'], o))
            break
        lit = ins[b[1]]
        val = 1 if lit[1] == 'pushtrue' else 0 if lit[1] == 'pushfalse' else lit[2][0]
        if ins[b[2]][2][0] != r['global'] or val != r['value']:
            fails.append('%s W3 global/value mismatch' % r['fn'])
            break

    # W4
    for r in fam['W4_noop']['functions']:
        f = int(r['fn'], 16)
        o = ops(f)
        if o[0] != 'initstack' or set(o[1:]) != {'ret'}:
            fails.append('%s W4 is not a pure stub (%r)' % (r['fn'], o))
            break
    return fails


def main():
    fails = check_frozen()
    if os.path.isfile(HCB):
        fails += check_hcb()
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 674 display-statement wrappers -> 0x474AD, 42 BGM wrappers -> 0x41C24, '
          '9 global setters, 10 no-op stubs')
    return 0


if __name__ == '__main__':
    sys.exit(main())