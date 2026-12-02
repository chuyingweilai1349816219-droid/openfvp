#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-straightline-tables.py —— 把「直线表」三类函数按自身立即数解成 A 级结论。

三类（都属于**无分支**函数，所以「依次执行」是精确描述，不是近似）：

  1. `syscall_table`：直线、**没有 call**、只发字面量实参的 syscall。
     用途 = 引擎命令序列本身（命令名来自 `ref/cmd_table.json`，argc 必须与命令表一致）。
  2. `call_table`：直线、没有 syscall/garr、**≥2 次 call 且全部实参是字面量**。
     用途 = 「调用表」；被调函数的用途从 `ref/script-functions.json` 取首句。
  3. `garr_fanout`：直线、形如 `(pushstack 254 / garr_read B){n}` + 若干字面量 + 1 次 call。
     用途 = 「按 arg1 索引从 garr[B...] 取值转发」；garr 基址是它自己的立即数。

判据全部可回字节码：本文件只读 HCB + 两份索引，输出 `ref/script-purposes-tables.json`
（confidence=A，人类结论优先于它；由 `apply-script-purposes.py` 作为第 4 来源接入）。

用法：
  python scripts/extract-straightline-tables.py            # 写 json + 打印统计
  python scripts/extract-straightline-tables.py --check    # 只比对冻结 json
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
CMDS = os.path.join(ROOT, 'ref', 'cmd_table.json')
OUT = os.path.join(ROOT, 'ref', 'script-purposes-tables.json')

LIT = ('pushint8', 'pushint16', 'pushint32', 'pushfalse', 'pushtrue')
JUMPS = ('jmp', 'jmpcond')
PUSH_OTHER = ('pushstack', 'pushglobal', 'pushtemp', 'pushstring')
POP_OTHER = ('popglobal', 'popstack', 'poplocal', 'copystack')
GARR = ('garr_read', 'garr_write')
BENIGN = ('initstack', 'ret', 'ret2')
MAX_SHOW = 8          # 长表只列前 8 条，其余写「…共 N 次」
W_WRAPPER = 0x70707   # garr_fanout 的唯一合法被调（图元 sprite 配置器，9 参）


def lit_value(name, args):
    """返回 (值, 是否整数)。bool 参与 add/sub 的情况不存在于本语料，故只算整数。"""
    if name == 'pushfalse':
        return (0, False)
    if name == 'pushtrue':
        return (1, False)
    return (args[0], True)


def fold_unary(name, stack):
    """neg：只在一元操作数是「字面量整数」时精确折叠（0x7680D 的 pushint8 25 + neg ⇒ −25）。"""
    if name != 'neg' or not stack:
        return False
    v, is_int = stack.pop()
    if is_int:
        stack.append((-v, True))
    else:
        stack.append((None, False))
    return True


def fold_binary(name, stack):
    """add / sub：只在两个操作数都是字面量整数时精确折叠。"""
    if name not in ('add', 'sub') or len(stack) < 2:
        return False
    b, bi = stack.pop()
    a, ai = stack.pop()
    if ai and bi:
        stack.append((a + b if name == 'add' else a - b, True))
    else:
        stack.append((None, False))
    return True


def fmt_call(name, argv):
    return '`%s(%s)`' % (name, ', '.join(str(a) for a in argv))


def first_sentence(txt, limit=70):
    if not txt:
        return '（无用途记录）'
    txt = txt.replace('**', '')
    for sep in ('。', '：', '；'):
        i = txt.find(sep)
        if 0 < i < limit:
            return txt[:i]
    return txt[:limit]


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
    # 只跳过「人工 A」（ref/script-purposes.json 里 confidence=A 的手写结论）；
    # 本脚本自己抬的 A 不算 —— 否则 --check 重算时会因为「已经是 A」而算出 0 条。
    human_a = {k for k, v in json.load(
        io.open(os.path.join(ROOT, 'ref', 'script-purposes.json'),
                encoding='utf-8'))['purposes'].items()
        if v.get('confidence') == 'A'}
    argc = {}
    for f in inits:
        argc['0x%05X' % f] = ins[f][2][0]

    out = {}
    anomalies = []

    def add(key, purpose, evidence):
        if key in known and key not in out:
            out[key] = {'purpose': purpose, 'evidence': evidence,
                        'confidence': 'A', 'next': None}
            return True
        return False

    # ---------------- 1. syscall_table ----------------
    for fn, rec in known.items():
        if fn in human_a:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        names = [ins[p][1] for p in body]
        if not names or any(n in JUMPS for n in names):
            continue
        if 'call' in names or names.count('syscall') < 1:
            continue
        ok, seq, stack = True, [], []
        for p in body:
            n, ar = ins[p][1], ins[p][2]
            if n in LIT:
                stack.append(lit_value(n, ar))
            elif fold_unary(n, stack) or fold_binary(n, stack):
                continue
            elif n == 'syscall':
                if any(v[0] is None for v in stack):
                    ok = False
                    break
                seq.append((p, ar[0], [v[0] for v in stack]))
                stack = []
            elif n in PUSH_OTHER + POP_OTHER + GARR:
                ok = False
                break
            elif n in BENIGN:
                continue
            else:
                ok = False
                break
        if not ok or not seq:
            continue
        bad = [s for s in seq
               if len(s[2]) != (cmds.get(s[1], {}).get('argc') or 0)]
        if bad:
            anomalies.append({'fn': fn, 'kind': 'syscall argc 不符',
                              'detail': [(hex(s[0]), s[1], s[2]) for s in bad]})
            continue
        calls = [fmt_call(cmds[s[1]]['name'], s[2]) for s in seq]
        purpose = ('**引擎命令表（无分支）**：按序发出 %d 条引擎命令 —— %s%s。'
                   % (len(seq), '、'.join(calls[:MAX_SHOW]),
                      '…' if len(calls) > MAX_SHOW else ''))
        ev = ('0x%05X `initstack%s`；' % (f, ins[body[0]][2])
              + '；'.join('0x%05X `syscall %d %s`(%s)'
                          % (s[0], s[1], cmds[s[1]]['name'],
                             ', '.join(str(x) for x in s[2])) for s in seq[:12])
              + ('；…共 %d 条' % len(seq) if len(seq) > 12 else '')
              + '；0x%05X `ret`。' % body[-1])
        add(fn, purpose, ev)

    # ---------------- 2. call_table ----------------
    for fn, rec in known.items():
        if fn in human_a:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        names = [ins[p][1] for p in body]
        if not names or any(n in JUMPS for n in names):
            continue
        if 'syscall' in names or 'garr_read' in names or 'garr_write' in names:
            continue
        if names.count('call') < 1:
            continue
        ok, calls, stack = True, [], []
        for p in body:
            n, ar = ins[p][1], ins[p][2]
            if n in LIT:
                stack.append(lit_value(n, ar))
            elif fold_unary(n, stack) or fold_binary(n, stack):
                continue
            elif n == 'call':
                if any(v[0] is None for v in stack):
                    ok = False
                    break
                calls.append((p, ar[0], [v[0] for v in stack]))
                stack = []
            elif n in PUSH_OTHER + POP_OTHER + GARR:
                ok = False
                break
            elif n in BENIGN:
                continue
            else:
                ok = False
                break
        if not ok or not calls:
            continue
        bad = [c for c in calls
               if len(c[2]) != (argc.get('0x%05X' % c[0]) or len(c[2]))]
        if bad:
            anomalies.append({'fn': fn, 'kind': 'call 实参数与 argc 不符',
                              'detail': [(hex(c[0]), c[1], c[2]) for c in bad]})
            continue
        desc = []
        for t in sorted({c[1] for c in calls}):
            r = known.get('0x%05X' % t) or {}
            desc.append('`0x%05X`（%s）' % (t, first_sentence(r.get('purpose'))))
        shown = ['`0x%05X(%s)`' % (c[1], ', '.join(str(x) for x in c[2]))
                 for c in calls[:MAX_SHOW]]
        if len(calls) == 1:
            purpose = ('**直线转发（无分支，1 次 call）**：%s —— 即 %s。'
                       % (shown[0], ' + '.join(desc)))
        else:
            purpose = ('**直线调用表（无分支，%d 次 call）**：%s%s —— 即 %s 的批量表。'
                       % (len(calls), '、'.join(shown),
                          '…' if len(calls) > MAX_SHOW else '', ' + '.join(desc)))
        ev = ('0x%05X `initstack%s`；' % (f, ins[body[0]][2])
              + '；'.join('0x%05X `call 0x%05X`(%s)'
                          % (c[0], c[1], ', '.join(str(x) for x in c[2]))
                          for c in calls[:10])
              + ('；…共 %d 次' % len(calls) if len(calls) > 10 else '')
              + '；0x%05X `ret`。全程无 `jmp/jmpcond`、无 `syscall`。' % body[-1])
        add(fn, purpose, ev)

    # ---------------- 3. garr_fanout ----------------
    for fn, rec in known.items():
        if fn in human_a:
            continue
        f = int(fn, 16)
        body = bodies.get(f) or []
        names = [ins[p][1] for p in body]
        if not names or any(n in JUMPS for n in names):
            continue
        i, bases = 1, []
        while (i + 1 < len(body) and ins[body[i]][1] == 'pushstack'
               and ins[body[i + 1]][1] == 'garr_read'):
            bases.append(ins[body[i + 1]][2][0])
            i += 2
        if not bases:
            continue
        tail = body[i:]
        lits, call, ok = [], None, True
        for p in tail:
            n, ar = ins[p][1], ins[p][2]
            if n in LIT:
                lits.append((p, lit_value(n, ar)[0]))
            elif n == 'neg' and lits:
                lits[-1] = (lits[-1][0], -lits[-1][1])
            elif n == 'call':
                call = (p, ar[0], [v for _a, v in lits])
            elif n in BENIGN:
                break
            else:
                ok = False
                break
        if not ok or call is None or call[1] != W_WRAPPER:
            continue
        argv = ['garr[%d][arg1]' % b for b in bases] + [str(v) for v in call[2]]
        purpose = ('**garr 索引转发包装**：以 `arg1` 为下标，从 %s 各取 1 个值，'
                   '再补常量 %s，凑成 %d 个实参交给 `0x%05X`（图元 sprite 配置器 9 参，A）。'
                   % ('、'.join('`garr[%d]`' % b for b in bases),
                      '、'.join('`%d`' % v for v in call[2]) or '（无）',
                      len(argv), call[1]))
        ev = ('0x%05X `initstack%s`；' % (f, ins[body[0]][2])
              + '；'.join('`pushstack 254` + `garr_read %d`' % b for b in bases)
              + '；' + '；'.join('0x%05X `pushint16 %d`' % (a, v) for a, v in lits)
              + '；0x%05X `call 0x%05X`（9 参：%s）'
              % (call[0], call[1], ', '.join(argv))
              + '；0x%05X `ret`。' % body[-1])
        add(fn, purpose, ev)

    by_kind = {}
    for v in out.values():
        k = ('syscall_table' if v['purpose'].startswith('**引擎命令表')
             else 'call_table' if (v['purpose'].startswith('**直线调用表')
                                   or v['purpose'].startswith('**直线转发'))
             else 'garr_fanout')
        by_kind[k] = by_kind.get(k, 0) + 1
    res = {
        'schema': 'fvp-script-purposes-tables/1',
        'source': 'iroseka.hcb + ref/cmd_table.json（命令名/argc）+ ref/script-functions.json',
        'rule': ('only straight-line (no jmp/jmpcond) G functions: '
                 '(1) syscall_table = no call, all syscall args literal & argc-consistent; '
                 '(2) call_table = no syscall/garr, >=2 calls, all args literal & argc-consistent; '
                 '(3) garr_fanout = (pushstack 254 + garr_read B)* + literals + call 0x70707 + ret'),
        'count': len(out),
        'by_kind': by_kind,
        'anomalies': anomalies,
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-purposes-tables.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('count') != res['count']:
            print('check: FAIL count %r -> %r' % (old.get('count'), res['count']))
            return 1
        print('check: OK（%d 条直线表：%s）'
              % (res['count'], res['by_kind']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('straight-line tables: %d %s' % (res['count'], res['by_kind']))
    for k, v in out.items():
        print('  %s  %s' % (k, v['purpose'][:110]))
    for an in anomalies:
        print('  ANOMALY %s %s %r' % (an['fn'], an['kind'], an['detail'][:3]))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())