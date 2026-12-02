#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-text-window-family.py —— 文本窗口「显示 / 隐藏」12 条状态函数的 A 级结论。

第 238 轮。这一族在 `0x52F3B..0x53368` 里成对出现（6 个窗口 × 显示/隐藏），骨架完全一致：

```
initstack[0,0]
<4 ×> pushint16 <prim> / pushint8 <draw> / call 0x23804        ; 先切窗口的 4 个图元
pushglobal <G> / pushint8 1 / (eq | neq) / jmpcond <目标>       ; 窗口状态未到目标才继续
  pushint8 <w> / pushint8 <r> / pushint8 <g> / pushint8 <b> / syscall 112 TextColor
  pushint8 <w> / syscall 111 TextClear
  pushint8 <w> / pushglobal <T> / syscall 123 TextPrint
  pushint8 <v> / popglobal <G>                                  ; 记下新状态
[显示版还有] pushint8 <k> / popglobal 101                       ; 当前活动窗口号
显示版尾：pushglobal 251 / pushfalse / eq / jmpcond / pushtrue / popglobal 251
隐藏版尾：pushfalse / popglobal 251
ret / ret
```

模板不匹配就不收（宁可少，不许错）。输出 `ref/script-purposes-textwindow.json`。

用法：
  python scripts/extract-text-window-family.py            # 写 json + 打印统计
  python scripts/extract-text-window-family.py --check    # 只比对冻结 json
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
OUT = os.path.join(ROOT, 'ref', 'script-purposes-textwindow.json')

W_PRIMDRAW = 0x23804


def parse(body, ins):
    """返回字段 dict，或 None（模板不匹配）。"""
    ops = [(ins[p][1], ins[p][2], p) for p in body]
    if len(ops) < 30:
        return None
    if ops[0][0] != 'initstack' or ops[0][1] != [0, 0]:
        return None
    i = 1
    pairs = []
    while (i + 2 < len(ops) and ops[i][0] == 'pushint16'
           and ops[i + 1][0] == 'pushint8'
           and ops[i + 2][0] == 'call'
           and ops[i + 2][1] == [W_PRIMDRAW]):
        pairs.append((ops[i][1][0], ops[i + 1][1][0]))
        i += 3
    if len(pairs) != 4:
        return None
    # 门控
    if not (i + 3 < len(ops) and ops[i][0] == 'pushglobal'
            and ops[i + 1][0] == 'pushint8' and ops[i + 2][0] in ('eq', 'neq')
            and ops[i + 3][0] == 'jmpcond'):
        return None
    gate = ops[i][1][0]
    cmp_op = ops[i + 2][0]
    gate_pc = ops[i][2]          # pushglobal 的地址
    eq_pc = ops[i + 2][2]
    jmp_pc = ops[i + 3][2]
    i += 4
    # TextColor(4 字面量)
    if not (i + 4 < len(ops) and ops[i][0] == 'pushint8'
            and ops[i + 1][0] == 'pushint8' and ops[i + 2][0] == 'pushint8'
            and ops[i + 3][0] == 'pushint8' and ops[i + 4][0] == 'syscall'
            and ops[i + 4][1] == [112]):
        return None
    win = ops[i][1][0]
    color = (ops[i + 1][1][0], ops[i + 2][1][0], ops[i + 3][1][0])
    color_pc = ops[i + 4][2]     # syscall 112
    win_pc = ops[i][2]
    i += 5
    # TextClear
    if not (i + 1 < len(ops) and ops[i][0] == 'pushint8'
            and ops[i + 1][0] == 'syscall' and ops[i + 1][1] == [111]
            and ops[i][1][0] == win):
        return None
    clear_pc = ops[i + 1][2]     # syscall 111
    clear_win_pc = ops[i][2]
    i += 2
    # TextPrint(win, gT)
    if not (i + 2 < len(ops) and ops[i][0] == 'pushint8'
            and ops[i][1][0] == win and ops[i + 1][0] == 'pushglobal'
            and ops[i + 2][0] == 'syscall' and ops[i + 2][1] == [123]):
        return None
    txtglob = ops[i + 1][1][0]
    print_pc = ops[i + 2][2]     # syscall 123
    print_win_pc = ops[i][2]
    i += 3
    # 写回窗口状态
    if not (i + 1 < len(ops) and ops[i][0] == 'pushint8'
            and ops[i + 1][0] == 'popglobal' and ops[i + 1][1] == [gate]):
        return None
    newstate = ops[i][1][0]
    state_pc_push = ops[i][2]
    state_pc = ops[i + 1][2]
    i += 2
    # 显示版：g101 = win
    active = None
    if (i + 1 < len(ops) and ops[i][0] == 'pushint8'
            and ops[i + 1][0] == 'popglobal' and ops[i + 1][1] == [101]):
        active = ops[i][1][0]
        active_pc_push = ops[i][2]
        active_pc = ops[i + 1][2]
        i += 2
    # 尾
    if (i + 5 < len(ops) and ops[i][0] == 'pushglobal'
            and ops[i][1] == [251] and ops[i + 1][0] == 'pushfalse'
            and ops[i + 2][0] == 'eq' and ops[i + 3][0] == 'jmpcond'
            and ops[i + 4][0] == 'pushtrue'
            and ops[i + 5][0] == 'popglobal' and ops[i + 5][1] == [251]):
        tail = 'show'
        tail_pc = ops[i + 4][2]
        i += 6
    elif (i + 1 < len(ops) and ops[i][0] == 'pushfalse'
          and ops[i + 1][0] == 'popglobal' and ops[i + 1][1] == [251]):
        tail = 'hide'
        tail_pc = ops[i][2]
        i += 2
    else:
        return None
    if not (i + 1 < len(ops) and ops[i][0] == 'ret' and ops[i + 1][0] == 'ret'):
        return None
    return {'pairs': pairs, 'gate': gate, 'cmp': cmp_op, 'gate_pc': gate_pc,
            'eq_pc': eq_pc,
            'jmp_pc': jmp_pc, 'win': win, 'color': color, 'color_pc': color_pc,
            'clear_pc': clear_pc, 'print_pc': print_pc, 'txtglob': txtglob,
            'newstate': newstate, 'state_pc': state_pc,
            'state_pc_push': state_pc_push, 'active': active,
            'active_pc': active_pc if active is not None else None,
            'active_pc_push': (active_pc_push if active is not None else None),
            'tail': tail, 'tail_pc': tail_pc}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    import bisect
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    bodies = {}
    for p, f in zip(pcs, owner):
        bodies.setdefault(f, []).append(p)
    funcs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    known = {r['fn']: r for r in funcs}
    human_a = {k for k, v in json.load(
        io.open(PURPOSES, encoding='utf-8'))['purposes'].items()
        if v.get('confidence') == 'A'}

    out = {}
    for fn, rec in known.items():
        if fn in human_a:
            continue
        f = int(fn, 16)
        d = parse(bodies.get(f) or [], ins)
        if not d:
            continue
        pairs = d['pairs']
        draws = [p[1] for p in pairs]
        mode = '显示' if d['tail'] == 'show' else '隐藏'
        # 交叉引用：同窗口的另一半（图元集合相同、显示值相反）
        other = None
        for k2, v2 in out.items():
            if [x[0] for x in v2['pairs']] == [x[0] for x in pairs]:
                other = k2
        cmp_txt = '==' if d['cmp'] == 'eq' else '!='
        purpose = (
            '**文本窗口 %(w)d 的%(mode)s**：把图元 %(p)s 的显示置成 %(dr)s；'
            '若 `g%(g)d %(cmp)s 1`（%(guard)s）则 `TextColor(%(w)d, %(r)d, %(gg)d, %(b)d)` + '
            '`TextClear(%(w)d)` + `TextPrint(%(w)d, g%(txt)d)` + `g%(g)d = %(nv)d`%(act)s；'
            '%(tail)s。'
            % {'w': d['win'], 'mode': mode,
               'p': '/'.join(str(p[0]) for p in pairs),
               'dr': '/'.join(str(x) for x in draws),
               'g': d['gate'], 'cmp': cmp_txt,
               'guard': ('当前不是显示态' if mode == '显示' else '当前是显示态'),
               'r': d['color'][0], 'gg': d['color'][1], 'b': d['color'][2],
               'txt': d['txtglob'], 'nv': d['newstate'],
               'act': ('、`g101 = %d`（= 窗口号；`g101` 全脚本 125 读点 / 16 写点）' % d['active']
                       if d['active'] is not None else ''),
               'tail': ('`g251 == false` 时置 `g251 = true`（`g251` 只有本族 6 个显示版读它）'
                        if mode == '显示' else '置 `g251 = false`（`g251` 只有本族 6 个显示版读它）')})
        # 逐条写前缀地址
        prefix = []
        i = 1
        for _ in range(4):
            prefix.append('0x%05X `pushint16 %d`+`pushint8 %d`+`call 0x23804`'
                          % (bodies[f][i], pairs[len(prefix)][0],
                             pairs[len(prefix)][1]))
            i += 3
        ev = ('0x%05X `initstack[0,0]`；' % f + '；'.join(prefix)
              + '；0x%05X `pushglobal %d` + `pushint8 1` + 0x%05X `%s` + `jmpcond`（%s 时才执行下面一段）'
              % (d['gate_pc'], d['gate'], d['eq_pc'], d['cmp'],
                 'g%d %s 1' % (d['gate'], cmp_txt))
              + '；0x%05X `syscall 112` TextColor(%d,%d,%d,%d)'
              % (d['color_pc'], d['win'], d['color'][0], d['color'][1],
                 d['color'][2])
              + '；0x%05X `syscall 111` TextClear(%d)' % (d['clear_pc'], d['win'])
              + '；0x%05X `syscall 123` TextPrint(%d, g%d)'
              % (d['print_pc'], d['win'], d['txtglob'])
              + '；0x%05X `pushint8 %d` + 0x%05X `popglobal %d`'
              % (d['state_pc_push'], d['newstate'], d['state_pc'], d['gate'])
              + ('；0x%05X `pushint8 %d` + 0x%05X `popglobal 101`（当前活动窗口）'
                 % (d['active_pc_push'], d['active'], d['active_pc'])
                 if d['active'] is not None else '')
              + '；0x%05X %s' % (d['tail_pc'],
                                 '`pushtrue`+`popglobal 251`（窗口可见）' if mode == '显示'
                                 else '`pushfalse`+`popglobal 251`（窗口不可见）')
              + '；`ret`。')
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': ('`g101` 在章体里的具体用法（125 个读点，取 `0x14450D` 第一处）与 '
                            '`TextPrint` 第 2 实参（= `g95..g100`）的含义未定；'
                            '`g251` 只有本族 6 个显示版读，语义按「窗口已显示闩锁」记，未证'),
                   'pairs': pairs, 'win': d['win'], 'tail': d['tail']}
        # 补上另一半的交叉引用
        if other:
            out[fn]['other'] = other
            out[other]['other'] = fn

    res = {
        'schema': 'fvp-script-purposes-textwindow/1',
        'source': 'iroseka.hcb（0x52F3B..0x53368 那一族）',
        'rule': ('template: initstack[0,0] + 4x(pushint16 prim/pushint8 draw/call 0x23804) '
                 '+ pushglobal G/pushint8 1/(eq|neq)/jmpcond + TextColor(112)/TextClear(111)/'
                 'TextPrint(123) + popglobal G [+ popglobal 101] + tail (g251 true|false) + ret/ret'),
        'count': len(out),
        'windows': sorted({v['win'] for v in out.values()}),
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-purposes-textwindow.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('count') != res['count']:
            print('check: FAIL count %r -> %r' % (old.get('count'), res['count']))
            return 1
        print('check: OK（文本窗口族 %d 条，窗口 %r）'
              % (res['count'], res['windows']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('text-window family: %d 条，窗口 %r' % (res['count'], res['windows']))
    for k, v in out.items():
        print('  %s  %s' % (k, v['purpose'][:120]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())