#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-script-g81.py -- `g81` 的语义与写点（A3-3 结项证据）。

第 480 轮。`g81` 只有两个写点、三个读点，语义是"**系统菜单确认框打开中**"的锁：

写点
----
* `0x578D0 popglobal g81`（置真）：在 `0x577C8` 的 **arg1 == 3** 分支里
  （`0x578B5 pushstack 254 / 0x578B7 pushint8 3 / 0x578B9 eq / 0x578BA jmpcond 0x578E0`）：
  `0x578BF pushglobal g81 / 0x578C2 pushtrue / 0x578C3 eq / 0x578C4 jmpcond 0x578CF`
  —— **g81 已经为真就直接 `ret`（防重入）**；否则 `0x578CF pushtrue / 0x578D0 popglobal g81`
  置真，接着 `0x578D3..0x578D6 call 0x24093(1,false)`（暂停）、`0x578DB pushint8 3 /
  0x578DD syscall 17 ExitMode(3)`，再走公共体（`0x578E0 InputFlash`、`0x578E3 g156 = true`、
  `0x578E9 call 0x57383(3)` 装配确认框、`0x578F9..0x57932` 五个 `MotionAlpha` 淡入
  prim 93/137/94/95/97）。
* `0x57F54 popglobal g81`（清）：确认框关闭时（紧接 `0x57F4F pushfalse / 0x57F50 g156 = false`
  之后），随后 `0x57F57..` 逐个恢复 prim 93/137/94/95/96…

读点
----
* `0x578BF`（`0x577C8` 自己）：防重入（见上）。
* `0x5974C`（标题菜单循环 `0x59087`）：`g81 == true` 时 `0x59756 jmp 0x5973B` **回环跳过取输入**
  —— 确认框开着的时候标题循环不读输入（这就是旧的"可以取输入了"闸门）。
* `0x5C0E6`（第二循环线程 `0x5C079` 的退出判定）：`g81 != true` 是退出条件之一
  （`0x5C0E6 pushglobal g81 / 0x5C0E9 pushtrue / 0x5C0EA neq / 0x5C0EB logand`）。

动作分发
--------
`0x577C8(arg1 1..7)` 开头按 arg1 逐个比对，每个动作一个忙标志 `g1593..g1599`；
arg1 == 3 用 `g1595`。注意判据是"忙标志 == true 才进 body，否则 `ret2 1`"，
调用方（`docs` 里第 118 轮的结论）拿到 1 才去执行动作（exit → `0x23D43`）。

用法：
    python scripts/extract-script-g81.py            # 打印 + 写 json
    python scripts/extract-script-g81.py --check    # 只校验（门禁用）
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
OUT = os.path.join(ROOT, 'ref', 'script-g81.json')

# (pc, opcode, 首个参数)
EXPECT = [
    # arg1 == 3 分支：g81 防重入 + 置真
    (0x578B5, 'pushstack', 254),
    (0x578B7, 'pushint8', 3),
    (0x578B9, 'eq', None),
    (0x578BA, 'jmpcond', 0x578E0),
    (0x578BF, 'pushglobal', 81),
    (0x578C2, 'pushtrue', None),
    (0x578C3, 'eq', None),
    (0x578C4, 'jmpcond', 0x578CF),
    (0x578C9, 'ret', None),
    (0x578CF, 'pushtrue', None),
    (0x578D0, 'popglobal', 81),
    (0x578D3, 'pushint8', 1),
    (0x578D5, 'pushfalse', None),
    (0x578D6, 'call', 0x24093),
    (0x578DB, 'pushint8', 3),
    (0x578DD, 'syscall', 17),
    # 公共体：InputFlash / g156 / 装配 / 五个淡入
    (0x578E0, 'syscall', 27),
    (0x578E3, 'pushtrue', None),
    (0x578E4, 'popglobal', 156),
    (0x578E7, 'pushstack', 254),
    (0x578E9, 'call', 0x57383),
    (0x578EE, 'pushint8', 93),
    (0x578F9, 'syscall', 42),
    (0x578FC, 'pushint16', 137),
    (0x57908, 'syscall', 42),
    (0x5790B, 'pushint8', 94),
    (0x57916, 'syscall', 42),
    (0x57919, 'pushint8', 95),
    (0x57924, 'syscall', 42),
    (0x57927, 'pushint8', 97),
    (0x57932, 'syscall', 42),
    # 清点：g156=false → g81=false → 恢复 prim
    (0x57F4F, 'pushfalse', None),
    (0x57F50, 'popglobal', 156),
    (0x57F53, 'pushfalse', None),
    (0x57F54, 'popglobal', 81),
    (0x57F57, 'pushint8', 93),
    # 读点 2：标题循环
    (0x5974C, 'pushglobal', 81),
    (0x5974F, 'pushtrue', None),
    (0x59750, 'eq', None),
    (0x59756, 'jmp', 0x5973B),
    # 读点 3：第二循环线程退出判定
    (0x5C0E6, 'pushglobal', 81),
    (0x5C0E9, 'pushtrue', None),
    (0x5C0EA, 'neq', None),
    (0x5C0EB, 'logand', None),
]

# 忙标志：arg1 1..7 → g1593..g1599（每个分支的比对里出现）
BUSY = [
    (0x577D5, 1593), (0x577F1, 1594), (0x5780D, 1595), (0x57829, 1596),
    (0x57845, 1597), (0x57861, 1598), (0x5787D, 1599),
]

RUNTIME = {
    'shell': 'bin/fvp-headless.exe',
    'config': ('--steps 3000000 --typed-bool --click 2000 --click-hold 800 '
               '--pause-every 10000 --pause-len 6000 --quiet --dump-globals <f> '
               '--click-masks <m>，并设 FVP_DBG_GWATCH=81'),
    'runs': [
        {'masks': '0x02,0x03,0x01,0x00', 'g81': None,
         'note': '注入 CTRL 按下沿（0x02）：g81 一次都没被写（GWATCH 无输出）'},
        {'masks': '0x04', 'g81': None,
         'note': '只给确认位点击：g81 也没被写'},
    ],
    'conclusion': ('静态写点只有两处（开/关），但我们的合成输入**没有走通**'
                   '"打开脚本侧环形菜单 → 选第 8 项退出 → 确认框"这条路，'
                   '所以运行期 g81 一直是未设置。要补运行期证据，下一步是：'
                   '先用位 0（SHIFT，环形菜单开启键）打开 `0x54C68` 菜单，'
                   '再把光标移到第 8 项（prim 141..164 之一）并按确认位。'),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(GAME):
        print('SKIP: game script not found')
        return 0
    code = fvm_ref.Code(io.open(GAME, 'rb').read(), 'cp932')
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
            sites.append({'pc': '0x%05X' % pc, 'instr': '%s %r' % (got[1], got[2])})

    # 忙标志核对
    busy = []
    for pc, gid in BUSY:
        got = code.instr.get(pc)
        ok = got is not None and got[1] == 'pushglobal' and got[2][0] == gid
        if not ok:
            bad.append('0x%05X 期望 pushglobal g%d，实际 %r' % (pc, gid, got))
        else:
            busy.append({'pc': '0x%05X' % pc, 'flag': 'g%d' % gid})

    # 全脚本 g81 写点/读点计数
    writes = [p for p in sorted(code.instr)
              if code.instr[p][1] == 'popglobal' and code.instr[p][2][0] == 81]
    reads = [p for p in sorted(code.instr)
             if code.instr[p][1] == 'pushglobal' and code.instr[p][2][0] == 81]

    doc = {
        'schema': 'fvp-script-g81/1',
        '_round': 480,
        '_date': '2026-12-06',
        '_doc': ('`g81` 的语义与写点（A3-3）：g81 = "系统菜单确认框打开中"的锁。'
                 '写点只有两处：0x578D0 置真（0x577C8 的 arg1==3 分支，先做防重入检查）、'
                 '0x57F54 清（关闭时恢复 prim）。读点三处：0x578BF 防重入、'
                 '0x5974C 标题循环跳过取输入、0x5C0E6 第二循环线程的退出判定。'),
        'semantics': {
            'name': '系统菜单确认框打开锁（防重入 + 封锁标题输入）',
            'set': {'pc': '0x578D0', 'fn': '0x577C8', 'branch': 'arg1 == 3',
                    'guard': '0x578BF..0x578C9：g81 == true 时直接 ret（防重入）',
                    'side_effects': ['0x578D3..0x578D6 call 0x24093(1,false)（暂停）',
                                     '0x578DB pushint8 3 / 0x578DD syscall 17 ExitMode(3)']},
            'clear': {'pc': '0x57F54', 'context': '确认框关闭：0x57F4F/0x57F50 g156=false 之后，'
                                                 '随后 0x57F57.. 恢复 prim 93/137/94/95/96'},
            'readers': [
                {'pc': '0x578BF', 'role': '自身防重入（真 → ret）'},
                {'pc': '0x5974C', 'role': '标题循环 0x59087：真 → 0x59756 jmp 0x5973B 跳过取输入'},
                {'pc': '0x5C0E6', 'role': '第二循环线程 0x5C079 退出判定（g81 != true 参与 logand）'},
            ],
        },
        'dispatch': {
            'fn': '0x577C8', 'argc': 1, 'instr': 795,
            'actions': 'arg1 1..7，每个动作一个忙标志 g1593..g1599',
            'busy_flags': busy,
            'arg1_eq_3_body': ['0x578E0 syscall 27 InputFlash',
                               '0x578E3/0x578E4 g156 = true',
                               '0x578E9 call 0x57383(arg1)（确认框资产装配）',
                               '0x578EE..0x57932 五个 MotionAlpha 淡入 prim 93/137/94/95/97'],
            'contract': '忙标志 == true 才进 body；否则 ret2 1（调用方拿到 1 才执行动作，'
                        'exit → 0x23D43，见 docs/ingame-menu.md 第 118 轮结论）',
        },
        'writer_count': len(writes),
        'reader_count': len(reads),
        'writers': [{'pc': '0x%05X' % p} for p in writes],
        'readers': [{'pc': '0x%05X' % p} for p in reads],
        'runtime': RUNTIME,
        'open': ['运行期没走通"环形菜单第 8 项 → 确认框"，要先驱动 0x54C68 菜单',
                 '0x577C8 的 795 条里，动作 1/2/4..7 的分支体（动作 1 = undo、2 = title）本轮没逐段读'],
        'sites': sites,
    }
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        for key in ('semantics', 'dispatch', 'writer_count', 'reader_count', 'writers', 'readers'):
            if old.get(key) != doc[key]:
                print('FAIL: %s 的 %s 与现场不一致' % (OUT, key))
                return 1
        print('ok: g81 两写三读 + arg1==3 分支 + 忙标志 g1593..g1599 一致')
        return 0
    if bad:
        print('FAIL: %d 处不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('g81: 写点 %d（0x578D0 置真 / 0x57F54 清）、读点 %d、忙标志 g1593..g1599'
          % (len(writes), len(reads)))
    print('-> %s (%d 条)' % (OUT, len(sites)))
    return 0


if __name__ == '__main__':
    sys.exit(main())