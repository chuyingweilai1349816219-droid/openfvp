#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 HCB 脚本里抄出**文本属性命令的全部调用点与实参**（A 类：ref/script-text-calls.json）。

为什么需要它（2026-11-30 用户提问「旁白的字号颜色不能靠分析拆吗」）：能。
脚本的字节码里，命令就是"实参依次 `push*` + 一条 `syscall <id>`"：

    0x148d pushint8 0        ← layer
    0x148f pushint8 10       ← R
    0x1491 pushint8 11       ← G
    0x1493 pushint8 100      ← B
    0x1495 syscall 112       ← TextColor

所以文本的**颜色**与**字号**都不需要原版抓帧：把每个 `syscall 112/126/110/120/113/129`
前面的压栈指令抄出来，就是脚本给的原值。exe 侧另外两条事实配合：

  * `ref/exe-text-handlers.json`：112 逐分量要求 int 且 0..0xFF（越界跳过、不钳位），
    126 的 w/h 范围 12..64 / 8..32；
  * `ref/exe-text-size.json`：126 把 w 写 `tw+0x592`、h 写 `tw+0x594`；
    建字体时用 `lfHeight = -(95*(4*tw[0x1C] - 2*tw[0x18] - tw[0x20]) / 100)`
    （`0x42D1F0` 的 `imul $0x5f` + 魔数 `0x51EB851F` 右移 37 位 = 除以 100），
    也就是"格高"→"字号"之间还有一步由窗口度量决定的换算，而不是直接把 0x594 当字号。

产物只含**结构与常量**（调用点 pc、层号、参数值、出现次数），不含任何台词文本。

用法：
    python scripts/extract-script-text-calls.py              # 打印 + 写 json（两作）
    python scripts/extract-script-text-calls.py --check      # 只比对（门禁用）
    python scripts/extract-script-text-calls.py --hcb PATH --game NAME
"""
import argparse
import io
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_JSON = os.path.join(ROOT, 'ref', 'script-text-calls.json')
GAMES = {
    'iroseka': os.path.join(r'C:\Users\Mechrevo\Downloads',
                            '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD',
                            'iroseka.hcb'),
    'hoshimemo': os.path.join(r'C:\Users\Mechrevo\Downloads',
                              'hoshimemo_installed', 'Hoshimemo_HD.hcb'),
}
# 只抄这 6 条与文本外观相关的命令；argc 来自 ref/cmd_table.json
CMDS = {
    110: ('TextBuff', 3),
    112: ('TextColor', 4),
    113: ('TextFont', 3),
    120: ('TextOutSize', 3),
    126: ('TextSize', 3),
    129: ('TextSpeed', 3),
}


def f32(imm):
    return struct.unpack('<f', struct.pack('<I', imm))[0]


def load_code(hcb):
    sys.path.insert(0, os.path.join(ROOT, 'ref'))
    import fvm_ref  # noqa: E402

    with open(hcb, 'rb') as fp:
        return fvm_ref.Code(fp.read(), 'cp932')


def arg_of(instr):
    """一条 push 指令 → (类别, 值)。"""
    if instr is None:
        return ('missing', None)
    _size, name, args = instr
    if name in ('pushint8', 'pushint16', 'pushint32'):
        return ('int', int(args[0]))
    if name == 'pushfloat':
        return ('float', f32(args[0]))
    if name in ('pushfalse', 'pushtrue'):
        return ('true', None)      # 脚本里的"缺省"哨兵
    if name == 'pushstack':
        return ('stack', int(args[0]))
    if name == 'pushtemp':
        return ('temp', None)
    return (name, None)


def scan(code):
    pcs = sorted(code.instr)
    idx = {pc: i for i, pc in enumerate(pcs)}
    out = []
    for pc in pcs:
        size, name, args = code.instr[pc]
        if name != 'syscall' or not args:
            continue
        cid = int(args[0])
        if cid not in CMDS:
            continue
        cname, argc = CMDS[cid]
        i = idx[pc]
        pushed = []
        k = i - 1
        while k >= 0 and len(pushed) < argc:
            p2 = pcs[k]
            sz2, nm2, _a2 = code.instr[p2]
            if not nm2.startswith('push'):
                break
            pushed.append((p2, arg_of(code.instr[p2])))
            k -= 1
        pushed.reverse()
        if len(pushed) != argc:
            continue
        out.append({
            'cmd': cname,
            'id': cid,
            'pc': '0x%06x' % pc,
            'args': [{'kind': kind,
                      'value': None if value is None else
                      (round(value, 1) if isinstance(value, float) else value)}
                     for _p, (kind, value) in pushed],
            'arg_pcs': ['0x%06x' % p for p, _ in pushed],
        })
    return out


def scan_colorset(code):
    """ColorSet(7) 的调色板定义：ColorSet(idx, R, G, B, A) → palette[idx]。
    TextColor(112) 的三个分量是这张表的**索引**（exe setter 0x424800/0x424830/
    0x424890 做 `mov engine+0x6a491c(idx,4) → tw+0x598/0x59C/0x5A0`）。"""
    pcs = sorted(code.instr)
    idx = {pc: i for i, pc in enumerate(pcs)}
    out = []
    for pc in pcs:
        size, name, args = code.instr[pc]
        if name != 'syscall' or not args or int(args[0]) != 7:
            continue
        i = idx[pc]
        pushed = []
        k = i - 1
        while k >= 0 and len(pushed) < 5:
            p2 = pcs[k]
            if not code.instr[p2][1].startswith('push'):
                break
            pushed.append((p2, arg_of(code.instr[p2])))
            k -= 1
        pushed.reverse()
        if len(pushed) != 5:
            continue
        vals = [v for _p, (_k, v) in pushed]
        if not all(isinstance(v, int) for v in vals):
            continue
        out.append({'pc': '0x%06x' % pc,
                    'index': vals[0],
                    'rgba': vals[1:5]})
    return out


def summarise(calls):
    """按命令聚合"层号 + 字面量"的种类与次数（只含数值，不含台词）。"""
    agg = {}
    for c in calls:
        key = c['cmd']
        vals = tuple((a['kind'], a['value']) for a in c['args'])
        bucket = agg.setdefault(key, {})
        bkey = json.dumps(vals, ensure_ascii=False)
        if bkey not in bucket:
            bucket[bkey] = {'args': vals, 'count': 0, 'first_pc': c['pc']}
        bucket[bkey]['count'] += 1
    out = {}
    for key, bucket in agg.items():
        rows = sorted(bucket.values(), key=lambda r: (-r['count'], r['first_pc']))
        out[key] = rows
    return out


def build(hcb, game):
    code = load_code(hcb)
    calls = scan(code)
    palette = scan_colorset(code)
    return {
        'game': game,
        'colorset_count': len(palette),
        'palette': palette,
        'hcb_size': os.path.getsize(hcb),
        'call_count': len(calls),
        'by_cmd': summarise(calls),
        'calls': calls,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--hcb', default=None)
    ap.add_argument('--game', default=None)
    args = ap.parse_args(argv)

    if args.hcb:
        data = {args.game or 'custom': build(args.hcb, args.game or 'custom')}
    else:
        data = {}
        for game, hcb in GAMES.items():
            if os.path.isfile(hcb):
                data[game] = build(hcb, game)
        if not data:
            print('SKIP: 缺游戏脚本（%s）' % ', '.join(GAMES.values()))
            return 0

    payload = {'games': data,
               'note': '脚本侧文本属性命令的调用点与实参（结构/常量，不含台词）；'
                       '由 scripts/extract-script-text-calls.py 生成，'
                       'tests/verify_script_text_calls.py 回归。'}
    text = json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True)

    if args.check:
        with io.open(OUT_JSON, encoding='utf-8') as fp:
            frozen = json.dumps(json.load(fp), ensure_ascii=False, indent=1,
                                sort_keys=True)
        if frozen != text:
            print('FAIL: 与 %s 不一致（脚本或工具变了，先看 diff 再决定是否刷新）'
                  % OUT_JSON)
            return 1
        print('OK: 与 %s 逐字节一致' % os.path.basename(OUT_JSON))
        return 0

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n') as fp:
        fp.write(text + '\n')
    print('写入 %s' % OUT_JSON)
    for game, d in data.items():
        print('== %s：%d 个调用点' % (game, d['call_count']))
        for cmd, rows in sorted(d['by_cmd'].items()):
            print('  %s：%d 种参数组合' % (cmd, len(rows)))
            for r in rows[:6]:
                print('    %s  x%d  首见 %s'
                      % (r['args'], r['count'], r['first_pc']))
    return 0


if __name__ == '__main__':
    sys.exit(main())