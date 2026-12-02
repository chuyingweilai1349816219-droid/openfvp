#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_floats.py -- 第 224 轮「pushfloat 是 4 字节单精度」门禁。

结论（A 类，来自 exe handler）：
  opcode 0x0d 的 handler = `0x445b10`：
    0x445b2f `flds (%edx,%esi,1)`     从脚本读 **4 字节单精度**
    0x445b32 `add $0x4,%edx`          pc 前进 **4**（不是 8）
    0x445b44 `fstps 0xc(%ecx,%eax,8)` 存回单精度
  ⇒ 立即数是 float32：`0x3FF00000` = **1.875**、`0x3FD80000` = **1.6875**。
  旧稿按「双精度高 32 位」读成 1.0 / 0.375 是错的（第 224 轮订正）。

本门禁锁死：
  1. handler 里那三条指令确实存在（`scripts/extract-script-floats.py --check` 会重算）；
  2. 全脚本 57 个 pushfloat 站点、5 个不同 float32 值（`ref/script-floats.json`）；
  3. 三个受影响的旧结论（`0x35AB7`/`0x35933`/`0x35D76`）已改写成 1.875 / 1.6875，
     且 `ref/script-functions.json` 里不再出现「×1.0」「×0.375」这类误读；
  4. `0x35CD0`/`0x35D56`（零调用桶）写的也是 1.875 / 1.6875。

缺 work/iroseka_HD.asm 或 iroseka.hcb 时对应检查打印 SKIP。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-script-floats.py')
FLOATS = os.path.join(ROOT, 'ref', 'script-floats.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
ZCALL = os.path.join(ROOT, 'ref', 'script-zero-calls.json')

WANT_SITES = 57
WANT_VALUES = 5
WANT_F32 = {1.875: 21, 1.6875: 19, 1.399999976158142: 14,
            1.2400000095367432: 2, 0.75: 1}
FIXED_FNS = ('0x35AB7', '0x35933', '0x35D76')
BAD_TEXT = ('×1.0', '×0.375', '(1.0f)', '(0.375f)')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for path in (FLOATS, FUNCS, ZCALL):
        if not os.path.isfile(path):
            print('verify_script_floats: FAIL missing %s' % path)
            return 1
    d = json.load(io.open(FLOATS, encoding='utf-8'))
    check(d.get('encoding') == 'float32 (4 bytes, flds/fstps)',
          '编码记录 = float32 (4 bytes)')
    check(d.get('handler') == '0x445b10', 'handler = 0x445b10')
    check(d.get('sites') == WANT_SITES, 'pushfloat 站点 %r == %d'
          % (d.get('sites'), WANT_SITES))
    check(d.get('distinct_values') == WANT_VALUES,
          '不同 float32 值 %r == %d' % (d.get('distinct_values'), WANT_VALUES))
    got = {r['float32']: r['sites'] for r in d.get('values') or []}
    check(got == WANT_F32, '值/站数分布 == 期望（实际 %r）' % (got,))
    ev = {e['addr']: e['instr'] for e in d.get('handler_evidence') or []}
    check(ev.get('0x445b2f', '').startswith('flds'), '0x445b2f = flds（4 字节读）')
    check('add $0x4' in ev.get('0x445b32', ''), '0x445b32 = add $0x4（pc 前进 4）')

    fn = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    by = {r['fn']: r for r in fn}
    for a in FIXED_FNS:
        r = by.get(a)
        if not r:
            fails.append('%s 不在索引里' % a)
            continue
        txt = (r.get('purpose') or '') + (r.get('purpose_evidence') or '')
        check('1.875' in txt or '1.6875' in txt, '%s 已写成 float32 值' % a)
        check(not any(b in txt for b in BAD_TEXT),
              '%s 不再出现旧误读（×1.0 / ×0.375）' % a)
    # 全索引不应再有「×1.0」「×0.375」这类误读
    bad = [r['fn'] for r in fn
           if any(b in ((r.get('purpose') or '') + (r.get('purpose_evidence') or ''))
                  for b in BAD_TEXT)]
    check(not bad, '全索引没有「×1.0 / ×0.375」误读（命中 %r）' % (bad[:5],))

    zc = json.load(io.open(ZCALL, encoding='utf-8'))['functions']
    zby = {r['fn']: r for r in zc}
    for a in ('0x35CD0', '0x35D56'):
        r = zby.get(a)
        if not r:
            fails.append('%s 不在零调用索引里' % a)
            continue
        txt = (r.get('purpose') or '')
        check('1.875' in txt and '1.6875' in txt, '%s 写的是 1.875 / 1.6875' % a)

    if os.path.isfile(ASM) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-script-floats --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '浮点常数与 HCB 重算一致')
    else:
        print('SKIP: work/iroseka_HD.asm 缺失 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: pushfloat = 4 字节单精度（handler 0x445b10 flds + add $0x4）；'
          '57 站点 / 5 个值 = 1.875, 1.6875, 1.4, 1.24, 0.75；'
          '三处旧误读（1.0 / 0.375）已订正')
    return 0


if __name__ == '__main__':
    sys.exit(main())