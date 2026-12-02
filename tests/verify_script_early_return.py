#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_early_return.py -- 第 223 轮「入口即返回」被禁用函数门禁。

结论（只依赖 iroseka.hcb 字节）：
  若函数入口（`initstack`）的下一条指令就是 `ret`/`ret2`，则该函数**永不执行函数体**。
  全脚本共 **26 个**这样的函数，其中 **12 个**在零调用桶里（这部分合计 **90 条死指令**）。
  两个大的：`0x4229B`（`initstack[1,1]`，44 条 body / 42 条死）原本是 `g207` 通道音量三段逻辑；
  `0x3DAB4`（`initstack[1,0]`，40 条 body / 38 条死）原本是音频控制 + 跳过开关设置。
  另一个可与「10 个 body=3 的空函数」互相印证：那 10 个正是 body = `initstack; ret; ret`。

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

REF = os.path.join(ROOT, 'ref', 'script-early-returns.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'scan-script-early-return.py')
CALLS = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_ALL = 26
WANT_ZERO = 12
WANT_DEAD = 90
WANT_BIG = {'0x4229B': (44, 42), '0x3DAB4': (40, 38)}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(REF):
        print('verify_script_early_return: FAIL missing %s' % REF)
        return 1
    d = json.load(io.open(REF, encoding='utf-8'))
    check(d.get('count_all') == WANT_ALL,
          '被禁用函数总数 %r == %d' % (d.get('count_all'), WANT_ALL))
    check(d.get('count_zero_call') == WANT_ZERO,
          '零调用桶内的被禁用函数 %r == %d'
          % (d.get('count_zero_call'), WANT_ZERO))
    check(d.get('dead_instr_zero_call') == WANT_DEAD,
          '零调用桶内死指令 %r == %d'
          % (d.get('dead_instr_zero_call'), WANT_DEAD))
    by = {r['fn']: r for r in d.get('functions') or []}
    for fn, (body, dead) in WANT_BIG.items():
        r = by.get(fn)
        if not r:
            fails.append('%s 不在清单里' % fn)
            continue
        check(r['body_instr'] == body and r['dead_instr'] == dead,
              '%s body=%d dead=%d（实际 %d/%d）'
              % (fn, body, dead, r['body_instr'], r['dead_instr']))
        # ret 必须紧跟入口
        check(int(r['ret_at'], 16) == int(fn, 16) + 3,
              '%s 的 ret 紧跟入口（%s）' % (fn, r['ret_at']))

    if os.path.isfile(CALLS):
        zc = json.load(io.open(CALLS, encoding='utf-8'))
        zmap = {r['fn']: r for r in zc['functions']}
        zero_fns = {r['fn'] for r in d['functions']
                    if r['callers'] == 0 and not r['thread_entry']}
        check(zero_fns == {r['fn'] for r in d['functions'] if r['fn'] in zmap},
              '「零调用桶内的被禁用函数」全部落在零调用索引里（%d 个）'
              % len(zero_fns))
        for fn in ('0x4229B', '0x3DAB4'):
            r = zmap.get(fn)
            if not r:
                fails.append('%s 不在零调用索引里' % fn)
                continue
            check(bool(r.get('purpose')) and r.get('purpose_confidence') == 'A',
                  '%s 已有 A 级用途（被禁用 + 体内原逻辑）' % fn)
            check('禁用' in (r.get('purpose') or ''), '%s 用途写明「被禁用」' % fn)

    if os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   scan-script-early-return --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '被禁用函数与 HCB 重算一致')
    else:
        check(False, '缺 scripts/scan-script-early-return.py')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 26 个「入口即 ret」的被禁用函数（零调用桶 12 个 / 90 条死指令）；'
          '0x4229B(44/42) 与 0x3DAB4(40/38) 已给 A 级用途')
    return 0


if __name__ == '__main__':
    sys.exit(main())