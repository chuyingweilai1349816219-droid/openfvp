#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 exe 里抄出**文本类 handler 的实参规则**（A 类）。

本轮覆盖四个 handler，规则全部是"逐分量 cmpb type==2 + 范围检查，不满足就跳过
那一个分量"这一族：

  * TextBuff(110)  0x43C830：层号 0..0x1F；w/h 缺省 8，int 且 >=0 才覆盖；
  * TextColor(112) 0x43C8D0：层号 0..0x1F；R/G/B 各自 int 且 0..0xFF，否则保持原值；
  * TextOutSize(120) 0x43C960：层号 0..0x1F；arg2 0..0xC、arg3 0..0x8，逐个跳过；
  * TextSize(126)  0x43CD60：层号 0..0x1F；arg2 0xC..0x40、arg3 0x8..0x20，逐个跳过。

产物 `ref/exe-text-handlers.json`。

用法：
    python scripts/extract-exe-text-handlers.py            # 打印 + 写 json
    python scripts/extract-exe-text-handlers.py --check    # 只比对（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-text-handlers.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')

# (handler pc, command id, 名称, 关键指令 pc → 期望助记符)
HANDLERS = [
    (0x43C830, 110, 'TextBuff', [
        (0x43C834, 'cmpb   $0x2,(%eax)'),
        (0x43C840, 'cmp    $0x1f,%ecx'),
        (0x43C858, 'mov    $0x8,%edi'),
        (0x43C861, 'mov    0xc(%eax),%edx'),
        (0x43C87B, 'call   0x430ea0'),
    ]),
    (0x43C8D0, 112, 'TextColor', [
        (0x43C8D5, 'cmpb   $0x2,(%esi)'),
        (0x43C8E1, 'cmp    $0x1f,%eax'),
        (0x43C8FA, 'mov    0xc(%esi),%eax'),
        (0x43C901, 'cmp    $0xff,%eax'),
        (0x43C918, 'mov    0x14(%esi),%eax'),
        (0x43C934, 'mov    0x1c(%esi),%eax'),
    ]),
    (0x43C960, 120, 'TextOutSize', [
        (0x43C965, 'cmpb   $0x2,(%esi)'),
        (0x43C971, 'cmp    $0x1f,%eax'),
        (0x43C991, 'cmp    $0xc,%eax'),
        (0x43C9AD, 'cmp    $0x8,%eax'),
    ]),
    (0x43DA70, 113, 'TextFont', [
        (0x43DA75, 'cmpb   $0x2,(%edi)'),
        (0x43DA81, 'cmp    $0x1f,%ecx'),
        (0x43DAA3, 'sar    $0x2,%esi'),
        (0x43DAA6, 'dec    %esi'),
        (0x43DAB0, 'cmp    $0xfffffffb,%eax'),
        (0x43DAB5, 'cmp    %esi,%eax'),
        (0x43DAD8, 'call   0x424860'),
    ]),
    (0x43CBB0, 125, 'TextShadowDist', [
        (0x43CBB4, 'cmpb   $0x2,(%edx)'),
        (0x43CBC0, 'cmp    $0x1f,%eax'),
        (0x43CBDA, 'mov    0xc(%edx),%eax'),
        (0x43CBE1, 'xor    %eax,%eax'),
        (0x43CBEC, 'cmp    $0xc,%eax'),
        (0x43CBFA, 'jmp    0x4248b0'),
    ]),
    (0x43CDD0, 127, 'TextSkip', [
        (0x43CDD4, 'cmpb   $0x2,(%eax)'),
        (0x43CDE0, 'cmp    $0x1f,%ecx'),
        (0x43CDFF, 'cmp    $0x3,%edx'),
        (0x43CE06, 'mov    %al,0x5d7(%ecx)'),
    ]),
    (0x43CE10, 128, 'TextSpace', [
        (0x43CE14, 'cmpb   $0x2,(%eax)'),
        (0x43CE20, 'cmp    $0x1f,%ecx'),
        (0x43CE3B, 'cmp    $0xffffffe0,%edx'),
        (0x43CE40, 'cmp    $0x20,%edx'),
        (0x43CE45, 'mov    %dx,0x5a8(%ecx)'),
        (0x43CE62, 'mov    %ax,0x5aa(%ecx)'),
    ]),
    (0x43CC10, 118, 'TextFormat', [
        (0x43CC17, 'cmp    %bl,(%eax)'),
        (0x43CC2A, 'cmp    $0x1f,%ecx'),
        (0x43CC48, 'cmp    $0xffffffe0,%edx'),
        (0x43CC7E, 'cmp    $0x40,%edx'),
        (0x43CC9E, 'cmp    %dx,0x5e8(%ecx)'),
        (0x43CCBD, 'cmp    $0xfffffff0,%edx'),
        (0x43CCD6, 'cmp    $0xfffffff0,%edx'),
    ]),
    (0x43CCF0, 119, 'TextFunction', [
        (0x43CCF4, 'cmpb   $0x2,(%eax)'),
        (0x43CD00, 'cmp    $0x1f,%ecx'),
        (0x43CD1F, 'cmp    $0x1,%edx'),
        (0x43CD37, 'cmp    $0x2,%edx'),
        (0x43CD4F, 'cmp    $0x2,%edx'),
    ]),
    (0x43CD60, 126, 'TextSize', [
        (0x43CD65, 'cmpb   $0x2,(%esi)'),
        (0x43CD71, 'cmp    $0x1f,%eax'),
        (0x43CD8D, 'cmp    $0xc,%eax'),
        (0x43CD92, 'cmp    $0x40,%eax'),
        (0x43CDAA, 'cmp    $0x8,%eax'),
        (0x43CDAF, 'cmp    $0x20,%eax'),
    ]),
]

# 文本样式块 tw+0x590..0x5B7 里，这四个命令写到哪些字段、这些字段有没有**读点**
# （= 真的被绘制/排版/存档代码消费）。这是 2026-11-29 第 16 轮补的：以前只冻结了
# "写什么"，没冻结"谁读"，于是"其余字段是死存储"这句话没有门禁守着。
STYLE_FIELDS = [
    ('0x5a4', 'TextFunction p2（0..2）'),
    ('0x5a5', 'TextFunction p1（0..1）'),
    ('0x5a6', 'TextFunction p3（0..2）'),
    ('0x5a8', 'TextFormat a / TextSpace x（-0x20..0x20，**同一对槽**）'),
    ('0x5aa', 'TextFormat b / TextSpace y（-0x20..0x20，**同一对槽**）'),
    ('0x5ac', 'TextFormat d = 行首缩进（0..0x40；写时还把笔位 0x5E8 抬到 >= d）'),
    ('0x5ae', 'TextFormat c（0..0x40）'),
    ('0x5b0', 'TextFormat f（-0x10..0x10）'),
    ('0x5b4', 'TextFormat e（-0x10..0x10）'),
    ('0x5d7', 'TextSkip mode（0..3）'),
]

# 读点/写点的人工分类（pc → 作用）。只列关键点；扫描时其余点也会带上。
SITE_NOTES = {
    0x430F4E: '窗口构造：按缺省值初始化样式块',
    0x430F55: '窗口构造：按缺省值初始化样式块',
    0x430F5C: '窗口构造：按缺省值初始化样式块',
    0x430F62: '窗口构造：按缺省值初始化样式块',
    0x430F68: '窗口构造：按缺省值初始化样式块',
    0x430F84: '窗口构造：按缺省值初始化样式块',
    0x430F8D: '窗口构造：按缺省值初始化样式块',
    0x430F94: '窗口构造：按缺省值初始化样式块',
    0x430F9B: '窗口构造：按缺省值初始化样式块',
    0x430E67: '文本复位：笔位 x := 0x5AC（**唯一被消费的 TextFormat 参数**）',
    0x4337A9: '行首：笔位 x := 0x5AC',
    0x432394: '窗口构造：0x5D7 清零',
    0x431084: 'TextSkip 消费点：按 mode 位拼输入掩码，命中输入位就置 win+0x5D8=1',
    0x42DB78: '存档序列化：把 0x5D7 当字节写进流（0x433850 的 style_block 之后）',
    0x43CC52: 'TextFormat a 写 0x5A8',
    0x43CC6B: 'TextFormat b 写 0x5AA',
    0x43CC83: 'TextFormat c 写 0x5AE',
    0x43CCA5: 'TextFormat d 写 0x5AC',
    0x43CCC7: 'TextFormat e 写 0x5B4',
    0x43CCE3: 'TextFormat f 写 0x5B0',
    0x43CD24: 'TextFunction p1 写 0x5A5',
    0x43CD3C: 'TextFunction p2 写 0x5A4',
    0x43CD56: 'TextFunction p3 写 0x5A6',
    0x43CE45: 'TextSpace x 写 0x5A8',
    0x43CE62: 'TextSpace y 写 0x5AA',
    0x43CE06: 'TextSkip 写 0x5D7',
}

TEXTSKIP_SITES = {
    'mode_bit0_to_mask': {'pc': '0x43108c', 'test': 'test $0x1,%cl',
                          'mask': '0x90',
                          'instr': 'test   $0x1,%cl / mov $0x90,%edx'},
    'mode_bit1_to_mask': {'pc': '0x431096', 'test': 'test $0x2,%cl',
                          'mask': '0x60',
                          'instr': 'test   $0x2,%cl / or $0x60,%edx'},
    'mask_tested_against': {'pc': '0x4310a4', 'value': 'engine+0x43C',
                            'instr': 'test   %edx,0x43c(%ecx)'},
    'on_hit': {'pc': '0x4310ac', 'effect': 'win+0x5D8 = 1（跳过中）',
               'instr': 'movb   $0x1,0x5d8(%esi)'},
}

RULES = {
    '110': {'layer': 'int 0..0x1F', 'w': '缺省 8；int 且 >=0 才覆盖',
            'h': '缺省 8；int 且 >=0 才覆盖', 'out_of_range': '越界走 0x430EA0 抛异常'},
    '112': {'layer': 'int 0..0x1F', 'r': 'int 0..0xFF，否则保持原值',
            'g': 'int 0..0xFF，否则保持原值', 'b': 'int 0..0xFF，否则保持原值',
            'out_of_range': '逐分量跳过，不钳位'},
    '120': {'layer': 'int 0..0x1F', 'a': 'int 0..0xC，否则保持原值',
            'b': 'int 0..0x8，否则保持原值', 'out_of_range': '逐分量跳过'},
    '126': {'layer': 'int 0..0x1F', 'w': 'int 0xC..0x40，否则保持原值',
            'h': 'int 0x8..0x20，否则保持原值', 'out_of_range': '逐分量跳过'},
    '113': {'layer': 'int 0..0x1F',
            'font1': 'int 且 -5..(字体表项数-1)，否则保持原值',
            'font2': 'int 且 -5..(字体表项数-1)，否则保持原值',
            'out_of_range': '逐分量跳过；上界是**动态**的（0x43DAA3/0x43DAA6：(end-begin)/4-1）'},
    '125': {'layer': 'int 0..0x1F',
            'dist': '**钳位**到 0..0xC（负数→0、>0xC→0xC），非 int→0',
            'out_of_range': '钳位（不是跳过）'},
    '127': {'layer': 'int 0..0x1F', 'mode': 'int 0..3，否则保持原值',
            'out_of_range': '跳过'},
    '128': {'layer': 'int 0..0x1F', 'x': 'int -0x20..0x20，否则保持原值',
            'y': 'int -0x20..0x20，否则保持原值', 'out_of_range': '逐分量跳过'},
    '118': {'layer': 'int 0..0x1F',
            'a1': 'tw+0x5A8，int -0x20..0x20',
            'a2': 'tw+0x5AA，int -0x20..0x20',
            'a3': 'tw+0x5AE，int 0..0x40',
            'a4': 'tw+0x5AC，int 0..0x40；新值比 pen(0x5E8) 大时一并抬高 pen',
            'a5': 'tw+0x5B4，int -0x10..0x10',
            'a6': 'tw+0x5B0，int -0x10..0x10',
            'out_of_range': '逐分量跳过（不满足的分量保持原值）'},
    '119': {'layer': 'int 0..0x1F', 'a': 'tw+0x5A5，int 0..1',
            'b': 'tw+0x5A4，int 0..2', 'c': 'tw+0x5A6，int 0..2',
            'out_of_range': '逐分量跳过'},
}


def load_rows(path):
    rows = {}
    with io.open(path, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            m = LINE_RE.match(line.rstrip('\n'))
            if m:
                rows[int(m.group(1), 16)] = m.group(3).split('#')[0].strip()
    return rows


def scan_style_fields():
    """扫 asm 里 tw+0x5A4..0x5B4 / 0x5D7 的每个引用点，按操作数位置判读/写。

    判据是**操作数位置**而不是助记符：`mov %x,off(%r)` 是写、`mov off(%r),%x` 是读；
    `cmp/test` 的 off 操作数一律算读。写点里再把 handler/构造函数的点标出来。
    """
    out = {}
    reg_re = re.compile(r'(0x5(?:a4|a5|a6|a8|aa|ac|ae|b0|b4|d7))\(%e[a-z]{2}\)',
                        re.I)
    with io.open(ASM, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            m = LINE_RE.match(line.rstrip('\n'))
            if not m:
                continue
            addr = int(m.group(1), 16)
            ins = m.group(3).split('#')[0].strip()
            hit = reg_re.search(ins)
            if hit is None:
                continue
            off = '0x%x' % int(hit.group(1), 16)
            # 取逗号后的操作数：包含 off(%reg) 就是"目的操作数"= 写。
            parts = ins.split(None, 1)
            ops = parts[1] if len(parts) > 1 else ''
            if ',' in ops:
                dst = ops.rsplit(',', 1)[1].strip()
                is_write = bool(reg_re.search(dst))
            else:
                is_write = False
            rec = {'pc': '0x%06x' % addr, 'instr': ins,
                   'kind': 'write' if is_write else 'read'}
            if addr in SITE_NOTES:
                rec['what'] = SITE_NOTES[addr]
            out.setdefault(off, []).append(rec)
    return out


def build_consumers(sites):
    fields = []
    for off, what in STYLE_FIELDS:
        recs = sites.get(off, [])
        reads = [r for r in recs if r['kind'] == 'read']
        writes = [r for r in recs if r['kind'] == 'write']
        fields.append({
            'offset': off,
            'what': what,
            'reads': len(reads),
            'writes': len(writes),
            'consumed': len(reads) > 0,
            'sites': recs,
        })
    return fields


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    opt = ap.parse_args(argv)
    if not os.path.isfile(ASM):
        print('SKIP: 缺原版程序清单 %s' % ASM)
        return 0
    rows = load_rows(ASM)
    out = []
    checked = []
    for hpc, cid, name, expect in HANDLERS:
        for addr, want in expect:
            got = rows.get(addr)
            if got is None:
                print('FAIL: 0x%x 不存在（期望 %r）' % (addr, want))
                return 1
            if got != want:
                print('FAIL: 0x%x = %r（期望 %r）' % (addr, got, want))
                return 1
            checked.append({'pc': '0x%06x' % addr, 'instr': want})
        out.append({'id': cid, 'name': name, 'handler': '0x%06x' % hpc,
                    'rules': RULES[str(cid)]})

    result = {
        'note': '从 exe 静态分析抄出的文本类 handler 实参规则（A 类）；'
                '由 scripts/extract-exe-text-handlers.py 生成',
        'common': '层号 arg0 一律要求"是 int 且在 0..0x1F"，否则整条命令忽略；'
                  '其余分量逐分量 cmpb type==2 + 范围检查，不满足就跳过那一个分量'
                  '（保持原值，不是钳位）',
        'handlers': out,
        'instructions': checked,
        'style_fields': build_consumers(scan_style_fields()),
        'style_block_note': 'tw+0x590..0x5B7 是字符串样式块：绘制时 '
                            '0x43396F memcpy 0x28 字节到栈，存档时 0x433976 同样 '
                            'memcpy 0x28 字节写进流（ref/exe-text-window-save.json '
                            '的 style_block），所以"死字段"也会被存档带进带出',
        'textskip': {
            'handler': '0x43cdd0',
            'field': 'tw+0x5d7',
            'sites': TEXTSKIP_SITES,
            'semantics': 'TextSkip(mode 0..3) 选择"哪些输入位算跳过"：'
                         'mode&1 → 掩码 0x90、mode&2 → 掩码 0x60（按位或），'
                         '再拿 (engine+0x43C) 的输入按下位去 test；命中就置 '
                         'win+0x5D8=1（跳过中）。本引擎只存 skip_mode、**没有**'
                         '这个消费点（如实记录）。',
        },
    }
    text = json.dumps(result, ensure_ascii=False, indent=1,
                      sort_keys=True) + '\n'
    print('== 已校验 %d 条关键指令、%d 个 handler ==' % (len(checked), len(out)))
    for h in out:
        print('  %-12s id=%d handler %s' % (h['name'], h['id'], h['handler']))
    if opt.check:
        if not os.path.isfile(OUT_JSON):
            print('FAIL: %s 不存在' % OUT_JSON)
            return 1
        old = io.open(OUT_JSON, encoding='utf-8').read()
        if old != text:
            print('FAIL: %s 与提取结果不一致' % OUT_JSON)
            return 1
        print('OK: %s 与提取结果逐字节一致' % OUT_JSON)
        return 0
    io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n').write(text)
    print('written %s' % OUT_JSON)
    return 0


if __name__ == '__main__':
    sys.exit(main())
