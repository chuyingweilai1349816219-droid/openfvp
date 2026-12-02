#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-script-floats.py —— 定死 `pushfloat`（opcode 0x0d）的编码：**4 字节单精度**。

为什么（第 224 轮）：
  `0x35CD0`（PrimSetUV）与 `0x35D56`（SaveThumbSize）里出现的立即数
  `0x3FF00000` / `0x3FD80000` 有两种解释：
    * 按 4 字节单精度（float32）：1.875 / 1.6875
    * 按「双精度高 32 位」：1.0 / 0.375
  两种解释给出不同的 UV / 缩略图尺寸语义，必须先定死。

证据（exe handler，A 类）：
  `ref/exe-vm-ops.json` 的 opcode 0x0d → handler `0x445b10`：
      00445b2f: d9 04 32        flds   (%edx,%esi,1)      ← 从脚本读 **4 字节单精度**
      00445b32: 83 c2 04        add    $0x4,%edx           ← pc 前进 4（不是 8）
      00445b44: d9 5c c1 0c     fstps  0xc(%ecx,%eax,8)    ← 存回单精度
  ⇒ 引擎读的是 float32，立即数 4 字节。
  （对照：opcode 0x0e → `0x445b50` 是 pushstring（长度字节 + 数据）；
    opcode 0x0f → `0x445b90` 是 pushglobal（movswl + 全局数组 0x68dfbc），表对齐无误。）

产物 `ref/script-floats.json`：57 个 pushfloat 站点的 float32 值分组。
用法：
  python scripts/extract-script-floats.py            # 打印 + 写 json
  python scripts/extract-script-floats.py --check    # 只比对冻结 json
"""
import argparse
import io
import json
import os
import struct
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-floats.json')

HANDLER_EVIDENCE = [
    {'addr': '0x445b2f', 'instr': 'flds (%edx,%esi,1)',
     'meaning': '从脚本读 4 字节单精度浮点'},
    {'addr': '0x445b32', 'instr': 'add $0x4,%edx',
     'meaning': 'pc 前进 4 字节（不是 8）⇒ 立即数是 float32'},
    {'addr': '0x445b44', 'instr': 'fstps 0xc(%ecx,%eax,8)',
     'meaning': '把单精度值存进 Variant 的 value 槽'},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    sites = [(p, ins[p][2][0]) for p in pcs if ins[p][1] == 'pushfloat']
    by_val = defaultdict(list)
    for p, raw in sites:
        v = struct.unpack('<f', struct.pack('<I', raw))[0]
        by_val[v].append('0x%05X' % p)
    rows = []
    for v, ps in sorted(by_val.items(), key=lambda kv: -len(kv[1])):
        rows.append({
            'float32': v,
            'raw_hex': '0x%08X' % struct.unpack('<I', struct.pack('<f', v))[0],
            'sites': len(ps),
            'first_sites': ps[:6],
        })
    # 与常见 HD 比例的算术对照（算术是事实，用途是待验证的假设）
    ratio_notes = []
    for v, num, den, note in ((1.875, 1920, 1024, '1920/1024'),
                              (1.6875, 1080, 640, '1080/640')):
        ratio_notes.append({
            'float32': v, 'ratio': note, 'exact': abs(num / den - v) < 1e-12,
            'hypothesis': '若成立则为「1024×640 → 1920×1080」的 HD 坐标缩放；'
                          '用途待独立验证（不能只凭比例就下结论）',
        })
    res = {
        'schema': 'fvp-script-floats/1',
        'source': 'iroseka.hcb + work/iroseka_HD.asm',
        'opcode': '0x0d pushfloat',
        'encoding': 'float32 (4 bytes, flds/fstps)',
        'handler': '0x445b10',
        'handler_evidence': HANDLER_EVIDENCE,
        'sites': len(sites),
        'distinct_values': len(by_val),
        'values': rows,
        'ratio_notes': ratio_notes,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-floats.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        bad = [k for k in ('sites', 'distinct_values', 'encoding')
               if old.get(k) != res.get(k)]
        oval = [r['float32'] for r in old.get('values') or []]
        nval = [r['float32'] for r in rows]
        if oval != nval:
            bad.append('values')
        if bad:
            print('check: FAIL 变化 %r' % bad)
            return 1
        print('check: OK（%d 个站点 / %d 个不同 float32 值，编码 = 4 字节单精度）'
              % (res['sites'], res['distinct_values']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('pushfloat 站点 %d，不同 float32 值 %d，编码 = 4 字节单精度（handler 0x445b10 flds/add $4）'
          % (res['sites'], res['distinct_values']))
    for r in rows:
        print('  %-22r 0x%08X  x%d  %s'
              % (r['float32'], int(r['raw_hex'], 16), r['sites'],
                 ', '.join(r['first_sites'][:3])))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())