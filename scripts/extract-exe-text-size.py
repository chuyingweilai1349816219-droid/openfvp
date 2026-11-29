#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 exe 里抄出 `TextSize(126)` 的字段落点与"笔位怎么前进"（A 类）。

为什么需要它：正文的观感之争卡在"`TextSize(layer, 39, 19)` 里 39 到底是
格宽还是步进"。上一轮按"格宽当步进"改了渲染，字距变成两倍、观感更差，已撤回；
这一轮把 exe 读清楚，避免再靠猜。

抄法（只抄，不猜）：
  * handler `0x43CD60`：arg2 必须在 0xC..0x40，调 `0x424820`；arg3 必须在
    0x8..0x20，调 `0x424870`；
  * `0x424820` → `mov %al,0x592(%ecx)`（**宽**）；
    `0x424870` → `mov %al,0x594(%ecx)`（**高**）；
  * `0x430F6E` / `0x430F75`：TextBuff 初始化把 `0x592` 置 0x10（16）、
    `0x594` 置 0x0C（12）；
  * 笔位前进在 `0x433029..0x433048`：
      eax = edi − [esp+0x18]; cltd; sub edx; sar 1; eax += 0x5E8; → 0x5E8
    也就是 `pen += (edi − 某项) / 2`，**用的是字形度量（edi），不是 0x592/0x594**。

结论：39 是格宽（w），19 是格高（h）；引擎不拿格宽当固定步进，笔位按字形度量
前进 —— 正是我们现在的自然 advance。上一轮的实验因此撤回得对。

用法：
    python scripts/extract-exe-text-size.py            # 打印 + 写 json
    python scripts/extract-exe-text-size.py --check    # 只比对（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-text-size.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')

EXPECT = [
    (0x43CD8A, 'mov    0xc(%esi),%eax'),
    (0x43CD8D, 'cmp    $0xc,%eax'),
    (0x43CD92, 'cmp    $0x40,%eax'),
    (0x43CD9C, 'call   0x424820'),
    (0x43CDA7, 'mov    0x14(%esi),%eax'),
    (0x43CDAA, 'cmp    $0x8,%eax'),
    (0x43CDAF, 'cmp    $0x20,%eax'),
    (0x424824, 'mov    %al,0x592(%ecx)'),
    (0x424874, 'mov    %al,0x594(%ecx)'),
    (0x430F6E, 'movb   $0x10,0x592(%esi)'),
    (0x430F75, 'movb   $0xc,0x594(%esi)'),
    (0x433029, 'movzwl 0x5e8(%esi),%ecx'),
    (0x433037, 'mov    %edi,%eax'),
    (0x433044, 'sar    $1,%eax'),
    (0x433048, 'mov    %ax,0x5e8(%esi)'),
]


def load_asm(path):
    if not os.path.isfile(path):
        raise SystemExit('missing %s（work/ 不入库，先反汇编原版程序）' % path)
    ins = {}
    with io.open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = LINE_RE.match(line.rstrip('\n'))
            if not m:
                continue
            ins[int(m.group(1), 16)] = m.group(3).strip()
    return ins


def build(ins):
    for addr, want in EXPECT:
        got = ins.get(addr)
        if got is None:
            raise SystemExit('缺少指令 0x%x（期望 %r）' % (addr, want))
        if want not in got:
            raise SystemExit('0x%x 指令不符：期望 %r，实际 %r'
                             % (addr, want, got))
    payload = {
        'func': '0x43cd60',
        'args': {
            'layer': 'arg1 int 0..0x1F，取 engine+0x98+layer*4 的窗口',
            'w': 'arg2 int 0xC..0x40（12..64）→ 0x424820 → tw+0x592',
            'h': 'arg3 int 0x8..0x20（8..32）→ 0x424870 → tw+0x594',
        },
        'setters': {
            '0x424820': 'tw+0x592 = 宽',
            '0x424870': 'tw+0x594 = 高',
        },
        'defaults': {'0x592': 16, '0x594': 12,
                     'where': '0x430F6E / 0x430F75（TextBuff 初始化）'},
        'pen_advance': {
            'site': '0x433029..0x433048',
            'formula': 'pen(0x5E8) += (edi - [esp+0x18]) / 2',
            'note': ('edi 是字形度量；**没有**用 0x592（格宽）当固定步进'),
        },
        'conclusion': ('39 = 格宽、19 = 格高；笔位按字形度量前进，'
                       '所以自然 advance 是对的，"格宽当步进"没有 exe 依据。'),
        'note': '从 exe 静态分析抄出的 TextSize 字段/笔位事实（A 类）；'
                '由 scripts/extract-exe-text-size.py 生成',
    }
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只比对基线，不写文件')
    args = ap.parse_args()

    ins = load_asm(ASM)
    payload = build(ins)
    text = json.dumps(payload, ensure_ascii=False, indent=1) + '\n'
    if args.check:
        if not os.path.isfile(OUT_JSON):
            print('FAIL: 缺基线 %s' % OUT_JSON)
            return 1
        old = io.open(OUT_JSON, encoding='utf-8').read()
        if old != text:
            print('FAIL: 重新提取的结果与 ref/exe-text-size.json 不一致')
            return 1
        print('ok   %d 条关键指令、字段与笔位公式一致' % len(EXPECT))
        return 0
    with io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote %s（%d 条关键指令）' % (OUT_JSON, len(EXPECT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())