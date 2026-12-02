#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-asset-dispatch-family.py —— 「素材显示/隐藏」两分支包装的 A 级结论。

第 239 轮。这一类（`0x78E5A..` 一带）的形状：

```
initstack[1,0]
pushstack 254 / pushint8 1 / eq / jmpcond <ELSE>      ; arg1 == 1 ⇒ 显示块
  <显示块：纯字面量实参的 call / syscall 序列>
jmp <END>
ELSE: pushstack 254 / pushint8 0 / eq / jmpcond <END> ; arg1 == 0 ⇒ 收块
  <收块：纯字面量实参的 call / syscall 序列>
END: ret / ret
```

两个块都要求「除了压栈/取用、`add/sub/mul/div/neg` 在字面量上的精确折叠、`call`/`syscall`、
`ret` 之外没有别的指令」——否则控制流会让「按序执行」这句话失真，一律不收。
`pushstring` 必须**恰好 1 个**（那就是素材名），它前面最近的 `pushint16` 是 prim。

输出 `ref/script-purposes-assetdispatch.json`（confidence=A，人类结论优先）。

用法：
  python scripts/extract-asset-dispatch-family.py
  python scripts/extract-asset-dispatch-family.py --check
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
OUT = os.path.join(ROOT, 'ref', 'script-purposes-assetdispatch.json')

LIT = ('pushint8', 'pushint16', 'pushint32', 'pushfalse', 'pushtrue')
ALLOW = set(LIT) | {'pushstack', 'pushglobal', 'pushtemp', 'pushstring',
                    'call', 'syscall', 'ret', 'ret2', 'jmp', 'jmpcond',
                    'eq', 'add', 'sub', 'mul', 'div', 'neg', 'initstack',
                    'copystack', 'popglobal'}


def lit(name, args):
    """返回 (值, 种类)：'int' / 'bool'。`0` 与 `false` 在字节上是两种 Variant，必须分开。"""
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
    """把一个块解成 ['0xNNNNN(args)' 或 'Cmd(args)' ...]；失败返回 None。"""
    items, stack = [], []
    for p in body:
        n, ar = ins[p][1], ins[p][2]
        if n not in ALLOW:
            return None
        if n in LIT:
            stack.append(lit(n, ar))
        elif n == 'neg':
            v, kind = stack.pop()
            stack.append((-v, 'int') if kind == 'int' else (None, 'int'))
        elif n in ('add', 'sub', 'mul', 'div'):
            b, bk = stack.pop()
            a, ak = stack.pop()
            if ak == 'int' and bk == 'int' and not (n == 'div' and b == 0):
                v = {'add': a + b, 'sub': a - b, 'mul': a * b,
                     'div': a // b}[n]
                stack.append((v, 'int'))
            else:
                stack.append((None, 'int'))
        elif n in ('pushstack', 'pushglobal', 'pushtemp', 'pushstring',
                   'copystack'):
            stack.append((ar[0], 'str') if n == 'pushstring'
                         else (None, 'int'))
        elif n == 'call':
            if any(v is None for v in stack):
                return None
            tgt = ar[0]
            items.append((p, 'call', '0x%05X' % tgt,
                          [show(v, k) for v, k in stack]))
            stack = []
        elif n == 'syscall':
            if any(v is None for v in stack):
                return None
            cid = ar[0]
            name = (cmds.get(cid) or {}).get('name') or ('id%d' % cid)
            items.append((p, 'syscall', name,
                          [show(v, k) for v, k in stack]))
            stack = []
        elif n in ('ret', 'ret2', 'jmp', 'jmpcond', 'initstack', 'popglobal',
                   'eq'):
            if n in ('jmp', 'jmpcond'):
                return None   # 块内不允许再有分支
            continue
    if not items:
        return None
    return items


def fmt(items):
    out = []
    for _p, kind, name, argv in items:
        if kind == 'call':
            out.append('`%s(%s)`' % (name, ', '.join(argv)))
        else:
            out.append('`%s(%s)`' % (name, ', '.join(argv)))
    return '、'.join(out)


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
        names = [ins[p][1] for p in body]
        if len(body) < 20 or ins[body[0]][1] != 'initstack' \
                or ins[body[0]][2] != [1, 0]:
            continue
        if names.count('pushstring') != 1:
            continue
        # 两个 dispatch：pushstack 254 / pushint8 k / eq / jmpcond
        keys, disp = [], []
        for i in range(1, len(body) - 3):
            if (ins[body[i]][1] == 'pushstack' and ins[body[i]][2] == [254]
                    and ins[body[i + 1]][1] == 'pushint8'
                    and ins[body[i + 2]][1] == 'eq'
                    and ins[body[i + 3]][1] == 'jmpcond'):
                keys.append(ins[body[i + 1]][2][0])
                disp.append((i, ins[body[i + 3]][2][0]))
        if sorted(keys) != [0, 1]:
            continue
        # 显示块在第一个 dispatch 之后；它以「跳到 END 的 jmp」结束。END = 第一条 ret 的地址
        rets = [p for p in body if ins[p][1] == 'ret']
        if not rets:
            continue
        end_pc = rets[0]
        jmps = [i for i, p in enumerate(body) if ins[p][1] == 'jmp'
                and ins[p][2] == [end_pc]]
        if len(jmps) != 1:
            continue
        cut = jmps[0]
        else_at = disp[1][0]   # 第二个 dispatch 在 else 块开头
        show = decode_block(body[disp[0][0] + 4:cut], ins, cmds)
        hide = decode_block(body[else_at + 4:], ins, cmds)
        if show is None or hide is None:
            continue
        # 素材名 + prim
        sidx = next(i for i, p in enumerate(body)
                    if ins[p][1] == 'pushstring')
        asset = ins[body[sidx]][2][0]
        prim = None
        for i in range(sidx - 1, 0, -1):
            if ins[body[i]][1] == 'pushint16':
                prim = ins[body[i]][2][0]
                break
        if prim is None:
            continue
        purpose = ('**素材 `%s` 的显示 / 隐藏包装**（`arg1` 是开关，prim %d）：'
                   '`arg1 == 1` → %s；`arg1 == 0` → %s。'
                   % (asset, prim, fmt(show), fmt(hide)))
        ev = ('0x%05X `initstack[1,0]`；0x%05X `pushstack 254`+`pushint8 1`+`eq`+'
              '`jmpcond 0x%05X`（arg1 != 1 时跳到收块）；**显示块**：%s；'
              '0x%05X `jmp 0x%05X`；**收块**（0x%05X 起，`arg1 == 0` 才执行）：%s；`ret`。'
              % (f, body[1], disp[0][1],
                 '；'.join('0x%05X `%s(%s)`' % (p, name, ', '.join(argv))
                          for p, _k, name, argv in show),
                 body[cut], end_pc, body[else_at],
                 '；'.join('0x%05X `%s(%s)`' % (p, name, ', '.join(argv))
                          for p, _k, name, argv in hide)))
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': None, 'asset': asset, 'prim': prim}

    res = {
        'schema': 'fvp-script-purposes-assetdispatch/1',
        'source': 'iroseka.hcb（0x78E5A.. 一带的两分支「素材显示/隐藏」包装）',
        'rule': ('initstack[1,0] + 2x(pushstack 254/pushint8 k/eq/jmpcond) with keys {1,0}, '
                 'exactly 1 pushstring, show block ends with jmp END, both blocks are pure '
                 'literal call/syscall sequences (add/sub/mul/div folded on literals)'),
        'count': len(out),
        'assets': sorted({v['asset'] for v in out.values()}),
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-purposes-assetdispatch.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('count') != res['count']:
            print('check: FAIL count %r -> %r' % (old.get('count'), res['count']))
            return 1
        print('check: OK（素材显示/隐藏包装 %d 条，素材 %d 个）'
              % (res['count'], len(res['assets'])))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('asset dispatch family: %d 条，素材 %d 个' % (res['count'], len(res['assets'])))
    for k, v in list(out.items())[:6]:
        print('  %s  %s' % (k, v['purpose'][:130]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())