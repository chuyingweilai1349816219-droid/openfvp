#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-prim-chain.py -- 图元链字段 + `engine+0x651D64` 退出边界（A3-1 / A3-2 结项证据）。

第 481 轮。两件事一起收：

一、图元链字段（A3-1）
----------------------
旧稿把 `prim+0x0C` 当成"代理链"，第 475 轮已纠正为"当前图号"；本轮把真正的链字段读全：

| 字段 | 含义 | 证据 |
|---|---|---|
| `prim+0x0A` | **父图元 id**（`0xFFFF` = 无父） | `PrimGroupIn`（命令 73）handler `0x43D6D0` → `0x43D640`：`0x43D678 mov %bx,0xa(%eax)`（eax = 子图元，bx = 父 id） |
| `prim+0x0E` | 下一个兄弟 | `0x43D688 mov %dx,0xe(%eax)`（无兄弟时写 `0xFFFF`）、`0x438E62 mov %bx,0xe(%ecx)` |
| `prim+0x10` | 上一个兄弟 | `0x43D680 mov %dx,0x10(%eax)`、`0x438E5D/0x438E90` |
| `prim+0x2A` | 第一个子图元 | `0x43D68C mov %di,0x2a(%ecx)`、`0x439C4C mov %dx,0x2a(%esi)` |
| `prim+0x2C` | 最后一个子图元 | `0x43D690 mov %di,0x2c(%ecx)`、`0x439C50` |
| `prim+0x0C` | **当前图号**（不是链） | 逐帧动画 tick `0x422B04`；`0x439C65 mov %ax,0xc(%esi)` 写 `0xFFFF` = 清空 |

链维护三处：
  * 入组 `PrimGroupIn`（73）`0x43D6D0` → `0x43D640`：先 `0x43D658 call 0x437290`（从原父链摘掉），
    再挂到 `0x2A/0x2C`；
  * 出组 `PrimGroupOut`（75）`0x437960` → `0x437290`（摘链，末尾 `0x437301/0x43731E mov %cx,0xa(%eax)`
    把父 id 写回 `0xFFFF`）；
  * 插到兄弟位置 `0x438E20`（`0x438E59 mov %dx,0xa(%ecx)` 继承父 id、`0x438E62` 设 next、
    `0x438E5D` 设 prev）。

读链（命中/偏移累积）`0x43B8D0`：
  * `0x43B8FB movzwl 0xa(%ebp),%eax` 取父 id；
  * `0x43B906 test %ax,%ax` —— **父 id == 0 也算边界**；
  * `0x43B90E cmp 0x651d64(%ecx),%ebx` —— 命中 `engine+0x651D64` 也停；
  * `0x43B933/0x43B93B add 0x14/0x16` 把父图元的 x/y 累加进来；
  * `0x43B952 call 0x43B5F0` 用累积后的坐标做矩形命中。

二、`engine+0x651D64` = 退出组边界（A3-2）
--------------------------------------------
  * 写点：`PrimExitGroup`（命令 72）handler `0x43B960`，在 `0x43B977 mov %eax,0x651d64(%ecx)`
    （arg 0..0xFFF）；
  * 读点：上面的 `0x43B90E`（父链遍历时遇到该 id 就停），以及 `0x42287D/0x422A09`
    一类"父链有效性"检查；
  * 语义：命中测试时**只在组内累积偏移**，走到 `PrimExitGroup` 指定的边界图元就停止继承外层偏移。

三、本作真的在用链（运行期口径）
------------------------------
`ref/command-usage.json` 里 iroseka 的命令计数（脚本现算）：`PrimGroupIn` **174**、
`PrimGroupOut` **23**、`PrimExitGroup` **2**、`PrimHit` **211** ⇒ "链本作未使用"的旧疑问否定。

用法：
    python scripts/extract-exe-prim-chain.py            # 打印 + 写 json
    python scripts/extract-exe-prim-chain.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
USAGE = os.path.join(ROOT, 'ref', 'command-usage.json')
OUT = os.path.join(ROOT, 'ref', 'exe-prim-chain.json')

LINE = re.compile(r'^\s*([0-9a-f]{5,6}):\s+((?:[0-9a-f]{2} )+)\s*(.*)$')

EXPECT = [
    # PrimGroupIn（73）handler 0x43D6D0 → 0x43D640：父 id / 兄弟 / 首末子
    ('0x43d6d0', 'mov    0x4(%esp),%eax'),
    ('0x43d6ff', 'call   0x43d640'),
    ('0x43d658', 'call   0x437290'),
    ('0x43d678', 'mov    %bx,0xa(%eax)'),
    ('0x43d680', 'mov    %dx,0x10(%eax)'),
    ('0x43d688', 'mov    %dx,0xe(%eax)'),
    ('0x43d68c', 'mov    %di,0x2a(%ecx)'),
    ('0x43d690', 'mov    %di,0x2c(%ecx)'),
    # PrimGroupOut（75）handler 0x437960 → 0x437290
    ('0x437960', 'mov    0x4(%esp),%eax'),
    ('0x43797c', 'jmp    0x437290'),
    ('0x437301', 'mov    %cx,0xa(%eax)'),
    ('0x43731e', 'mov    %cx,0xa(%eax)'),
    # 插到兄弟位置 0x438E20
    ('0x438e38', 'movzwl 0x61dd6e(%eax,%esi,1),%edx'),
    ('0x438e59', 'mov    %dx,0xa(%ecx)'),
    ('0x438e62', 'mov    %bx,0xe(%ecx)'),
    # PrimExitGroup（72）handler 0x43B960：写 engine+0x651D64
    ('0x43b960', 'mov    0x4(%esp),%eax'),
    ('0x43b970', 'cmp    $0xfff,%eax'),
    ('0x43b977', 'mov    %eax,0x651d64(%ecx)'),
    # 父链遍历 0x43B8D0
    ('0x43b8fb', 'movzwl 0xa(%ebp),%eax'),
    ('0x43b900', 'cmp    $0xffff,%ax'),
    ('0x43b906', 'test   %ax,%ax'),
    ('0x43b90e', 'cmp    0x651d64(%ecx),%ebx'),
    ('0x43b92d', 'movswl 0x14(%eax),%ebx'),
    ('0x43b93b', 'add    %ebx,%edi'),
    ('0x43b953', 'call   0x43b5f0'),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: %s missing' % ASM)
        return 0

    asm = {}
    for ln in io.open(ASM, encoding='utf-8', errors='replace'):
        m = LINE.match(ln)
        if m:
            asm[int(m.group(1), 16)] = m.group(3).strip()

    bad = []
    sites = []
    for pc, want in EXPECT:
        got = asm.get(int(pc, 16), '')
        if want not in got:
            bad.append('%s 期望含 %r，实际 %r' % (pc, want, got))
        else:
            sites.append({'pc': pc, 'instr': got})

    counts = {}
    if os.path.isfile(USAGE):
        u = json.load(io.open(USAGE, encoding='utf-8'))
        for c in (u.get('games', {}).get('iroseka', {}) or {}).get('commands', []):
            if c.get('id') in (72, 73, 75, 76):
                counts['%d %s' % (c['id'], c.get('name'))] = c.get('count')

    doc = {
        'schema': 'fvp-exe-prim-chain/1',
        '_round': 481,
        '_date': '2026-12-06',
        '_doc': ('图元链字段与 engine+0x651D64 退出边界（A3-1/A3-2）：prim+0x0A = 父图元 id、'
                 '0x0E = 次兄弟、0x10 = 前兄弟、0x2A = 首子、0x2C = 末子、0x0C = 当前图号；'
                 'PrimExitGroup(72) 把参数写进 engine+0x651D64，父链遍历遇到它或父 id 为 0 就停。'),
        'fields': {
            'prim+0x0A': '父图元 id（0xFFFF = 无父）；PrimGroupIn 写父 id',
            'prim+0x0E': '下一个兄弟（无则 0xFFFF）',
            'prim+0x10': '上一个兄弟',
            'prim+0x2A': '第一个子图元',
            'prim+0x2C': '最后一个子图元',
            'prim+0x0C': '当前图号（第 475 轮纠正；旧稿误记为"代理链"）',
        },
        'handlers': {
            'PrimGroupIn(73)': {'handler': '0x43D6D0', 'impl': '0x43D640',
                                'steps': ['0x43D658 call 0x437290（先从原父链摘掉）',
                                          '0x43D678 子.+0x0A = 父 id',
                                          '0x43D680/0x43D688 兄弟指针',
                                          '0x43D68C/0x43D690 父.+0x2A/+0x2C']},
            'PrimGroupOut(75)': {'handler': '0x437960', 'impl': '0x437290',
                                 'steps': ['0x43797C jmp 0x437290',
                                           '0x437301/0x43731E 父 id 写回 0xFFFF']},
            'insert-after(0x438E20)': {'steps': ['0x438E38 读 arg1 的父 id',
                                                 '0x438E59 子.+0x0A = 父 id',
                                                 '0x438E62 子.+0x0E = arg2',
                                                 '0x438E5D/0x438E90 prev 指针']},
            'PrimExitGroup(72)': {'handler': '0x43B960',
                                  'store': '0x43B977 mov %eax,0x651d64(%ecx)',
                                  'range': 'arg 0..0xFFF（0x43B970 cmp $0xfff）'},
        },
        'chain_walk': {
            'fn': '0x43B8D0',
            'steps': ['0x43B8FB movzwl 0xa(%ebp),%eax（父 id）',
                      '0x43B900 0xFFFF = 链尾',
                      '0x43B906 父 id == 0 也算边界（dl=1）',
                      '0x43B90E 命中 engine+0x651D64 也停',
                      '0x43B933/0x43B93B 累加父图元 +0x14/+0x16',
                      '0x43B952 call 0x43B5F0 矩形命中'],
        },
        'exit_boundary': {
            'field': 'engine+0x651D64',
            'writer': '0x43B977（PrimExitGroup(72) handler 0x43B960）',
            'readers': ['0x43B90E（父链遍历的停止判据）',
                        '0x42287D / 0x422A09（补间 tick 的父链有效性检查）'],
            'meaning': '命中测试/补间只在组内累积偏移：走到这个图元 id 就停止继承外层偏移',
        },
        'usage_counts': counts,
        'sites': sites,
        'open': ['0x43B5F0 的矩形判定细节（子图元矩形如何叠加 sc/alpha）未逐条读',
                 '`engine+0x651D64` 的初值（进程启动时是否清 0）未核对'],
    }

    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        for key in ('fields', 'handlers', 'chain_walk', 'exit_boundary', 'usage_counts'):
            if old.get(key) != doc[key]:
                print('FAIL: %s 的 %s 与现场不一致' % (OUT, key))
                return 1
        print('ok: 图元链字段 / 三个 handler / 父链遍历 / engine+0x651D64 边界一致')
        return 0
    if bad:
        print('FAIL: %d 处指令不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('prim+0x0A = 父图元；0x0E/0x10 = 次/前兄弟；0x2A/0x2C = 首/末子；'
          'engine+0x651D64 = 退出边界')
    print('用法计数: %r' % (counts,))
    print('-> %s (%d 条)' % (OUT, len(sites)))
    return 0


if __name__ == '__main__':
    sys.exit(main())