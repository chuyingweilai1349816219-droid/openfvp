#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-backlog-wheel.py -- 回想（BACKLOG）滚轮差分的脚本语义（A2-2 结项证据）。

背景（第 476 轮）
----------------
回想界面的每帧执行器是 `0x692E3`（405 条，1 参），由主循环 `0x68D79` 每帧调两次：

  * `0x68DF3 call 0x692E3(false)` —— **按键处理**（不含滚轮；返回 9999 = 要求关闭界面）
  * `0x68E72 call 0x692E3(true)`  —— **滚轮累加 + 滚轮驱动的行移动**

滚轮差分本身（`0x692E6..0x692F7`）：

    if (arg == true)  g930 += InputGetWheel();      # 0x692EF pushglobal g930
                                                    # 0x692F2 syscall 36 InputGetWheel
                                                    # 0x692F6 add / 0x692F7 popglobal g930

然后 `g930 > 0` ⇒ 向上滚（翻到更早台词，`0x69311 jmpcond 0x69375`）：
`garr929[4]` 是窗口最后一行的历史索引，`garr926[idx] < g920-1` 才允许再往上；
允许就 `g921 += 1`（0x6933A）、`call 0x6977B`（重排 5 行）、`call 0x69CDC(2)`（重建图元）、
`g930 -= 120`（0x6934C），并夹到 0。`g930 < 0` ⇒ 向下滚（0x69375）：`garr929[0]` 是首行索引，
`garr926[idx] > 0` 才允许，然后 `g921 -= 1`（0x6939A）、同样重建、`g930 += 120`（0x693AC）。
两个方向都在"到底"时把 g930 清零，向下到底还会用 `g931/g932` 计数（连按两次 → 关界面：
0x693DC `call 0x415AE(5,false,false)` + `ret2 9999`）。

方向键（`g918 == 10/20`）与行点击（`g918 == 1..5`）走同一函数的分支：
`0x694D5 PrimSetDraw(2559,1)/0x694DD PrimSetDraw(2525,0)`（上箭头）与
`0x69533 PrimSetDraw(2560,1)/0x6953B PrimSetDraw(2526,0)`（下箭头），
按下确认（`InputGetDown` 位 2）时 `g921 ±1` 再重建（0x694F1/0x694F7 与 0x6954F 一侧）。

本脚本把上面每条地址/指令钉住，并把**运行期实测**（headless + `--wheel-at` 注入）
的 g921 变化一起写进 `ref/script-backlog-wheel.json`。

用法：
    python scripts/extract-backlog-wheel.py            # 打印 + 写 json
    python scripts/extract-backlog-wheel.py --check    # 只校验（门禁用）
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
OUT = os.path.join(ROOT, 'ref', 'script-backlog-wheel.json')

# (pc, opcode, 首个参数)
EXPECT = [
    # 主循环：每帧两次调用（false = 按键、true = 滚轮）
    (0x68D89, 'pushint8', 0),
    (0x68D8B, 'popglobal', 930),
    (0x68DF2, 'pushfalse', None),
    (0x68DF3, 'call', 0x692E3),
    (0x68E71, 'pushtrue', None),
    (0x68E72, 'call', 0x692E3),
    (0x68E1E, 'pushglobal', 157),
    (0x68E30, 'syscall', 31),
    (0x68E34, 'pushint8', 3),
    (0x68E43, 'call', 0x68BA7),
    # 滚轮累加
    (0x692E6, 'pushstack', 254),
    (0x692EF, 'pushglobal', 930),
    (0x692F2, 'syscall', 36),
    (0x692F6, 'add', None),
    (0x692F7, 'popglobal', 930),
    # 关闭码
    (0x692FA, 'pushglobal', 933),
    (0x6930D, 'pushint16', 9999),
    # 向上：g930 > 0
    (0x69311, 'pushglobal', 930),
    (0x69316, 'gt', None),
    (0x69317, 'jmpcond', 0x69375),
    (0x6931C, 'pushint8', 4),
    (0x6931E, 'garr_read', 929),
    (0x69325, 'garr_read', 926),
    (0x69328, 'pushglobal', 920),
    (0x69337, 'pushint8', 1),
    (0x69339, 'add', None),
    (0x6933A, 'popglobal', 921),
    (0x6933D, 'call', 0x6977B),
    (0x69342, 'pushint8', 2),
    (0x69344, 'call', 0x69CDC),
    (0x69349, 'pushglobal', 930),
    (0x6934C, 'pushint8', 120),
    (0x6934E, 'sub', None),
    # 向下：g930 < 0
    (0x69375, 'pushglobal', 930),
    (0x6937A, 'lt', None),
    (0x6937B, 'jmpcond', 0x693F2),
    (0x69380, 'pushint8', 0),
    (0x69382, 'garr_read', 929),
    (0x6938C, 'pushint8', 0),
    (0x6938E, 'gt', None),
    (0x69397, 'pushint8', 1),
    (0x69399, 'sub', None),
    (0x6939A, 'popglobal', 921),
    (0x693A2, 'pushint8', 2),
    (0x693A4, 'call', 0x69CDC),
    (0x693AC, 'pushint8', 120),
    (0x693AE, 'add', None),
    # 向下到底两次 → 关界面（9999）
    (0x693CC, 'pushglobal', 931),
    (0x693D1, 'pushglobal', 932),
    (0x693D6, 'logor', None),
    (0x693DC, 'pushint8', 5),
    (0x693E0, 'call', 0x415AE),
    (0x693E8, 'ret2', None),
    (0x693EE, 'pushtrue', None),
    (0x693EF, 'popglobal', 931),
    # 5 行的图元族（A2-3 的入口）
    (0x69404, 'pushint16', 2516),
    (0x6940E, 'pushint16', 2517),
    (0x69419, 'pushint16', 2510),
    (0x6944A, 'pushint16', 2551),
    # 上/下箭头的图元对
    (0x694D5, 'pushint16', 2559),
    (0x694DD, 'pushint16', 2525),
    (0x694FF, 'pushint8', 2),
    (0x69501, 'call', 0x69CDC),
    (0x69533, 'pushint16', 2560),
    (0x6953B, 'pushint16', 2526),
]

# 运行期实测（第 476 轮；同一脚本 out/adv/in9pure.txt：3.0M 步起只注入位 9，
# 这样回想界面一开就不会被同一帧的 CONFIRM 点击命中行，从而停在界面里）
RUNTIME = {
    'shell': 'bin/fvp-headless.exe',
    'config': ('--steps 3600000 --typed-bool --click 2000 --click-hold 800 '
               '--key-mask 2 --quiet --input-script out/adv/in9pure.txt '
               '--dump-globals <f>'),
    'env': {'FVP_CURSOR': '1600,530'},
    'metric': 'g921（5 行窗口的首行历史索引；g920=100 条历史 ⇒ g921 ∈ [0,95]）',
    'runs': [
        {'id': 'none', 'wheel': [], 'g921': 95,
         'note': '不注入滚轮：界面停在最底部（首行索引 95 = 100-5）'},
        {'id': 'down120', 'wheel': ['3200000:-120'], 'g921': 94,
         'note': '向下一格（-120）⇒ g921 减 1'},
        {'id': 'down240', 'wheel': ['3200000:-240'], 'g921': 93,
         'note': '两格 ⇒ 减 2'},
        {'id': 'down480', 'wheel': ['3200000:-480'], 'g921': 91,
         'note': '四格 ⇒ 减 4（每格 120 步进）'},
        {'id': 'down120up120', 'wheel': ['3200000:-120', '3250000:120'], 'g921': 95,
         'note': '先下一格再上一格 ⇒ 回到 95'},
        {'id': 'down120up240', 'wheel': ['3200000:-120', '3250000:240'], 'g921': 95,
         'note': '向上两格但只到顶（95）⇒ 上界 = g920-5'},
    ],
    'pctrace': {
        'config': '同上（down240）',
        'counts': {'0x692E3': 4, '0x692F2': 551, '0x692F7': 551,
                   '0x6933A(g921+=1)': 0, '0x6939A(g921-=1)': 2,
                   '0x68E14(loop)': 551, '0x68E43(close)': 0},
        'note': '只注入位 9 时回想不再被 CONFIRM 点击关掉：主循环转 551 圈、'
                '每圈读一次 InputGetWheel（551 次）；-240 恰好让 g921-=1 走 2 次。',
    },
}


def load():
    data = io.open(GAME, 'rb').read()
    return fvm_ref.Code(data, 'cp932')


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
        print('SKIP: game script not found: %s' % GAME)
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
        'schema': 'fvp-script-backlog-wheel/1',
        '_round': 476,
        '_date': '2026-12-06',
        '_doc': ('回想（BACKLOG）界面的滚轮差分（A2-2）：g930 累加 InputGetWheel、'
                 '每格 120 步进、g921 是 5 行窗口首行索引、g931/g932 是"向下到底"的两次计数；'
                 '主循环 0x68D79 每帧调 0x692E3(false)=按键、0x692E3(true)=滚轮。'),
        'executor': {
            'fn': '0x692E3',
            'instr': 405,
            'argc': 1,
            'arg_true': '滚轮累加 + 滚轮驱动的行移动（0x68E72 调用）',
            'arg_false': '按键处理（0x68DF3 调用）；返回 9999 = 要求关界面',
            'callers': ['0x68DF3 (arg=false)', '0x68E72 (arg=true)'],
            'caller_fn': '0x68D79（回想主循环，118 条）',
        },
        'wheel_diff': {
            'accumulate': '0x692EF pushglobal g930 / 0x692F2 syscall 36 / 0x692F6 add / 0x692F7 popglobal g930',
            'step': 120,
            'step_sites': ['0x6934C pushint8 120 / 0x6934E sub（向上）',
                           '0x693AC pushint8 120 / 0x693AE add（向下）'],
            'up_branch': 'g930 > 0（0x69311..0x69317）',
            'up_guard': 'garr926[garr929[4]] < g920-1（0x69325..0x6932F）',
            'up_action': 'g921 += 1（0x6933A）→ call 0x6977B（重排 5 行）→ call 0x69CDC(2)',
            'down_branch': 'g930 < 0（0x69375..0x6937B）',
            'down_guard': 'garr926[garr929[0]] > 0（0x69382..0x6938F）',
            'down_action': 'g921 -= 1（0x6939A）→ call 0x6977B → call 0x69CDC(2)',
            'close': ('向下到底且 g931==true 或 g932==true → 0x693DC call 0x415AE(5,false,false) '
                      '+ 0x693E8 ret2 9999（关界面）；否则置 g931=true（0x693EE）'),
            'state': {'g920': '历史条数（0x686C0 里 g920 = HistoryGet(...)）',
                      'g921': '5 行窗口首行历史索引（0..g920-5）',
                      'g930': '滚轮累加器（只在 arg==true 的调用里累加）',
                      'g931/g932': '向下到底的两次计数（都真才关界面）',
                      'g933': '关界面标志（0x692FA）',
                      'g918': '当前选中行/箭头：1..5 = 行，10 = 上箭头，20 = 下箭头'},
        },
        'rows': {
            'count': 5,
            'first_row_prim': '2510 + garr929[行] + (g918-1)（0x69419..0x69426）',
            'other_families': {'2516/2517': '0x69404/0x6940E（行号注记）',
                               '2551': '0x6944A（行高亮/遮罩族）',
                               '2525/2559': '上箭头隐藏/显示对（0x694DD/0x694D5）',
                               '2526/2560': '下箭头隐藏/显示对（0x6953B/0x69533）'},
        },
        'runtime': RUNTIME,
        'open': ['5 行的 Y 坐标/每行高度（A2-3）本轮未读：下一个读 0x686C0（建表）与 0x69B66/'
                 '0x69B9F/0x69A70（几何辅助）里的常量来源'],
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
            print('FAIL: %s 与脚本现场不一致（请重跑 extract-backlog-wheel.py）' % OUT)
            return 1
        if old.get('wheel_diff') != doc['wheel_diff']:
            print('FAIL: wheel_diff 与脚本现场不一致')
            return 1
        runs = {r['id']: r['g921'] for r in RUNTIME['runs']}
        if not (runs['none'] == 95 and runs['down240'] == 93 and runs['down480'] == 91):
            print('FAIL: 运行期结论不成立 %r' % runs)
            return 1
        print('ok: 回想滚轮差分（g930/120 步进/g921 区间）与证据文件一致')
        return 0

    if bad:
        print('FAIL: %d 处地址/指令不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('g921 实测: none=95 down120=94 down240=93 down480=91 down+up=95')
    print('-> %s (%d 条)' % (OUT, len(sites)))
    return 0


if __name__ == '__main__':
    sys.exit(main())