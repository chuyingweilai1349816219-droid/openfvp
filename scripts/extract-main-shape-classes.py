#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-main-shape-classes.py —— 主索引里的「严格形状类」按形状抬 A（第 251 轮）。

零调用桶早就有形状分类（`classify-zero-shapes.py`），但**主索引里同样有一批**「只做一次
读/写/返回」的小函数停在 G —— 它们的用途就是那一条指令，判据可以精确到逐条。

本脚本只收**完全匹配**下面几种形状的函数（多一条指令都不收）：

| 类 | 形状 | 结论 |
|---|---|---|
| `empty` | `initstack` + `ret` | 空函数（no-op） |
| `const_return` | `initstack` + 1 个字面量 + `ret/ret2` | 返回常量 |
| `global_getter` | `initstack` + `pushglobal N` + `ret/ret2` | 返回 `gN` |
| `global_setter` | `initstack` + 1 个字面量 + `popglobal N` + `ret` | `gN = <常量>` |
| `global_copy` | `initstack` + `pushglobal A` + `popglobal B` + `ret` | `gB = gA` |
| `pair_getter` | `initstack` + `pushglobal A` + `pushglobal B` + `ret/ret2` | 返回 `(gA, gB)` |
| `arg_echo` | `initstack[1,0]` + `pushstack 254` + `ret2` | 原样返回 arg1 |

输出 `ref/script-purposes-shapes-main.json`（confidence=A）。

用法：
  python scripts/extract-main-shape-classes.py
  python scripts/extract-main-shape-classes.py --check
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
OUT = os.path.join(ROOT, 'ref', 'script-purposes-shapes-main.json')

LIT = ('pushint8', 'pushint16', 'pushint32', 'pushfalse', 'pushtrue')


def hx(n):
    return '0x%05X' % n


def lit_repr(name, args):
    if name == 'pushfalse':
        return 'false'
    if name == 'pushtrue':
        return 'true'
    return str(args[0])


def classify(core):
    """core = [(pc, name, args)]，已去掉尾部重复 ret。"""
    names = [c[1] for c in core]
    n = len(core)
    if n == 2 and names[0] == 'initstack' and names[1] == 'ret':
        return 'empty', {}
    if n == 3 and names[0] == 'initstack' and names[1] in LIT \
            and names[2] in ('ret', 'ret2'):
        return 'const_return', {'v': lit_repr(names[1], core[1][2])}
    if n == 3 and names[0] == 'initstack' and names[1] == 'pushglobal' \
            and names[2] in ('ret', 'ret2'):
        return 'global_getter', {'g': core[1][2][0]}
    if n == 4 and names[0] == 'initstack' and names[1] in LIT \
            and names[2] == 'popglobal' and names[3] == 'ret':
        return 'global_setter', {'v': lit_repr(names[1], core[1][2]),
                                 'g': core[2][2][0]}
    if n == 4 and names[0] == 'initstack' and names[1] == 'pushglobal' \
            and names[2] == 'popglobal' and names[3] == 'ret':
        return 'global_copy', {'a': core[1][2][0], 'b': core[2][2][0]}
    if n == 4 and names[0] == 'initstack' and names[1] == 'pushglobal' \
            and names[2] == 'pushglobal' and names[3] in ('ret', 'ret2'):
        return 'pair_getter', {'a': core[1][2][0], 'b': core[2][2][0]}
    if n == 3 and names[0] == 'initstack' and names[1] == 'pushstack' \
            and names[2] == 'ret2':
        argc = core[0][2][0]
        slot = core[1][2][0]
        if argc == 1 and slot == 254:
            return 'arg_echo', {}
    return None, None


TEXT = {
    'empty': ('**空函数（no-op）**：函数体只有 `initstack` + `ret`，调用它没有任何效果。', []),
    'const_return': ('**返回常量**：无参数，直接把 `%s` 作为返回值（`ret2`）。', ['v']),
    'global_getter': ('**全局读取器**：无参数，返回 `global[%d]`（`pushglobal` + `ret2`）。', ['g']),
    'global_setter': ('**全局置常量**：无参数，把 `global[%d]` 置为 `%s`（`popglobal` + `ret`）。', ['g', 'v']),
    'global_copy': ('**全局拷贝**：无参数，`global[%d] = global[%d]`。', ['b', 'a']),
    'pair_getter': ('**双全局读取器**：无参数，依次返回 `global[%d]` 与 `global[%d]` 两个值。', ['a', 'b']),
    'arg_echo': ('**实参回显**：唯一实参 `arg1` 原样返回（`pushstack 254` + `ret2`）。', []),
}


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
        # 结构判据（精确形状）⇒ 与当前置信度无关；只跳过「人工 A」
        if fn in human_a:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        if not body or len(body) > 8:
            continue
        core = [(p, ins[p][1], ins[p][2]) for p in body]
        while len(core) > 2 and core[-1][1] == 'ret' and core[-2][1] in ('ret', 'ret2'):
            core.pop()
        kind, kv = classify(core)
        if not kind:
            continue
        tpl, order = TEXT[kind]
        purpose = tpl % tuple(kv[k] for k in order) if order else tpl
        ev = ('0x%05X `initstack%s`；' % (f, ins[body[0]][2])
              + '；'.join('0x%05X `%s %r`' % (p, n, ar) for p, n, ar in core[1:])
              + '；形状类 `%s`（第 251 轮严格匹配）。' % kind)
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': None, 'shape': kind}

    res = {
        'schema': 'fvp-script-purposes-shapes-main/1',
        'source': 'iroseka.hcb（主索引里严格匹配 7 种「单动作」形状的 G 函数）',
        'rule': ('exact-shape match only: empty / const_return / global_getter / '
                 'global_setter / global_copy / pair_getter / arg_echo'),
        'count': len(out),
        'by_class': {k: sum(1 for v in out.values() if v['shape'] == k)
                     for k in TEXT},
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
        print('check: OK（主索引形状类 %d 条）' % res['count'])
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('main shape classes: %d 条 %s' % (res['count'], res['by_class']))
    for k, v in out.items():
        print('  %s  [%s] %s' % (k, v['shape'], v['purpose'][:90]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())