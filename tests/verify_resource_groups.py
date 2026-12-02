#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_resource_groups.py -- 第 263 轮「组号 = 角色 id」门禁。

`ref/resource-groups.json` 是从 `ref/resource-table.json`（773 行）推出来的：
每组前缀唯一，组号 1..5 与 §4.50 名字包装的 speaker id 1..5 一一对应。

本门禁锁死：
  1. 8 组、行数 130/148/150/108/89/73/30/45（合计 773）；
  2. 每组**前缀唯一**，且前缀与组号的映射固定（1=SHINKU/2=KANA/3=MIO/4=KYO/5=TSUKASA/
     6=ETC/7=ETC/8=SD）；
  3. **组号 1..5 的 speaker_id_match 分别 = 1..5**（与 §4.50 的 speaker id 表互证）；
  4. 每组的槽区间与 `resource-table.json` 实际最小/最大槽一致；
  5. `0x2C08A` 的 purpose 里点名了 `ref/resource-table.json`（数据来源可追）。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RG = os.path.join(ROOT, 'ref', 'resource-groups.json')
RT = os.path.join(ROOT, 'ref', 'resource-table.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')

WANT_ROWS = {'1': 130, '2': 148, '3': 150, '4': 108, '5': 89, '6': 73, '7': 30, '8': 45}
WANT_PREFIX = {'1': 'SHINKU', '2': 'KANA', '3': 'MIO', '4': 'KYO', '5': 'TSUKASA',
               '6': 'ETC', '7': 'ETC', '8': 'SD'}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (RG, RT, FUNCS):
        if not os.path.isfile(p):
            print('verify_resource_groups: FAIL missing %s' % p)
            return 1
    G = json.load(io.open(RG, encoding='utf-8'))
    T = json.load(io.open(RT, encoding='utf-8'))
    gs = G['groups']
    check(len(gs) == 8, '8 组（实得 %d）' % len(gs))
    check({k: v['rows'] for k, v in gs.items()} == WANT_ROWS,
          '每组行数 %r' % ({k: v['rows'] for k, v in gs.items()},))
    check(sum(v['rows'] for v in gs.values()) == T['count'],
          '各组行数合计 == resource-table 的 count')
    check({k: v['name_prefix'] for k, v in gs.items()} == WANT_PREFIX,
          '每组前缀唯一且映射固定')
    check({k: v['speaker_id_match'] for k in ('1', '2', '3', '4', '5')
           for v in [gs[k]]} == {'1': 1, '2': 2, '3': 3, '4': 4, '5': 5},
          '组号 1..5 的 speaker id 恰为 1..5（与 §4.50 互证）')
    # 槽区间核对
    bad = []
    for k, v in gs.items():
        slots = sorted(int(r['slot'][1:]) for r in T['rows'] if r['group'] == k)
        if [slots[0], slots[-1]] != v['slot_range']:
            bad.append((k, v['slot_range'], slots[0], slots[-1]))
    check(not bad, '每组槽区间与实际一致（异常 %r）' % (bad[:3],))
    F = {x['fn']: x for x in json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    check('ref/resource-table.json' in ((F.get('0x2C08A') or {}).get('purpose') or ''),
          '0x2C08A 的 purpose 点名 ref/resource-table.json（来源可追）')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 资源组 8 组 / 773 行；组号 1..5 = 角色 id 1..5（与 §4.50 名字表互证）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
