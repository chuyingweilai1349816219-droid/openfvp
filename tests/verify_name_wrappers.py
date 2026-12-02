#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_name_wrappers.py -- 第 249 轮「名前（角色名）显示包装 18 条」门禁。

结论（A 级）：`callees` 含 `0x6BCCD`（表项 getter）与 `0x3A0A0`（名前/台词窗口文本设置）的
**18 条** G 函数是同一族「按 `arg2` 选名字串 → `0x3A0A0` 设文本 → `0x7618D|0x7619B` 刷新」，
每条体内有若干组 `pushstring` 名字串对，**名字串与调用地址都逐字来自字节**。

本门禁锁死：
  1. `ref/script-purposes-namewrappers.json` 与重算一致（`extract-name-wrappers.py --check`）；
  2. **18 条 / 60 个互不相同的名字串**；
  3. **`arg2` 取值 → 名字串组** 的映射（第 250 轮补）：样本 `0x00D82`（speaker id 11）第一组
     `arg2 == -1`、第二组为 else；`0x00117`（id 2）第一组 `-1`、第二组 `1`；`0x00318`（id 3）
     第二组 `arg2 == 8`；18 条每条都有 `speaker_id` 与 `id_map`；
  4. 抽 4 条核对组数与首组名字串：
     `0x00117` 7 组 `'　 ？？？ 　'`/`'　？加奈　　'`；`0x00318` 6 组；`0x004DE` 4 组；`0x0061E` 5 组；
  5. 每条都写出 `0x3A0A0` 与 `0x6BCCD` 的证据；
  6. 18 条在 `ref/script-functions.json` 里都是 confidence=A。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

NW = os.path.join(ROOT, 'ref', 'script-purposes-namewrappers.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-name-wrappers.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT = 18
WANT_NAMES = 60
CASES = {
    '0x00117': (7, '　 ？？？ 　', '　？加奈　　'),
    '0x00318': (6, '　 ？？？ 　', None),
    '0x004DE': (4, '　 ？？？ 　', None),
    '0x0061E': (5, '　 ？？？ 　', None),
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (NW, FUNCS):
        if not os.path.isfile(p):
            print('verify_name_wrappers: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(NW, encoding='utf-8'))
    check(T.get('count') == WANT, '条目数 %r == %d' % (T.get('count'), WANT))
    check(len(T.get('names') or []) == WANT_NAMES,
          '互不相同的名字串 %d == %d' % (len(T.get('names') or []), WANT_NAMES))
    P = T['purposes']
    bad = []
    for k, (n, s1, s2) in CASES.items():
        v = P.get(k)
        if not v:
            bad.append((k, 'missing'))
            continue
        if v.get('groups') != n:
            bad.append((k, 'groups', v.get('groups')))
        if s1 not in v['purpose']:
            bad.append((k, 'name1', s1))
        if s2 and s2 not in v['purpose']:
            bad.append((k, 'name2', s2))
    check(not bad, '4 条样本的组数与名字串全对（异常 %r）' % (bad[:3],))
    bad2 = [k for k, v in P.items()
            if '0x3A0A0' not in v['evidence'] or '0x6BCCD' not in v['evidence']]
    check(not bad2, '每条证据都含 0x3A0A0 与 0x6BCCD（异常 %r）' % (bad2[:3],))

    # arg2 映射断言
    map_bad = []
    for k, want_id, want_keys in (('0x00D82', 11, (-1, None)),
                                  ('0x00117', 2, (-1, 1)),
                                  ('0x00318', 3, (-1, 8))):
        v = P.get(k) or {}
        if v.get('speaker_id') != want_id:
            map_bad.append((k, 'speaker_id', v.get('speaker_id')))
            continue
        got = tuple(e.get('arg2') for e in (v.get('id_map') or [])[:2])
        if got != want_keys:
            map_bad.append((k, 'arg2', got))
    check(not map_bad, '3 条样本的 speaker_id 与 arg2 映射全对（异常 %r）' % (map_bad,))
    check(len(T.get('speakers') or []) == 18,
          'speakers 表 18 条（实得 %d）' % len(T.get('speakers') or []))
    check(all((v.get('id_map') or []) for v in P.values()),
          '18 条都有 id_map')

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    bad3 = [k for k in P if (F.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad3, '18 条在索引里都是 A（异常 %r）' % (bad3[:5],))

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-name-wrappers --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '18 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 名前显示包装 18 条 / 60 个名字串按模板解出；全部 A 级')
    return 0


if __name__ == '__main__':
    sys.exit(main())