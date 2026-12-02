#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-asset-multistate-family.py —— 「素材 N 态切换」包装的 A 级结论。

第 240 轮。这一类是第 239 轮两分支族的**多态版**（样本 `0x7852A`，三态）：

```
initstack[1,0]
pushstack 254 / pushint8 1 / eq / jmpcond <下一分支>      ; arg1 == 1 ⇒ 块1
  <块1：装载 cut_e01_10 到 prim 480 + 淡入/移动>
jmp <END>
pushstack 254 / pushint8 2 / eq / jmpcond <下一分支>      ; arg1 == 2 ⇒ 块2
  <块2：装载 cut_e01_20 …>
jmp <END>
pushstack 254 / pushint8 3 / eq / jmpcond <下一分支>      ; arg1 == 3 ⇒ 块3
  <块3：装载 cut_e01_30 到 prim 481 + 隐藏 480>
jmp <END>
pushstack 254 / pushint8 1 / neg / eq / jmpcond <下一分支> ; arg1 == -1 ⇒ 块4（复位）
  <块4：0x3F389(481,255,0,700,…)>
jmp <END>
<默认块：其它 arg1 值 ⇒ 0x3F389(480,255,0,700,…)>
END: ret / ret
```

判据（不匹配就不收）：
  - `initstack[1,0]`；块数 = 守卫数，**每块都以 `jmp END` 收尾**（最后一块是默认块，以 `ret` 收尾）；
  - 每个块都是**纯字面量 call/syscall 序列**（`add/sub/mul/div/neg` 只在整数字面量上折叠；
    `bool`/`int` 分开渲染）；块内再出现分支就整条不收；
  - 状态码互不相同且 ⊆ {-1,0,1,2,3,4,5}；函数体 ≤ 400 条指令；
  - 每块最多 1 个 `pushstring`（= 该态的素材名），默认块可以没有。

输出 `ref/script-purposes-multistate.json`（confidence=A）。

用法：
  python scripts/extract-asset-multistate-family.py
  python scripts/extract-asset-multistate-family.py --check
"""
import argparse
import bisect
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
ZERO = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
CMDS = os.path.join(ROOT, 'ref', 'cmd_table.json')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
OUT = os.path.join(ROOT, 'ref', 'script-purposes-multistate.json')

LIT = ('pushint8', 'pushint16', 'pushint32', 'pushfalse', 'pushtrue')
ALLOW = set(LIT) | {'pushstack', 'pushglobal', 'pushtemp', 'pushstring',
                    'call', 'syscall', 'ret', 'ret2', 'jmp', 'jmpcond',
                    'eq', 'add', 'sub', 'mul', 'div', 'neg', 'initstack',
                    'copystack', 'popglobal'}
KEYS_OK = {-1, 0, 1, 2, 3, 4, 5}
MAX_INSTR = 400


def lit(name, args):
    if name == 'pushfalse':
        return (False, 'bool')
    if name == 'pushtrue':
        return (True, 'bool')
    return (args[0], 'int')


def show(v, kind):
    if kind == 'int':
        return str(v)
    if kind == 'bool':
        return 'true' if v else 'false'
    return repr(v)


def decode_block(body, ins, cmds):
    items, stack = [], []
    for p in body:
        n, ar = ins[p][1], ins[p][2]
        if n not in ALLOW:
            return None
        if n in LIT:
            stack.append(lit(n, ar))
        elif n == 'neg':
            v, k = stack.pop()
            stack.append((-v, 'int') if k == 'int' else (None, 'int'))
        elif n in ('add', 'sub', 'mul', 'div'):
            b, bk = stack.pop()
            a, ak = stack.pop()
            if ak == 'int' and bk == 'int' and not (n == 'div' and b == 0):
                stack.append(({'add': a + b, 'sub': a - b, 'mul': a * b,
                               'div': a // b}[n], 'int'))
            else:
                stack.append((None, 'int'))
        elif n in ('pushstack', 'pushglobal', 'pushtemp', 'pushstring',
                   'copystack'):
            stack.append((ar[0], 'str') if n == 'pushstring'
                         else (None, 'int'))
        elif n == 'call':
            if any(v is None for v in stack):
                return None
            items.append((p, '0x%05X' % ar[0], [show(v, k) for v, k in stack]))
            stack = []
        elif n == 'syscall':
            if any(v is None for v in stack):
                return None
            cid = ar[0]
            nm = (cmds.get(cid) or {}).get('name') or ('id%d' % cid)
            items.append((p, nm, [show(v, k) for v, k in stack]))
            stack = []
        elif n in ('jmp', 'jmpcond'):
            return None
        elif n in ('ret', 'ret2'):
            # 默认块以 END 的 `ret` 收尾：到这里就结束（后面的 `ret` 是补齐字节）
            return items or None
    if not items:
        return None
    return items


def fmt(items):
    return '、'.join('`%s(%s)`' % (name, ', '.join(argv))
                     for _p, name, argv in items)


def find_guards(body, ins):
    out = []
    for i in range(1, len(body) - 3):
        if (ins[body[i]][1] == 'pushstack' and ins[body[i]][2] == [254]
                and ins[body[i + 1]][1] == 'pushint8'
                and ins[body[i + 2]][1] == 'eq'
                and ins[body[i + 3]][1] == 'jmpcond'):
            out.append((i, 4, ins[body[i + 1]][2][0]))
        elif (i + 4 < len(body)
              and ins[body[i]][1] == 'pushstack' and ins[body[i]][2] == [254]
              and ins[body[i + 1]][1] == 'pushint8'
              and ins[body[i + 2]][1] == 'neg'
              and ins[body[i + 3]][1] == 'eq'
              and ins[body[i + 4]][1] == 'jmpcond'):
            out.append((i, 5, -ins[body[i + 1]][2][0]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    bodies = {}
    for p, f in zip(pcs, owner):
        bodies.setdefault(f, []).append(p)
    cmds = {int(r['id']): r for r in
            json.load(io.open(CMDS, encoding='utf-8'))}
    funcs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    known = {r['fn']: r for r in funcs}
    # 零调用桶里也有同族成员（如 cut_* 包装的未被引用语句），一并纳入
    if os.path.isfile(ZERO):
        for r in json.load(io.open(ZERO, encoding='utf-8'))['functions']:
            known.setdefault(r['fn'], r)
    human_a = {k for k, v in json.load(
        io.open(PURPOSES, encoding='utf-8'))['purposes'].items()
        if v.get('confidence') == 'A'}

    out = {}
    for fn, rec in known.items():
        if fn in human_a:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        if not body or len(body) > MAX_INSTR:
            continue
        if ins[body[0]][1] != 'initstack' or ins[body[0]][2] != [1, 0]:
            continue
        gs = find_guards(body, ins)
        if len(gs) < 2:
            continue
        keys = [k for _i, _w, k in gs]
        if len(set(keys)) != len(keys) or not set(keys) <= KEYS_OK:
            continue
        rets = [p for p in body if ins[p][1] == 'ret']
        if not rets:
            continue
        end_pc = rets[0]
        # 每块：guard 尾部之后 →（i < 末块）下一个 `jmp END`；末块 → 直到 END 的 `ret`
        blocks, has_jmp = [], []
        ok = True
        for gi, (idx, width, k) in enumerate(gs):
            start_i = idx + width
            jm = None
            for j in range(start_i, len(body)):
                if ins[body[j]][1] == 'jmp':
                    if ins[body[j]][2] == [end_pc]:
                        jm = j
                    break
                if ins[body[j]][1] in ('ret', 'ret2'):
                    break
            stop = jm if jm is not None else next(
                j for j in range(start_i, len(body))
                if ins[body[j]][1] in ('ret', 'ret2'))
            items = decode_block(body[start_i:stop], ins, cmds)
            if items is None:
                ok = False
                break
            blocks.append((k, items))
            has_jmp.append(jm is not None)
        if not ok:
            continue
        # 默认块：只有「末块以 jmp END 收尾」时才有（如 0x7852A 的 arg1 == -1 之后）
        last_jm = None
        for j, p in enumerate(body):
            if ins[p][1] == 'jmp' and ins[p][2] == [end_pc]:
                last_jm = j
        dflt = None
        if has_jmp and has_jmp[-1]:
            dflt = decode_block(body[last_jm + 1:], ins, cmds)
            if dflt is None:
                continue
        # 每块最多 1 个 pushstring
        strings = []
        for k, items in blocks:
            ss = [v for _p, _n, argv in items for v in argv
                  if v.startswith("'")]
            if len(ss) > 1:
                ok = False
            strings += ss
        if not ok or not strings:
            continue
        # 族签名：第一个块里必须有一次 `call 0x2354B` 且第 2 个实参是字符串（装载素材）
        first = blocks[0][1]
        if not any(nm == '0x2354B' and len(av) >= 2 and av[1].startswith("'")
                   for _p, nm, av in first):
            continue
        if not ok or not strings:
            continue
        # 族签名：第一个块里必须有一次 `call 0x2354B` 且第 2 个实参是字符串（装载素材）
        first = blocks[0][1]
        if not any(nm == '0x2354B' and len(av) >= 2 and av[1].startswith("'")
                   for _p, nm, av in first):
            continue
        base = strings[0].strip("'")
        parts = ['`arg1 == %d` → %s' % (k, fmt(items)) for k, items in blocks]
        purpose = ('**素材 `%s` 的切换包装**（`arg1` = 状态码，%d 个分支）：%s%s。'
                   % (base, len(blocks), '；'.join(parts),
                      '；其它 → ' + fmt(dflt) if dflt else ''))
        ev = ('0x%05X `initstack[1,0]`；' % f
              + '；'.join('分支 `arg1 == %d`：%s'
                          % (k, '；'.join('0x%05X `%s(%s)`' % (p, nm, ', '.join(av))
                                         for p, nm, av in items))
                          for k, items in blocks)
              + ('；默认块（其余 arg1）：%s'
                 % '；'.join('0x%05X `%s(%s)`' % (p, nm, ', '.join(av))
                             for p, nm, av in dflt) if dflt else '')
              + '；END 0x%05X `ret`。' % end_pc)
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': None, 'keys': keys,
                   'assets': [s.strip("'") for s in strings]}

    res = {
        'schema': 'fvp-script-purposes-multistate/1',
        'source': 'iroseka.hcb（0x7852A.. 一带的「素材 N 态切换」包装）',
        'rule': ('initstack[1,0] + >=2 dispatch guards (pushstack 254/pushint8 k[/neg]/eq/jmpcond) '
                 'with distinct keys in {-1..5}; each block ends with jmp END and is a pure '
                 'literal call/syscall sequence; last block = default; <=400 instrs; <=1 string '
                 'per block'),
        'count': len(out),
        'assets': sorted({a for v in out.values() for a in v['assets']}),
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing %s' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('count') != res['count']:
            print('check: FAIL count %r -> %r' % (old.get('count'), res['count']))
            return 1
        print('check: OK（N 态素材包装 %d 条，素材 %d 个）'
              % (res['count'], len(res['assets'])))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('multistate asset family: %d 条，素材 %d 个'
          % (res['count'], len(res['assets'])))
    for k, v in list(out.items())[:8]:
        print('  %s  %s' % (k, v['purpose'][:140]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())