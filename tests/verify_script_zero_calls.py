#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_zero_calls.py -- 第 220 轮「零调用桶盘点」门禁。

结论（只依赖 iroseka.hcb 字节 + ref/script-zero-calls.json）：
  零调用桶 = 既没有 `call` 目标、地址也不是紧邻 `ThreadStart` 字面量的函数
  ⇒ 1,189 个 / 25,630 条指令（2.7%）。
  分档：有 syscall 47 / 只写全局 242 / 纯计算（≥20 条）7 / 极小（<20 条）893。
  点名必须存在的：0x22F48（主入口）、0x5A779（TitleMenu）、0x23AAF、0x4297B（Movie）、
  0x7D514 / 0x7C878 / 0x7D1DB（mag_ef 特效线程）、0x6C6A6。

缺 iroseka.hcb 时只校验冻结 JSON 自身一致性（打印 SKIP，不伪造通过）。
"""
import io
import json
import os
import subprocess
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

REF = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_PURPOSES = 1189
WANT_A = 1176
WANT_G = 13
WANT_SHAPES = 901
WANT_HUMAN = 69
WANT_COUNT = 1189
WANT_INSTR = 25630
WANT_PROFILE = {'有 syscall': 47, '无 syscall 但写全局': 242,
                '纯计算（≥20 条）': 7, '极小/空函数（<20 条）': 893}
WANT_PRESENT = {0x22F48, 0x5A779, 0x23AAF, 0x4297B, 0x7D514, 0x7C878,
                0x7D1DB, 0x6C6A6}


def check_frozen(d):
    fails = []
    if d.get('schema') != 'fvp-script-zero-calls/1':
        fails.append('schema 不是 fvp-script-zero-calls/1')
    if d.get('count') != WANT_COUNT:
        fails.append('count = %r != %d' % (d.get('count'), WANT_COUNT))
    if len(d.get('functions') or []) != WANT_COUNT:
        fails.append('functions 条数 = %d != %d'
                     % (len(d.get('functions') or []), WANT_COUNT))
    if d.get('instr_total') != WANT_INSTR:
        fails.append('instr_total = %r != %d'
                     % (d.get('instr_total'), WANT_INSTR))
    if d.get('profile') != WANT_PROFILE:
        fails.append('profile = %r != %r' % (d.get('profile'), WANT_PROFILE))
    fns = {r['fn'] for r in d.get('functions') or []}
    for a in WANT_PRESENT:
        if '0x%05X' % a not in fns:
            fails.append('0x%05X 不在桶里' % a)
    filled = [r for r in d.get('functions') or [] if r.get('purpose')]
    if len(filled) != WANT_PURPOSES:
        fails.append('已写用途的函数 %d != %d' % (len(filled), WANT_PURPOSES))
    # 置信度分布：A 只能来自人工源，G 来自机器形状分类
    conf = Counter(r.get('purpose_confidence') for r in filled)
    if conf.get('A', 0) != WANT_A:
        fails.append('A 级条目 %d != %d' % (conf.get('A', 0), WANT_A))
    if conf.get('G', 0) != WANT_G:
        fails.append('G 级条目 %d != %d' % (conf.get('G', 0), WANT_G))
    for r in filled:
        if not r.get('purpose_evidence'):
            fails.append('%s 有 purpose 但缺 purpose_evidence' % r['fn'])
            break
    main = [r for r in d.get('functions') or [] if r['fn'] == '0x22F48']
    if main:
        r = main[0]
        if not (r.get('purpose') and r.get('purpose_evidence')):
            fails.append('0x22F48 缺 purpose/purpose_evidence')
        if r.get('purpose_confidence') != 'A':
            fails.append('0x22F48 confidence = %r != A' % r.get('purpose_confidence'))
    else:
        fails.append('0x22F48 不在桶里')
    return fails


def check_hcb(d):
    import fvm_ref
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    pos = {p: i for i, p in enumerate(pcs)}
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    targets = Counter(ins[p][2][0] for p in pcs if ins[p][1] == 'call')
    launched = set()
    for p in pcs:
        if ins[p][1] == 'syscall' and ins[p][2] == [136]:
            prev = ins[pcs[pos[p] - 1]]
            if prev[1] in ('pushint16', 'pushint32') and prev[2]:
                launched.add(prev[2][0])
    want = {f for f in inits if targets.get(f, 0) == 0 and f not in launched}
    got = {int(r['fn'], 16) for r in d['functions']}
    fails = []
    if want != got:
        fails.append('桶成员不符：多 %r 少 %r'
                     % (['0x%05X' % x for x in sorted(got - want)][:6],
                        ['0x%05X' % x for x in sorted(want - got)][:6]))
    # 47 个有 syscall 的名字必须与 JSON 一致
    have_sys = {int(r['fn'], 16) for r in d['functions'] if r['syscalls']}
    real_sys = set()
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}
    for f in want:
        body = [p for p in pcs if f <= p < bounds[idx[f]]]
        if any(ins[p][1] == 'syscall' for p in body):
            real_sys.add(f)
    if have_sys != real_sys:
        fails.append('「有 syscall」集合不符：多 %r 少 %r'
                     % ([hex(x) for x in sorted(have_sys - real_sys)][:6],
                        [hex(x) for x in sorted(real_sys - have_sys)][:6]))
    return fails


def purposes_gate():
    """零调用桶的人工结论源必须与索引一致（purpose 字段由 apply 脚本写入）。"""
    fails = []
    ap = os.path.join(ROOT, 'scripts', 'apply-zero-purposes.py')
    if not os.path.isfile(ap):
        fails.append('缺 scripts/apply-zero-purposes.py')
        return fails
    r = subprocess.run([sys.executable, ap, '--check'],
                       capture_output=True, text=True)
    print('   apply-zero-purposes --check rc=%d %s'
          % (r.returncode, (r.stdout or '').strip().splitlines()[:1]))
    if r.returncode != 0:
        fails.append('零调用桶用途源与索引不一致（apply-zero-purposes --check）')
    src = os.path.join(ROOT, 'ref', 'script-zero-purposes.json')
    if os.path.isfile(src):
        n = len(json.load(io.open(src, encoding='utf-8'))['purposes'])
        if n != WANT_HUMAN:
            fails.append('script-zero-purposes.json 条目 %d != %d'
                         % (n, WANT_HUMAN))
    return fails


def shapes_gate():
    """形状分类源必须与 HCB 重算一致（scripts/classify-zero-shapes.py --check）。"""
    fails = []
    cp = os.path.join(ROOT, 'scripts', 'classify-zero-shapes.py')
    if not os.path.isfile(cp):
        fails.append('缺 scripts/classify-zero-shapes.py')
        return fails
    r = subprocess.run([sys.executable, cp, '--check'],
                       capture_output=True, text=True)
    print('   classify-zero-shapes --check rc=%d %s'
          % (r.returncode, (r.stdout or '').strip().splitlines()[:1]))
    if r.returncode != 0:
        fails.append('零调用桶形状分类与 HCB 重算不一致')
    sp = os.path.join(ROOT, 'ref', 'script-zero-shapes.json')
    if os.path.isfile(sp):
        sh = json.load(io.open(sp, encoding='utf-8'))
        got = (sh.get('counts') or {})
        if sum(got.values()) != WANT_COUNT:
            fails.append('形状分类总数 %d != %d'
                         % (sum(got.values()), WANT_COUNT))
        if got.get('twin_of_live', 0) != 15:
            fails.append('twin_of_live %d != 15' % got.get('twin_of_live', 0))
        if got.get('w474ad_wrapper', 0) != 876:
            fails.append('w474ad_wrapper %d != 876' % got.get('w474ad_wrapper', 0))
        if got.get('diff_wrapper', 0) != 215:
            fails.append('diff_wrapper %d != 215' % got.get('diff_wrapper', 0))
        if got.get('pure_init', 0) != 6:
            fails.append('pure_init %d != 6' % got.get('pure_init', 0))
        if got.get('empty', 0) != 10:
            fails.append('empty %d != 10' % got.get('empty', 0))
        if got.get('other', 0) != 67:
            fails.append('other %d != 67' % got.get('other', 0))
    return fails


def main():
    if not os.path.isfile(REF):
        print('verify_script_zero_calls: FAIL missing %s' % REF)
        return 1
    d = json.load(io.open(REF, encoding='utf-8'))
    fails = check_frozen(d)
    fails += purposes_gate()
    fails += shapes_gate()
    if os.path.isfile(HCB):
        fails += check_hcb(d)
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 零调用桶 1,189 个 / 25,630 指令（2.7%），分档 47/242/7/893；'
          '0x22F48、0x5A779、0x23AAF、0x4297B、mag_ef 特效线程均在清单内')
    return 0


if __name__ == '__main__':
    sys.exit(main())