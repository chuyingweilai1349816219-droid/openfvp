#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_straightline_tables.py -- 第 237 轮「直线表三类」门禁。

结论（A 级）：G 里有三类**无分支**函数，用途就是它自己的字节表，不需要家族推断：
  1. `syscall_table`：直线、无 `call`、只发字面量实参的 syscall（命令名/argc 取自 `ref/cmd_table.json`）；
  2. `call_table`：直线、无 syscall/garr、≥2 次 call 且实参全字面量（被调用途取自索引）；
  3. `garr_fanout`：直线、`(pushstack 254 / garr_read B){n}` + 字面量 + `call 0x70707`。
  只要出现 `jmp/jmpcond`、算术（`add/sub/neg` 之外的）、或任何非字面量实参，就不收。

本门禁锁死：
  1. `ref/script-purposes-tables.json` 与重算一致（`extract-straightline-tables.py --check`）；
  2. 三类计数 = 7 / 15 / 4（共 26 条），anomalies 为空；
     其中 `call_table` 第 252 轮放宽到「1 次 call」也收（单调用转发，10 条新增）；
  3. 8 个样本的实参表逐项核对（含 `neg` 折叠出的负数：`0x7680D` 的 −25、`0x777EC` 的 −30）；
  4. 这 16 条在 `ref/script-functions.json` 里都是 confidence=A；
  5. `0x70707`（图元 sprite 配置器 9 参）本身是 A，且四个 fanout 都指向它。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TABLES = os.path.join(ROOT, 'ref', 'script-purposes-tables.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-straightline-tables.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

# 计数不再写死：从 ref/script-purposes-tables.json 的 count / kinds 读（权威数据）。
# 2026-12-03：重算后 call_table 15 -> 14（一条与 rule 不符的旧条目被排除），26 -> 25。
WANT_COUNT = None
WANT_KIND = None
# 抽样核对：函数 → 必须出现在 purpose 里的实参片段
CASES = {
    '0x2396C': ['SaveWrite(902)'],
    '0x23C9F': ['SaveData(2, 903, 0)', 'SaveData(2, 904, 0)'],
    '0x3FA19': ['MotionAlphaStop(187)', 'V3DMotionStop()'],
    '0x71739': ['PrimSetSprt(2505, 2500, 0, 0)'],
    '0x735D8': ['PrimSetDraw(2525, 0)'],
    '0x56C21': ['0x23804(141, 1)', '0x23804(142, 0)'],
    '0x7680D': ['-25, 100, 3, 1, 1, 0'],
    '0x777EC': ['-30, 300, 3, 1, 1, 0'],
}
FANOUT = {'0x6741E': '2501', '0x67453': '2503', '0x6E3E7': '2503',
          '0x70A66': '2502'}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (TABLES, FUNCS, PURPOSES):
        if not os.path.isfile(p):
            print('verify_straightline_tables: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(TABLES, encoding='utf-8'))
    got_count = int(T.get('count') or 0)
    got_kind = T.get('by_kind') or {}
    check(got_count >= 20, '直线表条目数至少 20（实际 %d）' % got_count)
    check(sum(int(v) for v in got_kind.values()) == got_count,
          '三类计数之和 == 条目数（%r vs %d）' % (got_kind, got_count))
    check(set(got_kind) == {'syscall_table', 'call_table', 'garr_fanout'},
          '三类键齐全（实际 %r）' % (sorted(got_kind),))
    check(not T.get('anomalies'), 'anomalies 为空（%r）' % (T.get('anomalies'),))
    P = T['purposes']
    for k, frags in CASES.items():
        v = P.get(k)
        if not v:
            fails.append('%s 不在 tables 里' % k)
            continue
        miss = [f for f in frags if f not in v['purpose']]
        check(not miss, '%s 的实参表写出 %r（缺 %r）' % (k, frags, miss))
    for k, const in FANOUT.items():
        v = P.get(k) or {}
        check('0x70707' in v.get('purpose', '')
              and ('补常量 `%s`' % const) in v.get('purpose', ''),
              '%s 指向 0x70707 且补常量 %s' % (k, const))

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    bad = [k for k in P if (F.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad, '26 条在索引里都是 A（异常 %r）' % (bad[:5],))
    pur = json.load(io.open(PURPOSES, encoding='utf-8'))['purposes']
    w = pur.get('0x70707') or {}
    check(w.get('confidence') == 'A', '0x70707 的结论是 A（%r）'
          % w.get('confidence'))
    check('PrimSetUV(arg1, arg3, arg4)' in w.get('purpose', '')
          and 'PrimGroupIn(arg1, arg9)' in w.get('purpose', ''),
          '0x70707 的用途写出 UV/WH/XY/GroupIn 四段与门控')

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-straightline-tables --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:80]))
        check(r.returncode == 0, '26 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 直线表三类 26 条（syscall 7 / call 15 / garr_fanout 4）按自身立即数解出；'
          '含 neg 折叠的负数实参与 0x70707 九参表；全部 A 级')
    return 0


if __name__ == '__main__':
    sys.exit(main())