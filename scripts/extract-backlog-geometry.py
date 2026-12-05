#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-backlog-geometry.py -- 回想（BACKLOG）5 行的几何来源（A2-3 结项证据）。

第 477 轮。回想界面共 5 行，每行 = 一个组 `2530+slot` 里挂三件：

| 件 | 图元 | 脚本命令 | 运行时 dump（`ref/backlog-prims.txt`） |
|---|---|---|---|
| 行底图 | `2516..2520` | `0x69B9F(prim, 2516, row1)`（`0x686C0` 里 5 次） | `type=4 graph=2516 parent=2502` |
| 行文字 | `2539..2543` | `0x699A0(prim, 20+slot, 582, 40)`（`0x68A10..`） | `type=5 tw=20..24 xy=582,40 parent=2530..2534` |
| 人名板 | `2551..2555` | `0x69A3E(prim, 2507, 26+slot, 100, 20)`（`0x68A88..`） | `type=4 graph=2507 xy=100,20 wh=200x200 draw=0` |

**Y 坐标表**：`garr924[i] = 210 × (4 − i)`（i = 0..4），写点
`0x686A1 pushint16 210` / `0x686A3 pushint16 210`… 具体算式在 `0x68697..0x686AF`
（`mov 5-1-slot0` 再乘 210），由 `0x685E4(false)` 在界面搭建时（`0x686C4`）填表。
⇒ **行距 210 px**；`0x69B9F` 里 `PrimSetXY(prim, 0, garr924[row-1])`（`0x69BB3..0x69BBF`）
把行底图摆到 `210×(5−row)`。

**Y 的应用对象是组**：`0x69919`（"按表刷新 5 个图元"）对 slot 0..4 做
`if (garr925[slot] != false) { PrimSetDraw(2530+slot, 1); PrimSetXY(2530+slot, 0, garr925[slot]) }
else PrimSetDraw(2530+slot, 0)`（`0x6992A..0x6995E`）；`garr925[slot] = garr924[slot]` 在
`0x6977B`（按选中行重排 5 槽表）的 `0x6982C..0x69833` 写入。

用法：
    python scripts/extract-backlog-geometry.py            # 打印 + 写 json
    python scripts/extract-backlog-geometry.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD', 'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-backlog-geometry.json')

EXPECT = [
    # 行距 210：garr924[i] = 210*(4-i)
    (0x68695, 'copystack', 0),
    (0x6869B, 'ge', None),
    (0x686A3, 'pushint16', 210),
    (0x686AF, 'garr_write', 924),
    # 行底图 2516..2520：PrimSetXY(prim, 0, garr924[row])
    (0x689CF, 'pushint16', 2520),
    (0x689D6, 'garr_read', 924),
    (0x689E3, 'garr_read', 924),
    (0x689F0, 'garr_read', 924),
    (0x689FD, 'garr_read', 924),
    (0x68A0A, 'garr_read', 924),
    # 0x69B9F：PrimSetXY(prim, 0, garr924[row-1])
    (0x69BB3, 'pushstack', 252),
    (0x69BB7, 'pushstack', 254),
    (0x69BBC, 'garr_read', 924),
    (0x69BBF, 'syscall', 90),
    # 行文字：0x699A0(prim, 20+slot, 582, 40)
    (0x68A10, 'pushint16', 2539),
    (0x68A13, 'pushint8', 20),
    (0x68A15, 'pushint16', 582),
    (0x68A18, 'pushint8', 40),
    (0x68A1A, 'call', 0x699A0),
    (0x68A4C, 'pushint16', 2543),
    (0x68A4F, 'pushint8', 24),
    # 人名板：0x69A3E(prim, 2507, 26+slot, 100, 20)
    (0x68A88, 'pushint16', 2551),
    (0x68A8B, 'pushint16', 2507),
    (0x68A8E, 'pushint8', 26),
    (0x68A90, 'pushint8', 100),
    (0x68A92, 'pushint8', 20),
    (0x68A94, 'call', 0x69A3E),
    (0x68ACC, 'pushint16', 2555),
    (0x68AD2, 'pushint8', 30),
    # 组 2530..2534 的 Y 应用（0x69919）
    (0x6992A, 'pushstack', 0),
    (0x6992C, 'garr_read', 925),
    (0x69936, 'pushint16', 2530),
    (0x6993C, 'pushint8', 1),
    (0x6993E, 'syscall', 79),
    (0x69947, 'pushint8', 0),
    (0x6994B, 'garr_read', 925),
    (0x6994E, 'syscall', 90),
    (0x69956, 'pushint16', 2530),
    (0x6995E, 'syscall', 79),
    # garr925[slot] = garr924[slot]（0x6977B）
    (0x6982C, 'pushstack', 0),
    (0x6982E, 'pushstack', 2),
    (0x69830, 'garr_read', 924),
    (0x69833, 'garr_write', 925),
    # 5 槽表：garr925..929 全清（0x685E4）
    (0x685F5, 'pushstack', 0),
    (0x685F8, 'garr_write', 925),
    (0x68618, 'garr_write', 926),
    (0x68638, 'garr_write', 927),
    (0x68658, 'garr_write', 928),
    (0x68678, 'garr_write', 929),
]

# 运行期 dump（第 477 轮，out/adv/prims_backlog.txt：3.4M 步、只注入位 9 打开回想）
RUNTIME = {
    'shell': 'bin/fvp-headless.exe',
    'config': ('--steps 3400000 --typed-bool --exe-cmp --click 2000 --click-hold 800 '
               '--key-mask 2 --quiet --input-script out/adv/in9pure.txt '
               '--render-every 3380000 --dump-prims out/adv/prims_backlog_exe.txt'),
    'rows': [
        {'prim': '2516..2520', 'kind': 'row background (graph bl_sheet)',
         'dump': 'type=4 graph=2516 parent=2502；y = 840,630,420,210,0（2516..2520）'},
        {'prim': '2539..2543', 'kind': 'row text（PrimSetText 582,40，层 20..24）',
         'dump': 'type=5 tw=20..24 xy=582,40 parent=2530..2534 draw=1'},
        {'prim': '2551..2555', 'kind': 'name plate（graph 2507，100,20）',
         'dump': 'type=4 graph=2507 xy=100,20 wh=200x200 draw=1'},
        {'prim': '2530..2534', 'kind': 'row groups（Y = garr925[slot]）',
         'dump': 'type=1 xy=(0,840)(0,630)(0,420)(0,210)(0,0) ⇒ 行距 210'},
    ],
    'conclusion': ('5 行 = 5 个组（2530..2534），每组挂行底图 2516+slot、行文字 2539+slot、'
                   '人名板 2551+slot；Y 表 garr924[i]=210×(4-i) ⇒ 行距 210 px；'
                   '运行期（--exe-cmp）组 y = 840/630/420/210/0，与公式逐值一致。'),
    'polarity_finding': {
        'what': ('默认（legacy）比较极性下这 5 行会全叠在 y=0：填表循环的退出判据是 '
                 '0x6869B 的 0x25 比较（exe 语义 = a>=b），legacy 口径算 a<=b ⇒ '
                 '`4 >= 0` 被判假、循环一次都不跑（pctrace：0x686AF=0）。'),
        'evidence': ['0x68699 pushint8 0 / 0x6869B op 0x25 / 0x6869C jmpcond 0x686BE',
                     '加 --exe-cmp 后 pctrace 0x686AF 正常执行、组 y 变成 840..0'],
        'implication': '--exe-cmp 才是忠实口径；默认口径的这个偏差是已知的外壳/回归口径差异。',
    },
}


def load():
    return fvm_ref.Code(io.open(GAME, 'rb').read(), 'cp932')


def render(code, pc):
    op, name, args = code.instr[pc]
    parts = [name]
    for a in args:
        if isinstance(a, str):
            parts.append(repr(a))
        elif a is None:
            parts.append('null')
        else:
            parts.append(hex(a) if name in ('call', 'jmp', 'jmpcond') else str(a))
    return ' '.join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(GAME):
        print('SKIP: game script not found')
        return 0
    code = load()
    bad = []
    sites = []
    for pc, name, arg in EXPECT:
        got = code.instr.get(pc)
        ok = got is not None and got[1] == name
        if ok and arg is not None:
            ok = len(got[2]) > 0 and got[2][0] == arg
        if not ok:
            bad.append('0x%05X 期望 %s %r，实际 %r' % (pc, name, arg, got))
        else:
            sites.append({'pc': '0x%05X' % pc, 'instr': render(code, pc)})

    doc = {
        'schema': 'fvp-script-backlog-geometry/1',
        '_round': 477,
        '_date': '2026-12-06',
        '_doc': ('回想 5 行的几何来源（A2-3）：每行一个组 2530+slot，组内挂行底图 '
                 '2516+slot（graph bl_sheet）、行文字 2539+slot（type=5，层 20..24，'
                 '位置固定 582,40）、人名板 2551+slot（graph 2507，固定 100,20）；'
                 'Y 表 garr924[i] = 210×(4-i)（行距 210 px），经 garr925 应用到组上。'),
        'row_pitch_px': 210,
        'y_table': {
            'garr': 924,
            'formula': 'garr924[i] = 210 * (4 - i), i = 0..4',
            'fill_sites': ['0x6869B ge（循环 4..0）', '0x686A3 pushint16 210',
                           '0x686AF garr_write 924'],
            'filled_from': '0x685E4(false)（0x686C4 调用，界面搭建时）',
            'applied_to_row_bg': '0x69B9F：0x69BB3..0x69BBF PrimSetXY(prim, 0, garr924[row-1])',
            'applied_to_group': '0x69919：0x6992A..0x6994E PrimSetXY(2530+slot, 0, garr925[slot])',
            'y_to_group_copy': '0x6977B：0x6982C..0x69833 garr925[slot] = garr924[slot]',
        },
        'rows': {
            'count': 5,
            'groups': '2530..2534（parent 2503 → 2504 → 767）',
            'row_bg': {'prims': '2516..2520', 'graph': 'bl_sheet（2516）',
                       'setup': '0x69B9F(prim, 2516, row1) ×5 @0x6898E..0x689CA'},
            'row_text': {'prims': '2539..2543', 'type': 5, 'layers': '20..24',
                         'xy': [582, 40], 'setup': '0x699A0(prim, 20+slot, 582, 40) @0x68A10..0x68A56'},
            'name_plate': {'prims': '2551..2555', 'graph': '2507', 'xy': [100, 20],
                           'wh': [200, 200],
                           'setup': '0x69A3E(prim, 2507, 26+slot, 100, 20) @0x68A88..0x68AD8'},
            'arrow_up': {'prims': {'show': 2559, 'hide': 2525}, 'g918': 10},
            'arrow_down': {'prims': {'show': 2560, 'hide': 2526}, 'g918': 20},
        },
        'tables': {
            'garr924': '行 Y 表（210×(4-i)）',
            'garr925': '每槽当前 Y（= garr924[slot]，0x6977B 写）',
            'garr926': '每槽历史索引（0x69C2E/0x6977B 写）',
            'garr927': '每槽台词文本（0x69C2E/0x69BDC 写）',
            'garr928': '每槽人名（0x69C2E/0x69BDC 写）',
            'garr929': '槽 → 历史索引的稳定映射（0x69C2E 写）',
        },
        'runtime': RUNTIME,
        'open': ['0x69CDC（鼠标 Y → 行号 + 滑块 Y）的 arg 1/0/2 分支细节',
                 'legacy 口径下 0x25/0x27 极性与 exe 相反带来的其它偏差（本处已量化）'],
        'sites': sites,
    }
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if json.dumps(old.get('sites'), sort_keys=True, ensure_ascii=False) != \
                json.dumps(doc['sites'], sort_keys=True, ensure_ascii=False):
            print('FAIL: %s 与脚本现场不一致' % OUT)
            return 1
        if old.get('row_pitch_px') != 210 or old.get('y_table') != doc['y_table']:
            print('FAIL: 行距/Y 表与脚本现场不一致')
            return 1
        print('ok: 回想 5 行几何（行距 210 / 行底图 / 行文字 582,40 / 人名板 100,20）一致')
        return 0
    if bad:
        print('FAIL: %d 处地址/指令不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('行距 210px；行底图 2516..2520、行文字 2539..2543(582,40)、人名板 2551..2555(100,20)')
    print('-> %s (%d 条)' % (OUT, len(sites)))
    return 0


if __name__ == '__main__':
    sys.exit(main())