#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_resource_table.py -- 第 262 轮「资源表 773 行 + 巨型表 774 步」门禁。

`0x2C08A`（8,508 条指令、**774 次调用**、无分支）是**资源表构建器**：`0x6DF99(false)` 初始化后，
依次 773 次 `0x6E1BA(...)` 追加表行。本轮把它全量导出成两个产物：
  - `ref/script-bigtable-2C08A.json`（774 步完整序列，逐字来自字节）
  - `ref/resource-table.json`（773 行的结构化视图）

本门禁锁死：
  1. 774 步 = 1 次 `0x6DF99` + 773 次 `0x6E1BA`；773 行 = 773 个互不相同的全局槽；
  2. 组号分布 1:130 / 2:148 / 3:150 / 4:108 / 5:89 / 6:73 / 7:30 / 8:45（合计 773）；
  3. 每行 `field5 == group`（实测 100% 一致）；
  4. 抽 3 行回 HCB 复核：该 pc 上的指令确实是 `call 0x6E1BA`（不是别的）；
  5. `0x2C08A` 在 `ref/script-functions.json` 里已是 A，且 purpose 指向两个表文件。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

BIG = os.path.join(ROOT, 'ref', 'script-bigtable-2C08A.json')
RT = os.path.join(ROOT, 'ref', 'resource-table.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_ROWS = 773
WANT_STEPS = 774
WANT_GROUPS = {'1': 130, '2': 148, '3': 150, '4': 108, '5': 89, '6': 73,
               '7': 30, '8': 45}
SPOT = ['0x2C0B0', '0x2C116', '0x321E3']

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (BIG, RT, FUNCS):
        if not os.path.isfile(p):
            print('verify_resource_table: FAIL missing %s' % p)
            return 1
    B = json.load(io.open(BIG, encoding='utf-8'))
    T = json.load(io.open(RT, encoding='utf-8'))
    check(len(B['steps']) == WANT_STEPS, '巨型表步数 %d == %d'
          % (len(B['steps']), WANT_STEPS))
    names = [s[2] for s in B['steps']]
    check(names.count('0x6DF99') == 1 and names.count('0x6E1BA') == WANT_ROWS,
          '步数构成 = 1 × 0x6DF99 + %d × 0x6E1BA（实得 %d + %d）'
          % (WANT_ROWS, names.count('0x6DF99'), names.count('0x6E1BA')))
    rows = T['rows']
    check(len(rows) == WANT_ROWS, '资源表行数 %d == %d' % (len(rows), WANT_ROWS))
    check(len({r['slot'] for r in rows}) == WANT_ROWS, '773 个全局槽互不相同')
    check(T['groups'] == WANT_GROUPS, '组号分布 %r' % (T['groups'],))
    bad = [r['pc'] for r in rows if r['field5'] != r['group']]
    check(not bad, '每行 field5 == group（异常 %r）' % (bad[:3],))

    F = {x['fn']: x for x in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    rec = F.get('0x2C08A') or {}
    check(rec.get('purpose_confidence') == 'A', '0x2C08A 在索引里是 A')
    check('ref/script-bigtable-2C08A.json' in (rec.get('purpose') or '')
          and 'ref/resource-table.json' in (rec.get('purpose') or ''),
          '0x2C08A 的 purpose 指向两个表文件')

    if os.path.isfile(HCB):
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
        bad2 = []
        for pc in SPOT:
            got = ins.get(int(pc, 16))
            if not got or got[1] != 'call' or got[2][0] != 0x6E1BA:
                bad2.append((pc, got))
        check(not bad2, '3 个抽样 pc 回 HCB 复核都是 call 0x6E1BA（异常 %r）'
              % (bad2[:2],))
    else:
        print('SKIP: 缺 HCB -> 抽样复核跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 资源表 773 行 / 巨型表 774 步，组号分布与 field5==group 全部核对通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())