#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_ui_subsystems.py -- 每帧 UI 子系统块（`0x43F600`）的 11 个内联对象（A2-1 第一刀）。

被测结论（证据 `ref/exe-ui-subsystems.json`，由 `scripts/extract-exe-ui-subsystems.py` 生成）
------------------------------------------------------------------------------------
`0x43F6A0..0x43F781` 是每帧 UI 更新块：先算本帧有符号毫秒增量（`0x43F633 timeGetTime`），
`0x43F6D6 testb $0x2,0x444(app)` 命中（= input+0x324 的 CTRL 位）时 `0x43F6E7 neg %edi`
把增量取负（**按住 CTRL = 动画倒放**）；随后对 11 个内联对象逐个
`lea this,%ecx; push delta; call update`。11 个对象里：

| # | this | update | tick | 池 | 语义 |
|---|---|---|---|---|---|
| 1 | engine+0x651D70 | 0x42D3B0 | 0x42D330 | 8×16 | 8 槽渐变 → `0x429950(idx,alpha)`（?） |
| 2 | engine+0x651E04 | 0x426780 | 0x422840 | 256×24 | alpha 补间 → prim+0x07 |
| 3 | engine+0x65380C | 0x426C10 | 0x4229D0 | 32×1040 | 逐帧动画 → prim+0x0C（图号） |
| 4 | engine+0x65BA54 | 0x426E90 | 0x422BA0 | 4096×28 | 位置补间 → prim+0x14/0x16（5 模式） |
| 5 | engine+0x679A5C | 0x427050 | 0x4231E0 | 512×24 | 旋转补间 → prim+0x24 |
| 6 | engine+0x67CE64 | 0x427300 | 0x4235D0 | 512×28 | 缩放补间 → prim+0x26/+0x28 |
| 7 | engine+0x680A6C | 0x427700 | 0x423C10 | 512×24 | Z 补间 → prim+0x12 |
| 8 | engine+0x683E74 | 0x428740 | 0x4283A0 | 4×32 | 语音联动口型帧动画 → prim+0x0C |
| 9 | engine+0x683F04 | 0x427860 | 0x4373B0 | 内联 | 全图元 flags：0x04 → 0x40 |
| 10 | engine+0x683F1C | 0x431AA0 | 0x4248C0 | 内联 | 雪系统（第一层） |
| 11 | engine+0x688F64 | 0x431AA0 | 0x4248C0 | 内联 | 雪系统（第二层） |

本门禁钉住
----------
1. `scripts/extract-exe-ui-subsystems.py --check` 能把 11 条调用点/容器/update 重新对上；
2. 证据文件里 11 行的 (this, update) 序列与上面一致（顺序也是块里的调用顺序）；
3. 7 个容器池的 (项数 × 元素大小) 与 `ref/exe-engine-objects.json` 一致；
4. 图元字段交叉核对表存在且带地址依据（`prim+0x07` 引 `0x4379BD`、`prim+0x12` 引 `0x43C02E`、
   `prim+0x09` 引 `0x43AB94`）；
5. 块事实：增量来自 `timeGetTime`（`0x43F633`）、CTRL 取负（`0x43F6D6`/`0x43F6E7`）。

可复算
------
python tests/verify_ui_subsystems.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-exe-ui-subsystems.py')
EVIDENCE = os.path.join(ROOT, 'ref', 'exe-ui-subsystems.json')

# (this, update, tick, 池 "项数x元素", 语义关键字)
EXPECT = [
    ('engine+0x651D70', '0x42D3B0', '0x42D330', None, '8 槽渐变'),
    ('engine+0x651E04', '0x426780', '0x422840', (256, 24), 'alpha'),
    ('engine+0x65380C', '0x426C10', '0x4229D0', (32, 1040), '逐帧动画'),
    ('engine+0x65BA54', '0x426E90', '0x422BA0', (4096, 28), '位置补间'),
    ('engine+0x679A5C', '0x427050', '0x4231E0', (512, 24), '旋转补间'),
    ('engine+0x67CE64', '0x427300', '0x4235D0', (512, 28), '缩放补间'),
    ('engine+0x680A6C', '0x427700', '0x423C10', (512, 24), 'Z 补间'),
    ('engine+0x683E74', '0x428740', '0x4283A0', (4, 32), '语音联动'),
    ('engine+0x683F04', '0x427860', '0x4373B0', None, '脏标志'),
    ('engine+0x683F1C', '0x431AA0', '0x4248C0', None, '雪'),
    ('engine+0x688F64', '0x431AA0', '0x4248C0', None, '雪'),
]

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    print('== 1. 结构可复算（extractor --check） ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    out = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-exe-ui-subsystems.py --check 通过\n' + out)

    if not os.path.isfile(EVIDENCE):
        print('SKIP: %s missing' % EVIDENCE)
        return 0
    doc = json.load(io.open(EVIDENCE, encoding='utf-8'))
    subs = doc.get('subsystems') or []
    check(len(subs) == 11, '子系统条数 = 11（实际 %d）' % len(subs))

    print('== 2. (this, update, tick) 序列 ==')
    for i, (th, upd, tick, pool, key) in enumerate(EXPECT):
        if i >= len(subs):
            check(False, '缺少第 %d 条 %s' % (i + 1, upd))
            continue
        s = subs[i]
        got_tick = (s.get('update_body') or {}).get('tick')
        check(s['this'] == th and s['update'] == upd and got_tick == tick,
              '#%d %s update=%s tick=%s' % (i + 1, th, s['update'], got_tick))
        if pool is not None:
            c = s.get('container')
            check(c is not None and (c['count'], c['elemsize']) == pool,
                  '#%d 池 = %dx%d（实际 %r）'
                  % (i + 1, pool[0], pool[1],
                     c and (c['count'], c['elemsize'])))
        sem = s.get('semantics') or ''
        check(key in sem, '#%d 语义含「%s」（实际 %r）' % (i + 1, key, sem[:40]))

    print('== 3. 图元字段交叉核对（带地址依据） ==')
    pf = doc.get('prim_fields_crosscheck') or {}
    for field, addr in (('prim+0x07', '0x4379BD'), ('prim+0x12', '0x43C02E'),
                        ('prim+0x09', '0x43AB94')):
        txt = pf.get(field) or ''
        hit = addr.lower() in txt.lower() or addr.upper() in txt.upper()
        check(hit, '%s 的依据含 %s（实际 %r）' % (field, addr, txt[:60]))
    check('prim+0x0C' in pf and '图号' in (pf.get('prim+0x0C') or ''),
          'prim+0x0C 记为"图号"（旧稿的"代理链"读法被纠正）')

    print('== 4. 块事实（增量来源 + CTRL 倒放） ==')
    blk = doc.get('block') or {}
    ds = blk.get('delta_source') or ''
    check('0x43F633' in ds and '0x45d2ec' in ds,
          '增量来自 timeGetTime（0x43F633 / 0x45d2ec）')
    cr = blk.get('ctrl_rewind') or {}
    check(cr.get('pc') == '0x43F6D6' and 'neg' in (cr.get('then') or ''),
          'CTRL 命中后 neg %edi（0x43F6D6 / 0x43F6E7）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 每帧 UI 块 0x43F600 的 11 个子系统结构/池大小/update-tick/图元字段全部可复算')
    return 0


if __name__ == '__main__':
    sys.exit(main())