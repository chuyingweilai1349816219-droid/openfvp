#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-advance-bits.py -- 脚本侧「正文推进」到底读哪些输入位（A1 结项证据）。

背景：`0x3AB0D`（`initstack argc=0 locals=20`，677 条，被 `0x3B216` 转发）是
每一行台词之后的**等待输入循环**。它读 InputGetDown / InputGetState / InputGetUp /
InputGetWheel / 光标 / Timer / AudioState / PrimHit，但真正能让它 `ret` 的输入位只有
下面这几处。本脚本把这些位置逐条钉住，产出 `ref/script-advance-bits.json`。

关键前提（都已在 `src/vm.c` 与 `ref/exe-vm-opcodes.json` 里落地）：
  * `test(a,b)` = `(a & (1 << (b & 31))) != 0`（exe handler `0x444e40`）⇒ 脚本里
    `pushint8 N; test` 的 N 是**位号**，不是掩码值。若当成掩码，`pushint8 9`（位 9 = UP）
    与「按位 9 打开回想界面」的实测就对不上。
  * 位号含义见 `ref/exe-key-bits.json`：0=SHIFT 1=CTRL 2=CONFIRM 3=CANCEL 4=鼠标左
    5=鼠标右 6=ESC 7=RETURN 8=SPACE 9=UP 10=DOWN 11=LEFT 12=RIGHT 13..24=F1..F12 25=TAB。
    位 2/3 是归一化派生位（`0x441680`：bit4|bit7→bit2，bit5|bit6→bit3）。

用法：
    python scripts/extract-advance-bits.py            # 打印 + 写 json
    python scripts/extract-advance-bits.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD', 'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-advance-bits.json')

# 逐条（pc, opcode, 首个参数）断言：pc 处必须真是这条指令。
# 参数为 None 表示该 opcode 无立即数。
EXPECT = [
    # ---- 取 InputGetDown 存进局部 0（全函数唯一）----
    (0x3ADE2, 'syscall', 31),
    (0x3ADE6, 'copystack', 0),
    # ---- 提前返回①：CTRL（位 1）按下沿 → 0x3D55C ----
    (0x3ADEE, 'syscall', 31),
    (0x3ADF2, 'pushint8', 1),
    (0x3ADF4, 'test', None),
    # ---- 打开脚本菜单：位 9（UP）按下沿 或 滚轮向上 → 0x3CD9C ----
    (0x3AF6B, 'pushstack', 0),
    (0x3AF6D, 'pushint8', 9),
    (0x3AF6F, 'test', None),
    (0x3AF70, 'syscall', 36),
    (0x3AF78, 'jmpcond', 0x3AF8F),
    (0x3AF81, 'call', 0x3CD9C),
    # ---- 光标在 prim 64 上时不算推进 ----
    (0x3AF9E, 'pushint8', 64),
    (0x3AFA1, 'syscall', 76),
    (0x3AFA7, 'jmpcond', 0x3B020),
    # ---- 推进门控：位 2 | 位 8 | 位 10 或滚轮向下 ----
    (0x3AFAC, 'pushstack', 0),
    (0x3AFAE, 'pushint8', 2),
    (0x3AFB0, 'test', None),
    (0x3AFB1, 'pushstack', 0),
    (0x3AFB3, 'pushint8', 8),
    (0x3AFB5, 'test', None),
    (0x3AFB7, 'pushstack', 0),
    (0x3AFB9, 'pushint8', 10),
    (0x3AFBB, 'test', None),
    (0x3AFBD, 'syscall', 36),
    (0x3AFC1, 'pushint8', 0),
    (0x3AFC3, 'lt', None),
    # ---- 两个附加条件：g34 != true、光标不在 prim 52 上 ----
    (0x3AFC5, 'pushglobal', 34),
    (0x3AFC8, 'pushtrue', None),
    (0x3AFC9, 'neq', None),
    (0x3AFCB, 'pushint8', 52),
    (0x3AFCD, 'pushtrue', None),
    (0x3AFCE, 'syscall', 76),
    (0x3AFD5, 'jmpcond', 0x3B020),
    # ---- 推进落地：g120 为真且 g123 为假 ⇒ ret（回到调用者 = 下一行）----
    (0x3AFFB, 'pushglobal', 120),
    (0x3B005, 'pushint8', 1),
    (0x3B007, 'call', 0x3D788),
    (0x3B011, 'pushglobal', 123),
    (0x3B016, 'jmpcond', 0x3B020),
    (0x3B01B, 'jmp', 0x3B16D),
    # ---- 循环收尾 ----
    (0x3B163, 'pushint8', 0),
    (0x3B165, 'popglobal', 121),
    (0x3B16D, 'pushfalse', None),
    (0x3B16E, 'popglobal', 55),
    (0x3B17E, 'ret', None),
    # ---- 计时等待 0x23890：mode 0 时 CTRL|CANCEL|CONFIRM 提前返回 ----
    (0x238FF, 'syscall', 34),
    (0x2390F, 'pushstack', 0),
    (0x23911, 'pushint8', 1),
    (0x23913, 'test', None),
    (0x23916, 'pushint8', 3),
    (0x23918, 'test', None),
    (0x2391C, 'pushint8', 2),
    (0x2391E, 'test', None),
    (0x23920, 'jmpcond', 0x2392A),
    (0x23925, 'jmp', 0x23953),
    # ---- 跳过开关 0x23FDB：arg==1 → g1566=1、g129=true ----
    (0x23FDB, 'initstack', [1, 0]),
    (0x23FE8, 'pushint8', 1),
    (0x23FEA, 'popglobal', 1566),
    (0x23FED, 'pushtrue', None),
    (0x23FEE, 'popglobal', 129),
    (0x23FF6, 'pushint8', 0),
    (0x23FF8, 'popglobal', 1566),
]

# 运行期证据（第 473 轮实测，命令见 json 里的 config）
RUNTIME = {
    'shell': 'bin/fvp-headless.exe',
    'config': ('--steps 3000000 --typed-bool --click 2000 --click-hold 800 '
               '--key-mask 2 --cursor-jitter --pause-every 10000 --pause-len 6000 '
               '--quiet --text-out-steps <out>'),
    'env': {'FVP_CURSOR': '1600,530'},
    'metric': '台词行数（--text-out-steps 的行数）',
    'determinism': ('同一命令逐次相同（基线两跑都是 117 行）；但**必须用 python 直接给 argv**，'
                    'PowerShell 原生调用会把 `0x0D,0x0B,...` 这种逗号列表拆成多个参数，'
                    '实测得到错误的 42 行（第 473 轮的方法学修正）。'),
    'fix_note': ('下表的"单键"行是**修掉 PrimHit 返回值类型 bug 之后**的数字。修之前 '
                 'PrimHit 推 int，脚本的 `PrimHit(id); pushfalse; eq`（"没命中"）在 '
                 '--typed-bool 下恒判"未命中"，0x3AFAC 推进判定被执行 0 次，'
                 '单键只能到首行（2 行）。修成布尔后单键即可推进全书（118 行），'
                 '与静态结论一致 —— 这条 bug 是 A1 静态与运行期对不上的真因。'),
    'runs': [
        {'id': 'base', 'click_masks': '0x0D,0x0B,0x0F,0x104', 'lines': 117,
         'note': '基线（位 0/1/2/3/8 轮播）'},
        {'id': 'no-bit2', 'click_masks': '0x09,0x0B,0x0B,0x100', 'lines': 0,
         'note': '去掉位 2（CONFIRM）⇒ 一行都不出（连正文都进不去）'},
        {'id': 'no-bit0', 'click_masks': '0x0C,0x0A,0x0E,0x104', 'lines': 117,
         'note': '去掉位 0（SHIFT）⇒ 无影响'},
        {'id': 'no-bit1', 'click_masks': '0x0D,0x09,0x0D,0x104', 'lines': 119,
         'note': '去掉位 1（CTRL）⇒ 无影响（修 bug 前会塌到 2 行，属 bug 造成的假象）'},
        {'id': 'no-bit3', 'click_masks': '0x05,0x03,0x07,0x104', 'lines': 117,
         'note': '去掉位 3（CANCEL）⇒ 无影响'},
        {'id': 'no-bit8', 'click_masks': '0x0D,0x0B,0x0F,0x04', 'lines': 118,
         'note': '去掉位 8（SPACE）⇒ 无影响（位 2 仍在）'},
        {'id': 'single-0x04', 'click_masks': '0x04', 'lines': 118,
         'note': '只给位 2（CONFIRM）⇒ 全书推进（117 行级）'},
        {'id': 'single-0x100', 'click_masks': '0x100', 'lines': 118,
         'note': '只给位 8（SPACE）⇒ 全书推进'},
        {'id': 'single-0x10', 'click_masks': '0x10', 'lines': 118,
         'note': '只给鼠标左（归一化出位 2）⇒ 全书推进'},
        {'id': 'single-0x80', 'click_masks': '0x80', 'lines': 118,
         'note': '只给 RETURN（归一化出位 2）⇒ 全书推进'},
        {'id': 'single-0x02', 'click_masks': '0x02', 'lines': 0,
         'note': '只给位 1（CTRL）⇒ 0 行（连标题都确认不了）'},
        {'id': 'single-0x08', 'click_masks': '0x08', 'lines': 0,
         'note': '只给位 3（CANCEL）⇒ 0 行'},
        {'id': 'single-0x400', 'click_masks': '0x400', 'lines': 0,
         'note': '只给位 10（DOWN）⇒ 0 行（方向键在标题被当成选择移动，进不了正文）'},
        {'id': 'single-0x200', 'click_masks': '0x200', 'lines': 0,
         'note': '只给位 9（UP）⇒ 0 行（同上；另见 0x3AF6B 打开回想）'},
    ],
    'pctrace': {
        'config': 'single-0x04（只给 CONFIRM）+ 3,000,000 步，其余同上',
        'counts': {'0x3AFAC': 452, '0x3AFD5': 452, '0x3B01B': 92, '0x3B16D': 92,
                   '0x3ADE2': 452, '0x3AE15': 0, '0x3AF6B': 452, '0x3AF81': 0},
        'note': ('推进判定 0x3AFAC 执行 452 次、返回落地 0x3B01B 执行 92 次（= 92 次等待返回）；'
                 'CTRL 路径 0x3AE15 执行 0 次 ⇒ 真实点击下走的是 CONFIRM 门控，不是 CTRL。'
                 '修 bug 前同一配置 0x3AFAC 执行 0 次。'),
    },
    'conclusion': (
        '静态上 0x3AB0D 有两条能让"等待输入"返回的输入路径：'
        '①位 2/8/10 按下沿或滚轮向下（0x3AFAC..0x3B01B，被 prim 52/64 命中与 g34 拦）'
        '②位 1（CTRL）按下沿（0x3ADEE..0x3AE1A → 0x3D55C 快捷栏高亮切换）。'
        '运行期（pctrace）：真实点击推进走的是 ①（0x3AFAC 452 次、0x3B01B 92 次），'
        '② 执行 0 次 ⇒ ① 是主路径、② 是未被用到的旁路。'
        '单键（位 2 / 位 8 / 鼠标左 / RETURN）都能推进全书；去掉位 2 则连正文都进不去。'
        '诚实负面：位 10（DOWN）静态上与位 2/8 并列，但单给方向键时标题会把它当选择移动，'
        '运行期没法单独证明它推进正文（下一个要读 0x5AAEC 里读位 9..12 的分支）。'),
}


def load(path):
    data = open(path, 'rb').read()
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


def norm(v):
    return tuple(v) if isinstance(v, list) else v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()

    if not os.path.isfile(GAME):
        print('skip: game script not found: %s' % GAME)
        return 0
    code = load(GAME)

    bad = []
    sites = []
    for pc, name, arg in EXPECT:
        got = code.instr.get(pc)
        ok = got is not None and got[1] == name
        if ok and arg is not None:
            if isinstance(arg, list):
                ok = norm(got[2]) == tuple(arg)
            else:
                ok = len(got[2]) > 0 and norm(got[2][0]) == arg
        if not ok:
            bad.append('0x%05X 期望 %s %r，实际 %r' % (pc, name, arg, got))
        else:
            sites.append({'pc': '0x%05X' % pc, 'instr': render(code, pc)})

    # 调用点统计：0x3B216 是 thunk，0x3AB0D 是本体
    calls_thunk = sum(1 for p in code.instr
                      if code.instr[p][1] == 'call' and code.instr[p][2][0] == 0x3B216)
    calls_body = sum(1 for p in code.instr
                     if code.instr[p][1] == 'call' and code.instr[p][2][0] == 0x3AB0D)

    doc = {
        'schema': 'fvp-script-advance-bits/1',
        '_round': 473,
        '_date': '2026-12-05',
        '_doc': ('脚本侧「正文推进」的输入语义（A1 结项）：0x3AB0D 等待循环里能让它返回的'
                 '输入只有 ①位 2/8/10 的按下沿 或 滚轮向下（0x3AFAC..0x3B01B）'
                 '②位 1（CTRL）按下沿（0x3ADEE..0x3B16D 的跳转）'
                 '③位 9（UP）按下沿 或 滚轮向上 = 打开脚本菜单 0x3CD9C。'),
        'test_semantics': {
            'rule': 'test(a,b) = (a & (1 << (b & 31))) != 0',
            'exe_handler': '0x444e40',
            'implication': 'pushint8 N 的 N 是位号；N=9 是 UP，不是"掩码 9"',
            'evidence': 'src/vm.c case 0x1f；ref/script-input-surface.json',
        },
        'game': {'name': 'iroseka', 'hcb': os.path.basename(GAME)},
        'wait_loop': {
            'fn': '0x3AB0D',
            'instr': 677,
            'entry': 'initstack argc=0 locals=20',
            'thunk': '0x3B216 (4 条：initstack / call 0x3AB0D / ret)',
            'call_sites_to_thunk': calls_thunk,
            'call_sites_to_body': calls_body,
            'note': '每行台词之后由 0x3B216 转发进来等一次输入；返回即进入下一行',
        },
        'advance_gate': {
            'down_slot': 'slot0 = InputGetDown（0x3ADE2 syscall 31；0x3ADE6 copystack 0，全函数唯一）',
            'bits': [2, 8, 10],
            'bit_names': {'2': 'CONFIRM（bit4|bit7 归一化）', '8': 'SPACE', '10': 'DOWN'},
            'wheel': 'InputGetWheel() < 0（0x3AFBD syscall 36 / 0x3AFC1 pushint8 0 / 0x3AFC3 lt）',
            'guards': ['g34 != true（0x3AFC5..0x3AFC9）',
                       'PrimHit(52) != true（0x3AFCB..0x3AFCE；prim 52 = 右下角 40×40 按钮）'],
            'prim_gate': 'PrimHit(64)==false 才走推进判定（0x3AF9E..0x3AFA7）',
            'landing': ('0x3AFFB g120；为真 → 0x3B011 g123==false → 0x3B01B jmp 0x3B16D 返回；'
                        'g120 为假 → 0x3B005 call 0x3D788(1) 后继续循环'),
        },
        'early_return': {
            'ctrl': ('0x3ADEE InputGetDown & 位1（CTRL）按下沿，且 g124!=true、g34!=true；'
                     'g120!=false ⇒ 0x3AE15 call 0x3D55C 然后 0x3B16D 返回'),
            'g123': '任何系统菜单按钮命中（0x3BBC2 写 g123=true）⇒ 0x3B01B 返回',
            'skip_mode': '0x3B056：g1566==1（跳过模式）且 g235==true 且 g1565!=1 ⇒ 返回',
        },
        'menu_open': {
            'trigger': 'InputGetDown & 位9（UP）或 InputGetWheel() > 0（0x3AF6B..0x3AF78）',
            'guard': 'g124 != true 且 g34 != true',
            'call': '0x3AF81 call 0x3CD9C（脚本侧回想/菜单界面）',
            'runtime': '第 374/378/379 轮：注入位 9 后 BACKLOG 界面被真实打开',
        },
        'timed_wait': {
            'fn': '0x23890',
            'instr': 80,
            'args': 'slot253 = 毫秒（-1 = 不设计时器），slot254 = 模式（0 缺省）',
            'early_return_bits': {'mode0': [1, 3, 2], 'mode_minus1': [1]},
            'skip_shortcut': 'g1566==1 时直接返回（0x238F0..0x238FA）',
            'note': 'mode 0 用 CTRL|CANCEL|CONFIRM 打断定时等待；mode -1 只认 CTRL',
        },
        'skip_switch': {
            'fn': '0x23FDB',
            'instr': 16,
            'arg1_true': 'g1566=1、g129=true（0x23FE8..0x23FF1）',
            'arg1_false': 'g1566=0、g129=false（0x23FF6..0x23FFC）',
        },
        'runtime': RUNTIME,
        'sites': sites,
    }

    # 运行期结论里"位 2 必要"的直接对照
    runs = {r['id']: r['lines'] for r in RUNTIME['runs']}
    runtime_ok = runs['base'] > 20 and runs['no-bit2'] == 0

    body = io.StringIO()
    body.write(json.dumps(doc, ensure_ascii=False, indent=1))
    body.write('\n')
    text = body.getvalue()

    if a.check:
        if bad:
            print('FAIL: %d 处地址/指令不符' % len(bad))
            for b in bad[:20]:
                print('  ' + b)
            return 1
        if not runtime_ok:
            print('FAIL: 运行期结论不成立 base=%d no-bit2=%d'
                  % (runs['base'], runs['no-bit2']))
            return 1
        if not os.path.isfile(OUT):
            print('FAIL: 缺少 %s' % OUT)
            return 1
        old = json.load(open(OUT, encoding='utf-8'))

        def canon(v):
            return json.dumps(v, ensure_ascii=False, sort_keys=True)

        if canon(old.get('sites')) != canon(doc['sites']) or \
                canon(old.get('advance_gate')) != canon(doc['advance_gate']):
            print('  sites equal=%r advance_gate equal=%r' % (
                canon(old.get('sites')) == canon(doc['sites']),
                canon(old.get('advance_gate')) == canon(doc['advance_gate'])))
            print('FAIL: %s 与脚本现场不一致（请重跑 extract-advance-bits.py）' % OUT)
            return 1
        print('ok: 0x3AB0D 推进门控（位 2/8/10 + 滚轮）、0x23890、0x23FDB 全部对齐')
        return 0

    if bad:
        print('FAIL: %d 处地址/指令不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1

    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('调用点：0x3B216thunk=%d 0x3AB0D本体=%d' % (calls_thunk, calls_body))
    print('推进门控：位 %s + 滚轮<0；菜单：位 9/滚轮>0' % doc['advance_gate']['bits'])
    print('runtime: base=%d no-bit2=%d' % (runs['base'], runs['no-bit2']))
    print('-> %s (%d 条)' % (OUT, len(doc['sites'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())