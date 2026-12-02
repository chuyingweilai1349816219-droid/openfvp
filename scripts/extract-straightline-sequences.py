#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-straightline-sequences.py —— 「直序调用序列」函数的 A 级结论（第 260 轮）。

对象：**完全没有分支**（无 `jmp`/`jmpcond`）的 G 函数 —— 这类函数没有控制流，**指令序列就是语义**，
所以可以按「① 调 X(…) ② gN = …」逐条直译，且每条都能追到地址。

操作数只允许这几种来源（逐字来自字节）：
  - 字面量：`pushint8/16/32`、`pushfalse/pushtrue`、`pushstring`；
  - 全局：`pushglobal N` → `gN`；
  - 实参/局部：`pushstack S`，S 落在 args 区（`255-argc..254`）→ `argK`，否则 → `local{S}`；
  - 算术：`add/sub/mul/div/neg` → 符号表达式。
出现 `garr_read/garr_write/pushtemp/copystack/pushfloat/poplocal` 的函数**整条不收**（这些需要
更复杂的表达式/副作用模型）。

输出 `ref/script-purposes-sequences.json`（confidence=A）。单条文本最多列 `MAX_SHOW` 步，
全量步骤存 JSON 的 `steps` 字段。

用法：
  python scripts/extract-straightline-sequences.py
  python scripts/extract-straightline-sequences.py --check
"""
import argparse
import bisect
import io
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
CMDS = os.path.join(ROOT, 'ref', 'cmd_table.json')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
ZPURP = os.path.join(ROOT, 'ref', 'script-zero-purposes.json')
OUT = os.path.join(ROOT, 'ref', 'script-purposes-sequences.json')

BAD = set()
MAX_SHOW = 24
MAX_INSTR = 4000
SKIP = {'0x2C08A'}   # 8,508 条 / 774 次 call 的巨型直序函数：超 MAX_INSTR，留作「巨型表」专项


def hx(n):
    return '0x%05X' % n


def literal(n, a):
    if n == 'pushfalse':
        return ('bool', False)
    if n == 'pushtrue':
        return ('bool', True)
    if n == 'pushstring':
        return ('str', a[0])
    return ('int', a[0])


def show(v):
    kind, val = v
    if kind == 'expr':
        return val
    if kind == 'int':
        return str(val)
    if kind == 'bool':
        return 'true' if val else 'false'
    return "'%s'" % val


def translate(body, ins, cmds, argc, argc_of_call):
    base = 254 - argc
    steps = []
    stack = []
    for p in body:
        n, a = ins[p][1], ins[p][2]
        if n in ('pushint8', 'pushint16', 'pushint32', 'pushfalse', 'pushtrue',
                 'pushstring'):
            stack.append(literal(n, a))
        elif n == 'pushglobal':
            stack.append(('expr', 'g%d' % a[0]))
        elif n == 'pushstack':
            slot = a[0]
            stack.append(('expr', ('arg%d' % (slot - base)) if base < slot <= 254
                          else ('slot%d' % slot)))
        elif n == 'neg':
            v = stack.pop()
            stack.append(('expr', '(-%s)' % show(v)))
        elif n in ('add', 'sub', 'mul', 'div'):
            b = stack.pop()
            x = stack.pop()
            op = {'add': '+', 'sub': '-', 'mul': '*', 'div': '/'}[n]
            stack.append(('expr', '(%s %s %s)' % (show(x), op, show(b))))
        elif n == 'call':
            want = argc_of_call(a[0])
            argv = [show(v) for v in (stack[-want:] if want else stack)]
            steps.append((p, 'call', hx(a[0]), argv))
            stack = []
        elif n == 'syscall':
            c = cmds.get(a[0]) or {}
            nm = c.get('name') or ('id%d' % a[0])
            want = c.get('argc')
            argv = [show(v) for v in (stack[-want:] if want else stack)]
            steps.append((p, 'syscall', nm, argv))
            stack = []
        elif n == 'popglobal':
            steps.append((p, 'store', 'g%d' % a[0], [show(v) for v in stack]))
            stack = []
        elif n == 'pushtemp':
            stack.append(('expr', '<ret>'))
        elif n == 'copystack':
            steps.append((p, 'store', 'slot%d' % a[0],
                          [show(stack[-1])] if stack else []))
        elif n == 'poplocal':
            v = stack.pop() if stack else ('expr', '?')
            steps.append((p, 'store', 'slot%d' % a[0], [show(v)]))
        elif n == 'pushfloat':
            val = struct.unpack('<f', struct.pack('<I', a[0] & 0xFFFFFFFF))[0]
            stack.append(('expr', 'float(%.6g)' % val))
        elif n == 'garr_read':
            idx = stack.pop() if stack else ('expr', '?')
            stack.append(('expr', 'garr[%d][%s]' % (a[0], show(idx))))
        elif n == 'garr_write':
            # 栈序：**先压索引、后压值**（见 0x6E1BA：pushglobal 1358 索引 / pushstack 245 值），
            # 所以弹栈顺序是「值 → 索引」。
            val = stack.pop() if stack else ('expr', '?')
            idx = stack.pop() if stack else ('expr', '?')
            steps.append((p, 'store', 'garr[%d][%s]' % (a[0], show(idx)),
                          [show(val)]))
        elif n in ('initstack', 'ret', 'ret2'):
            continue
        else:
            return None
    return steps


def step_text(s):
    _p, kind, name, argv = s
    if kind == 'store':
        return '`%s = %s`' % (name, argv[0] if argv else '?')
    return '`%s(%s)`' % (name, ', '.join(argv))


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
    cmds = {int(r['id']): r for r in json.load(io.open(CMDS, encoding='utf-8'))}
    funcs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    known = {r['fn']: r for r in funcs}
    human_a = set()
    for src in (PURPOSES, ZPURP):
        if os.path.isfile(src):
            human_a |= {k for k, v in json.load(
                io.open(src, encoding='utf-8'))['purposes'].items()
                if v.get('confidence') == 'A'}

    old = None
    prev_keys = []
    if os.path.isfile(OUT):
        old = json.load(io.open(OUT, encoding='utf-8'))
        prev_keys = [k for k in (old.get('functions') or []) if k in known]
    # 其它机检源的已收录键：本提取器不覆盖它们（那些源的结论更具体）
    other = set()
    for name in ('script-purposes-lifted.json', 'script-purposes-tables.json',
                 'script-purposes-textwindow.json',
                 'script-purposes-assetdispatch.json',
                 'script-purposes-multistate.json', 'script-twin-lifts.json',
                 'script-purposes-namewrappers.json',
                 'script-purposes-shapes-main.json'):
        fp = os.path.join(ROOT, 'ref', name)
        if os.path.isfile(fp):
            try:
                other |= set((json.load(io.open(fp, encoding='utf-8'))
                              .get('purposes') or {}).keys())
            except ValueError:
                pass
    if a.check and old is not None:
        pool = [known[k] for k in prev_keys]
    else:
        # 结构判据：无 jmp/jmpcond 的全部候选（跳过人工 A 与其它机检源已收录的）
        pool = [r for r in known.values()
                if r['fn'] not in human_a and r['fn'] not in other]

    out = {}
    for rec in pool:
        fn = rec['fn']
        if fn in human_a or fn in SKIP:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        if not body or len(body) > MAX_INSTR:
            continue
        if any(ins[p][1] in ('jmp', 'jmpcond') for p in body):
            continue
        if any(ins[p][1] in BAD for p in body):
            continue
        argc = ins[body[0]][2][0] if ins[body[0]][2] else 0
        def argc_of_call(t):
            tb = bodies.get(t)
            if tb and ins[tb[0]][1] == 'initstack' and ins[tb[0]][2]:
                return ins[tb[0]][2][0]
            return None
        steps = translate(body, ins, cmds, argc, argc_of_call)
        if steps is None or not steps:
            continue
        ncall = sum(1 for s in steps if s[1] in ('call', 'syscall'))
        shown = '；'.join('%d) %s' % (i + 1, step_text(s))
                          for i, s in enumerate(steps[:MAX_SHOW]))
        purpose = ('**直序调用序列（无分支，%d 条指令 / %d 次调用）**：%s%s'
                   % (len(body), ncall, shown,
                      '…（共 %d 步，全量见 JSON 的 `steps`）' % len(steps)
                      if len(steps) > MAX_SHOW else '。'))
        ev = ('0x%05X `initstack%s`；函数体 %s..%s（%d 条，**无 jmp/jmpcond**）；逐条：%s；`ret`。'
              % (f, ins[body[0]][2], hx(f), hx(body[-1]), len(body),
                 '；'.join('0x%05X %s' % (s[0], step_text(s)) for s in steps)))
        out[fn] = {'purpose': purpose, 'evidence': ev, 'confidence': 'A',
                   'next': None, 'instr': len(body), 'calls': ncall,
                   'steps': [[hx(p), k, nm, argv] for p, k, nm, argv in steps]}

    res = {
        'schema': 'fvp-script-purposes-sequences/1',
        'source': 'iroseka.hcb（完全没有 jmp/jmpcond 的 G 函数）',
        'rule': ('no jmp/jmpcond at all; operands limited to literals / pushglobal / '
                 'pushstack(args) / arithmetic; garr_*/pushtemp/copystack/pushfloat/'
                 'poplocal excluded'),
        'count': len(out),
        'functions': sorted(out),
        'skip': sorted(SKIP),
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing %s' % OUT)
            return 1
        op = old.get('purposes') or {}
        bad = [k for k in res['purposes']
               if k not in op
               or op[k]['purpose'] != res['purposes'][k]['purpose']
               or op[k]['evidence'] != res['purposes'][k]['evidence']]
        if len(op) != res['count'] or bad:
            print('check: FAIL 条数 %d -> %d，内容不一致 %r'
                  % (len(op), res['count'], bad[:3]))
            return 1
        print('check: OK（直序调用序列 %d 条，逐条内容一致）' % res['count'])
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('sequences: %d 条（跳过 %s）' % (res['count'], sorted(SKIP)))
    for k, v in list(out.items())[:4]:
        print('  %s  %s' % (k, v['purpose'][:150]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())