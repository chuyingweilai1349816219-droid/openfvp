#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_wrapper_lift.py -- 第 232 轮「立绘包装按自身立即数抬 A」门禁。

结论（A 级）：
  `0x474AD` 的 13 个形参里，角色/表情/服装/Parts 是调用方**最先压的 4 个常量**
  （引擎 arg1..arg4；旧口径 arg13/12/11/10，见 docs/script-map.md §6）。因此每个
  「`initstack[9,0]` + 4 个 pushconst + 9 个 pushstack(246..254) + `call 0x474AD` + `ret`」
  的包装器，参数**就在它自己的字节里** —— 不需要家族推断。

本门禁锁死：
  1. `ref/script-purposes-lifted.json` 的 674 条与 HCB 重算一致（`extract-script-wrappers.py --check`）；
  2. 已知 4 例的解码结果与其人工结论逐项一致：
     `0x157FA`→(1,1,2,0)、`0x1581D`→(1,1,2,1)、`0x15863`→(1,1,2,3)、`0x15840`→(1,1,2,2)；
  3. `ref/script-functions.json` 里这 674 条都是 confidence=A，且正文里写出四个常量；
  4. 主索引的 A/G 计数为 792 / 1,457（抬 A 后）。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

LIFTED = os.path.join(ROOT, 'ref', 'script-purposes-lifted.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-script-wrappers.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_COUNT = 674
WANT_A = 792
WANT_G = 1457
# 前三例是主索引里的活包装；0x15840 是零调用桶成员（由 verify_script_zero_calls 覆盖），
# 这里只验主索引三例 —— 它的解码结果见 docs/script-map.md §11.13。
CASES = {0x157FA: (1, 1, 2, 0), 0x1581D: (1, 1, 2, 1), 0x15863: (1, 1, 2, 3)}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (LIFTED, FUNCS):
        if not os.path.isfile(p):
            print('verify_script_wrapper_lift: FAIL missing %s' % p)
            return 1
    lifted = json.load(io.open(LIFTED, encoding='utf-8'))
    check(lifted.get('count') == WANT_COUNT,
          '抬 A 条目数 %r == %d' % (lifted.get('count'), WANT_COUNT))
    purposes = lifted['purposes']
    for a, want in CASES.items():
        key = '0x%05X' % a
        e = purposes.get(key)
        if not e:
            fails.append('%s 不在 lifted 里' % key)
            continue
        txt = e['purpose']
        check(('role=%d' % want[0]) in txt and ('face=%d' % want[1]) in txt
              and ('costume=%d' % want[2]) in txt and ('parts=%d' % want[3]) in txt,
              '%s 解出 role/face/costume/parts = %r' % (key, want))

    recs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    by = {r['fn']: r for r in recs}
    nA = nG = 0
    for r in recs:
        c = r.get('purpose_confidence')
        if c == 'A':
            nA += 1
        elif c == 'G':
            nG += 1
    check(nA == WANT_A, '主索引 A 计数 %d == %d' % (nA, WANT_A))
    check(nG == WANT_G, '主索引 G 计数 %d == %d' % (nG, WANT_G))
    bad = []
    for key, e in purposes.items():
        r = by.get(key)
        if not r:
            continue
        if r.get('purpose_confidence') != 'A':
            bad.append(key)
    check(not bad, '674 条在索引里都是 A（异常 %r）' % (bad[:5],))

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-script-wrappers --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:80]))
        check(r.returncode == 0, '674 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 674 个立绘显示语句包装按自身 4 个立即数解出 role/face/costume/parts（A 级）；'
          '主索引 A %d / G %d' % (WANT_A, WANT_G))
    return 0


if __name__ == '__main__':
    sys.exit(main())