#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_main_shape_classes.py -- 第 251 轮「主索引严格形状类 19 条」门禁。

结论（A 级）：主索引里有一批「只做一次读/写/返回」的 G 函数，形状精确到指令条数即可定死：
  `empty`（`initstack`+`ret`）、`global_setter`（`initstack`+字面量+`popglobal N`+`ret`）等。
本脚本只收**完全匹配**的形状（多一条都不收），共 **19 条**：10 `empty` + 9 `global_setter`。

本门禁锁死：
  1. `ref/script-purposes-shapes-main.json` 与重算一致；
  2. **19 条 = 10 empty + 9 global_setter**（其余类 0 条）；
  3. 抽 4 条核对结论里的常量与全局号：
     `0x41C1B` → `global[268] = false`、`0x157E8` → `global[269] = true`、
     `0x3FA30` → `global[75] = true`、`0x756F9` → `global[1452] = true`；
  4. 19 条在 `ref/script-functions.json` 里都是 confidence=A。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SM = os.path.join(ROOT, 'ref', 'script-purposes-shapes-main.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-main-shape-classes.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT = 19
WANT_CLASSES = {'empty': 10, 'global_setter': 9}
CASES = {
    '0x41C1B': ('global[268]', 'false'),
    '0x157E8': ('global[269]', 'true'),
    '0x3FA30': ('global[75]', 'true'),
    '0x756F9': ('global[1452]', 'true'),
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (SM, FUNCS):
        if not os.path.isfile(p):
            print('verify_main_shape_classes: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(SM, encoding='utf-8'))
    check(T.get('count') == WANT, '条目数 %r == %d' % (T.get('count'), WANT))
    by = {k: v for k, v in (T.get('by_class') or {}).items() if v}
    check(by == WANT_CLASSES, '分类计数 %r == %r' % (by, WANT_CLASSES))
    P = T['purposes']
    bad = []
    for k, (g, v) in CASES.items():
        rec = P.get(k)
        if not rec:
            bad.append((k, 'missing'))
            continue
        if g not in rec['purpose'] or ('`%s`' % v) not in rec['purpose']:
            bad.append((k, rec['purpose'][:60]))
    check(not bad, '4 条样本的全局号与常量全对（异常 %r）' % (bad[:3],))

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    bad2 = [k for k in P if (F.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad2, '19 条在索引里都是 A（异常 %r）' % (bad2[:5],))

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-main-shape-classes --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '19 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 主索引严格形状类 19 条（10 empty + 9 global_setter）按精确形状抬 A')
    return 0


if __name__ == '__main__':
    sys.exit(main())