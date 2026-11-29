#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审计「引擎输入位掩码到底谁写」（A 类：只抄指令，不猜）。

背景：`TextSkip(127)` 的消费者在 `0x431084`，它把 `mode&1 → 0x90`、
`mode&2 → 0x60` 拼成掩码，再 `test %edx,0x43c(engine)`。要真的实现这一步，
得知道 `engine+0x43C` 的每一位对应哪个按键。本脚本负责把"这个字段在 exe 里
有没有写点"查清并冻结。

产物 `ref/exe-input-mask.json`。

用法：
    python scripts/audit-input-mask.py            # 打印 + 写 json
    python scripts/audit-input-mask.py --check    # 只比对（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-input-mask.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')
FIELD_RE = re.compile(r'(0x(?:43c|308))\(%e[a-z]{2}\)', re.I)

# 已知的读点（人工分类，写进 json 供门禁断言）
READ_NOTES = {
    0x4310A4: 'TextSkip 消费点：掩码与"输入按下位"求交（test %edx,0x43c(engine)）',
    0x437770: 'InputGetDown 类 handler：把掩码读出来当返回值',
}

# 键→位的映射表机制（0x441610 家族）：读映射表某字节 → 1<<n → and/not/or 结构字段
KEYBIT_SITES = [
    (0x441616, 'movsbl (%ecx,%eax,1),%ecx', '从映射表读"键 → 位号"'),
    (0x44161A, 'cmp    $0xffffffff,%ecx', '0xFF / -1 = 该键没有位号'),
    (0x441624, 'shl    %cl,%edx', '位号 → 掩码'),
    (0x441628, 'and    %edx,0x308(%eax)', '清位（0x308 是另一个掩码字段）'),
]


def load_rows(path):
    rows = []
    with io.open(path, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            m = LINE_RE.match(line.rstrip('\n'))
            if m:
                rows.append((int(m.group(1), 16), m.group(3).split('#')[0].strip()))
    return rows


def classify(ins):
    """判读写：先看助记符（test/cmp 只读、不写），再看操作数位置。

    AT&T 是 `助记符 src,dst`：`mov %x,off(%r)` 写、`mov off(%r),%x` 读。
    不能只看"最后一个是内存操作数"——`test %edx,off(%r)` 的最后一个是内存，
    但它**不写**（2026-11-29 第一版就是在这里把 0x43C 误判出一个写点）。
    """
    parts = ins.split(None, 1)
    mnem = parts[0] if parts else ''
    ops = parts[1] if len(parts) > 1 else ''
    if mnem in ('test', 'testb', 'cmp', 'cmpb', 'lea', 'push'):
        return 'read'
    if ',' in ops:
        dst = ops.rsplit(',', 1)[1].strip()
        if FIELD_RE.search(dst):
            return 'write'
    return 'read'


def audit(rows):
    sites = []
    for addr, ins in rows:
        hit = FIELD_RE.search(ins)
        if hit is None:
            continue
        off = '0x%x' % int(hit.group(1), 16)
        rec = {'pc': '0x%06x' % addr, 'field': off, 'instr': ins,
               'kind': classify(ins)}
        if addr in READ_NOTES:
            rec['what'] = READ_NOTES[addr]
        sites.append(rec)
    fields = {}
    for rec in sites:
        f = fields.setdefault(rec['field'], {'reads': 0, 'writes': 0})
        if rec['kind'] == 'write':
            f['writes'] += 1
        else:
            f['reads'] += 1
    keybit = []
    by_addr = {a: i for a, i in rows}
    for addr, want, what in KEYBIT_SITES:
        got = by_addr.get(addr)
        if got != want:
            print('FAIL: 0x%x = %r（期望 %r）' % (addr, got, want))
            raise SystemExit(1)
        keybit.append({'pc': '0x%06x' % addr, 'instr': want, 'what': what})
    return {
        'note': '引擎输入位掩码（engine+0x43C / engine+0x308）的引用点审计（A 类）；'
                '由 scripts/audit-input-mask.py 生成',
        'fields': fields,
        'sites': sites,
        'keybit': {
            'helper': '0x441610（键 → 位号 → 掩码；映射表按 this 索引）',
            'sites': keybit,
            'fields_touched': '0x308（不是 0x43C）',
        },
        'question': 'engine+0x43C 的每一位对应哪个按键？',
        'answer': '本 exe 的 .text 里**没有**对 0x43C 的写点（只有 2 个读点：'
                  '0x4310A4 的 TextSkip 测试、0x437770 的输入查询 handler）。'
                  '键→位机制本身在 0x441610 家族里，但它操作的是 engine+0x308，'
                  '不是 0x43C。所以 **0x43C 的值来自 exe 之外**（原版外壳/加载器/'
                  '外部钩子），静态分析拿不到"位 ↔ 按键"的映射。',
        'impact': 'TextSkip(127) 的消费者（0x431084）在语义上已经清楚，但要真正'
                  '实现"操作上一样"，需要这个位映射；目前只能把它记为"已逆清、'
                  '缺映射、未实现"。本引擎的合成输入掩码 click_mask=0x0B 因此继续'
                  '是一个**显式的引擎侧输入模型**，不是从原版抄来的常量。',
        'side_facts': [
            'FVPKernel.dll 只 import KERNEL32（console/file/heap），且 iroseka_HD.exe '
            '不 import 它 —— 它不是输入/渲染内核，与本模型无关',
            'iroseka_HD.exe 的 USER32 导入里**没有** GetAsyncKeyState / '
            'GetKeyboardState，只有 GetCursorPos / SetCursorPos / GetSystemMetrics',
        ],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    opt = ap.parse_args(argv)
    if not os.path.isfile(ASM):
        print('SKIP: 缺原版程序清单 %s（work/ 不入库）' % ASM)
        return 0
    result = audit(load_rows(ASM))
    text = json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + '\n'
    if opt.check:
        if not os.path.isfile(OUT_JSON):
            print('FAIL: 缺基线 %s' % OUT_JSON)
            return 1
        if io.open(OUT_JSON, encoding='utf-8').read() != text:
            print('FAIL: %s 与重新审计的结果不一致' % OUT_JSON)
            return 1
        print('OK: %s 与重新审计一致' % OUT_JSON)
        return 0
    io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n').write(text)
    print('== engine+0x43C / +0x308 的引用点 ==')
    for f, v in sorted(result['fields'].items()):
        print('  %s  reads=%d writes=%d' % (f, v['reads'], v['writes']))
    print('written %s' % OUT_JSON)
    return 0


if __name__ == '__main__':
    sys.exit(main())