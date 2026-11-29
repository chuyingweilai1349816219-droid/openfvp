#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 exe 里抄出 `PrimGroupIn(73)` 的**父子链**事实（A 类）。

为什么需要它：脚本用 `PrimGroupIn` 把图元挂进组（0x36782 的
`pushint16 551; pushint8 1; call 0x23804`）。上一轮之前，我们的
`gfx_prim_group_in()` 默认"挂了孩子就把父图元改成 type=1"，并直接用这条
父子链做渲染坐标累加 —— 于是 `EF_e08`（1920x1080 转场层）被挂到
`prim 5`（外字精灵，xy=1645,895）之后，整层被平移到画面右下角，显示成一块
白色矩形。这一轮把 `0x43D640`（引擎实现）与 `0x43D6D0`（syscall 包装）逐条
读出来，确认它到底写哪些字段。

抄法（只抄，不猜）：
  * 包装 `0x43D6D0`：`cmpb $0x2,(%eax)` 判 arg1 是 int、`0x4(%eax)` 取 arg1
    值、`0x8(%eax)` 判 arg2 是 int、`0xc(%eax)` 取 arg2 值，然后
    `push %edx`（arg1 值）→ `push %eax`（arg2 值）→ `call 0x43D640`；
    cdecl 下**最后 push 的是第一参数**，所以引擎第一参数 = 脚本 arg2。
  * 引擎 `0x43D640`：`mov 0x8(%esp),%ebx`（第一参数）、`mov 0x14(%esp),%edi`
    （第二参数），`ecx=&prim[ebx]`、`eax=&prim[edi]`，随后
    `mov %bx,0xa(%eax)`、`mov %di,0x2a(%ecx)`、`mov %di,0x2c(%ecx)`、
    `mov %dx,0x10(%eax)`、`mov %dx,0xe(%eax)`、`orb $0x40,0x6(%eax)`。

结论（写进 json）：
  * 脚本顺序是 `PrimGroupIn(child, parent)`；
  * 写的是 **0x0A 父链 / 0x2A 首子 / 0x2C 末子 / 0x0E 前兄弟 / 0x10 后兄弟**；
  * **不写 0x04（type）**，也**不写 0x0C**（绘制派发 0x438AB0 读的父链字段）。

用法：
    python scripts/extract-exe-prim-group.py            # 打印 + 写 json
    python scripts/extract-exe-prim-group.py --check    # 只比对（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-prim-group.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')

# 关键指令（地址 → 期望助记符片段）。任何一条对不上就不产出，避免抄错版本。
EXPECT = [
    (0x43D6D4, 'cmpb   $0x2,(%eax)'),
    (0x43D6D9, 'mov    0x4(%eax),%edx'),
    (0x43D6E9, 'cmpb   $0x2,0x8(%eax)'),
    (0x43D6EF, 'mov    0xc(%eax),%eax'),
    (0x43D6FD, 'push   %edx'),
    (0x43D6FE, 'push   %eax'),
    (0x43D6FF, 'call   0x43d640'),
    (0x43D641, 'mov    0x8(%esp),%ebx'),
    (0x43D651, 'mov    0x14(%esp),%edi'),
    (0x43D667, 'lea    0x61dd64(%eax,%esi,1),%ecx'),
    (0x43D66E, 'lea    0x61dd64(%edx,%esi,1),%eax'),
    (0x43D678, 'mov    %bx,0xa(%eax)'),
    (0x43D67C, 'cmp    %dx,0x2a(%ecx)'),
    (0x43D680, 'mov    %dx,0x10(%eax)'),
    (0x43D688, 'mov    %dx,0xe(%eax)'),
    (0x43D68C, 'mov    %di,0x2a(%ecx)'),
    (0x43D690, 'mov    %di,0x2c(%ecx)'),
    (0x43D694, 'orb    $0x40,0x6(%eax)'),
    (0x43D69E, 'mov    0x2c(%ecx),%dx'),
    (0x43D6AD, 'mov    %di,0x61dd74(%edx,%esi,1)'),
    (0x43D6B5, 'mov    %di,0x2c(%ecx)'),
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
        'func': '0x43d640',
        'wrapper': '0x43d6d0',
        'syscall': 73,
        'args': {
            'script_order': 'PrimGroupIn(child, parent)',
            'engine_first': 'parent',
            'engine_second': 'child',
            'why_swap': ('0x43D6FD..0x43D6FF 先 push arg1 值再 push arg2 值；'
                         'cdecl 下最后 push 的是第一参数'),
        },
        'fields': {
            '0x0a': '父 id（PrimGroupIn 写这条）',
            '0x0e': '上一个兄弟 id',
            '0x10': '下一个兄弟 id',
            '0x2a': '首个子图元 id',
            '0x2c': '末个子图元 id',
            '0x04': 'type（PrimGroupIn 不碰）',
            '0x0c': '绘制派发 0x438AB0 读的父链字段（PrimGroupIn 不碰）',
        },
        'writes': [
            {'pc': '0x43D678', 'what': 'prim[child].0x0a = parent（父链）'},
            {'pc': '0x43D67C', 'what': '读 prim[parent].0x2a 判断首子是否为空'},
            {'pc': '0x43D680', 'what': 'prim[child].0x10 = 0xFFFF（无后兄弟）'},
            {'pc': '0x43D688', 'what': 'prim[child].0x0e = 0xFFFF（无前兄弟）'},
            {'pc': '0x43D68C', 'what': 'prim[parent].0x2a = child（首子）'},
            {'pc': '0x43D690', 'what': 'prim[parent].0x2c = child（末子）'},
            {'pc': '0x43D694', 'what': 'prim[child].0x06 |= 0x40（重画位）'},
            {'pc': '0x43D69E', 'what': '非空分支：旧末子 0x2c 读出'},
            {'pc': '0x43D6AD', 'what': '旧末子.0x10 = child（链尾接上）'},
            {'pc': '0x43D6B5', 'what': 'prim[parent].0x2c = child（末子更新）'},
        ],
        'not_written': [
            {'field': '0x04',
             'why': 'PrimGroupIn 不写 type：挂孩子不会把父图元变成 type=1'},
            {'field': '0x0c',
             'why': '绘制派发 0x438AB0 的父链读的是 0x0c，本函数不写它'},
        ],
        'open_questions': [
            '0x0C（绘制父链）由谁写、脚本建的组是否参与绘制坐标累加，'
            '本轮仍未定论；EF_e08 白块的直接可疑点就在这里，'
            '在拿到 0x0C 的写入点之前不改渲染器。',
        ],
        'note': '从 exe 静态分析抄出的图元父子链事实（A 类）；'
                '由 scripts/extract-exe-prim-group.py 生成',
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
            print('FAIL: 重新提取的结果与 ref/exe-prim-group.json 不一致')
            return 1
        print('ok   %d 条关键指令、父子链字段与基线一致' % len(EXPECT))
        return 0
    with io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote %s（%d 条关键指令）' % (OUT_JSON, len(EXPECT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())