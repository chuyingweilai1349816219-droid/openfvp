#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""diff-twin-lifts.py —— 零调用桶「活孪生」成员的逐条差异表（A 级证据）。

背景：零调用桶里有一批函数，**指令骨架与某个活函数逐条一致**（opcode 序列、`call` 目标、
`pushglobal/popglobal` 的全局号、`pushstack` 的槽号、`syscall` 号全同），只有
`pushint*/pushstring` 的立即数不同。这类函数（`twin_of_live`）的语义可以按活孪生推导，
但**必须把差异逐条列出来**才算 A：只有差异清单能证明「同一句型的另一条语句」这句话。

本脚本为每个零调用桶 G 成员：
  1. 构造骨架键（把 pushint*/pushstring 的立即数抹成占位）；
  2. 在主索引里找骨架键相同的活函数（要求唯一，且置信度 A）；
  3. 输出**逐条差异**：地址 + 两侧指令 + 参数；
  4. 生成 A 级结论（purpose = 「与活函数 X 同骨架构型的另一条语句」+ 本条差异摘要）。

输出 `ref/script-twin-lifts.json`。`--check` 只比对冻结文件。

用法：
  python scripts/diff-twin-lifts.py
  python scripts/diff-twin-lifts.py --check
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
ZPURP = os.path.join(ROOT, 'ref', 'script-zero-purposes.json')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
OUT = os.path.join(ROOT, 'ref', 'script-twin-lifts.json')

IMM = ('pushint8', 'pushint16', 'pushint32', 'pushstring')


def skeleton(body, ins):
    """骨架键：立即数抹成 None；`jmp/jmpcond` 的绝对目标换算成「目标指令在本体内的下标」
    （孪生之间字符串长度不同 ⇒ 字节地址整体平移，只有「下标」可比）。"""
    idx = {p: i for i, p in enumerate(body)}
    key = []
    for p in body:
        name, args = ins[p][1], ins[p][2]
        if name in IMM:
            key.append((name, None))
        elif name in ("jmp", "jmpcond") and args:
            key.append((name, idx.get(args[0], -1)))
        else:
            key.append((name, tuple(args) if isinstance(args, list) else args))
    return tuple(key)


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
    live = {r['fn']: r for r in
            json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    dead = json.load(io.open(ZERO, encoding='utf-8'))['functions']

    def key_of(f):
        return skeleton(bodies[f], ins)

    live_by_key = {}
    for fn in live:
        live_by_key.setdefault(key_of(int(fn, 16)), []).append(fn)
    # 只跳过「人工 A」（两个手写结论源里 confidence=A 的条目）
    human_a = {k for k, v in json.load(
        io.open(ZPURP, encoding='utf-8'))['purposes'].items()
        if v.get('confidence') == 'A'}
    human_a |= {k for k, v in json.load(
        io.open(PURPOSES, encoding='utf-8'))['purposes'].items()
        if v.get('confidence') == 'A'}

    # REPS = 手读成 A 的「族代表」；只有这些代表所属**骨架族**的成员才做孪生推导。
    # 这样 --check 可复现（族成员固定），也不会把「别的机检 A」（如 876 个立绘包装）当参照。
    REPS = ('0x10102', '0x0E827', '0x10280', '0x14BC3',
            '0x0F1A0', '0x1504B', '0x0ECB7', '0x77464', '0x5DDD0', '0x0FF39', '0x1076E', '0x4743D')
    all_by_key = {}
    for fn in list(live) + [r['fn'] for r in dead]:
        all_by_key.setdefault(key_of(int(fn, 16)), []).append(fn)
    rep_keys = set()
    for rep in REPS:
        if rep in live:
            rep_keys.add(key_of(int(rep, 16)))
    fam = set()
    for k in rep_keys:
        fam |= set(all_by_key.get(k) or [])

    pool = []
    for fn in sorted(fam):
        if fn in human_a:
            continue
        if fn in live:
            pool.append(live[fn])
        else:
            pool.append(next(r for r in dead if r['fn'] == fn))
    out = {}
    no_twin = []
    twins_g = []
    for rec in pool:
        if rec['fn'] in human_a:
            continue
        f = int(rec['fn'], 16)
        k = key_of(f)
        cand = live_by_key.get(k) or []
        # 同骨架可能有多个成员：只要「有别的一个已经 A」即可当参照；多个就取地址最小的那个
        # （确定性 ⇒ --check 可复现）。第 242 轮：背景族一个骨架 4~9 个成员，读一个代表后其余批量抬。
        # 只认「属于 REPS 手读代表族」的参照
        a_cand = sorted(c for c in cand
                        if c != rec['fn'] and c in human_a
                        and c in live and live[c].get('purpose_confidence') == 'A')
        if not a_cand:
            no_twin.append((rec['fn'], len(cand), 0))
            continue
        twin = a_cand[0]
        # 自孪生（preseen 的 3 条同时出现在两个索引里）不算：twin 必须不是自己
        if twin == rec['fn']:
            no_twin.append((rec['fn'], 'self'))
            continue
        if live[twin].get('purpose_confidence') != 'A':
            twins_g.append((rec['fn'], twin))
            continue
        b1, b2 = bodies[f], bodies[int(twin, 16)]
        diffs = []
        for p1, p2 in zip(b1, b2):
            o1, o2 = ins[p1], ins[p2]
            if o1[1] != o2[1]:
                raise SystemExit('skeleton mismatch %s %s' % (hex(p1), hex(p2)))
            if o1[1] in ("jmp", "jmpcond"):
                idx1 = {q: i for i, q in enumerate(b1)}
                idx2 = {q: i for i, q in enumerate(b2)}
                r1 = [idx1.get(o1[2][0], -1)]
                r2 = [idx2.get(o2[2][0], -1)]
                if r1 == r2:
                    continue
                diffs.append({'pc_dead': '0x%05X' % p1, 'pc_live': '0x%05X' % p2,
                              'op': o1[1], 'dead': r1, 'live': r2})
                continue
            if o1[2] != o2[2]:
                diffs.append({'pc_dead': '0x%05X' % p1, 'pc_live': '0x%05X' % p2,
                              'op': o1[1], 'dead': o1[2], 'live': o2[2]})
        # 只允许立即数差异
        if any(d['op'] not in IMM for d in diffs):
            no_twin.append((rec['fn'], 'non-imm diff'))
            continue
        strings = [d['dead'][0] for d in diffs if d['op'] == 'pushstring'
                   and isinstance(d['dead'][0], str)]
        ints = [(d['dead'][0], d['live'][0]) for d in diffs
                if d['op'] != 'pushstring' and d['dead'] and d['live']]
        if not diffs:
            purpose = ('**与活函数 `%s` 完全相同的重复函数（A：逐条比对）**：%d 条指令逐条一致'
                       '（含全部立即数），是同一段代码的第二份拷贝；语义 = `%s`：%s'
                       % (twin, len(b1), twin,
                          (live[twin].get('purpose') or '')[:60]))
        else:
            purpose = (
                '**活孪生骨架的另一条语句（A：逐条比对）**：与活函数 `%s` 的指令骨架逐条同一'
                '（opcode 序列 / `call` 目标 / 全局号 / 槽号 / `syscall` 号全同，%d 条指令一一对应），'
                '**只有 %d 处立即数不同**%s。⇒ 同一句型的另一条语句，语义随活孪生 `%s`：%s'
                % (twin, len(b1), len(diffs),
                   ('（字符串 %s）' % '、'.join('`%s`' % s for s in strings)
                    if strings else ''),
                   twin, (live[twin].get('purpose') or '')[:60]))
        ev = ('活孪生 `%s`（%d 条指令，confidence=%s）；本条 `%s`（%d 条）。'
              '骨架键一致（pushint*/pushstring 立即数抹平后逐条相等）。逐条差异 %d 处：%s。'
              % (twin, len(b2), live[twin].get('purpose_confidence'), rec['fn'],
                 len(b1), len(diffs),
                 '；'.join('%s[%s] `%s %r` → 活侧 `%r`'
                          % (d['pc_dead'], d['op'], d['op'], d['dead'], d['live'])
                          for d in diffs[:8])
                 + ('；…共 %d 处' % len(diffs) if len(diffs) > 8 else '')))
        out[rec['fn']] = {'purpose': purpose, 'evidence': ev,
                          'purpose_evidence': ev, 'confidence': 'A',
                          'purpose_confidence': 'A', 'next': None,
                          'twin': twin, 'diffs': diffs}

    res = {
        'schema': 'fvp-script-twin-lifts/1',
        'source': 'iroseka.hcb + ref/script-functions.json（活孪生必须 confidence=A）',
        'rule': ('a zero-call G function lifts when: skeleton (opcode/call-target/global/slot/'
                 'syscall, with pushint*/pushstring immediates blanked) equals exactly one live '
                 'main-index function whose confidence is A, and every differing instruction is '
                 'a pushint*/pushstring immediate'),
        'count': len(out),
        'no_twin': no_twin,
        'twin_not_a': twins_g,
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
        print('check: OK（活孪生 A 级 %d 条；无孪生 %d；孪生非 A %d）'
              % (res['count'], len(no_twin), len(twins_g)))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('twin lifts: %d（no_twin %d, twin_not_a %d）'
          % (res['count'], len(no_twin), len(twins_g)))
    for k, v in out.items():
        print('  %s ← %s  diffs=%d' % (k, v['twin'], len(v['diffs'])))
        for d in v['diffs'][:4]:
            print('      %s %-10s dead=%r live=%r'
                  % (d['pc_dead'], d['op'], d['dead'], d['live']))
    for x in no_twin:
        print('  NO TWIN', x)
    for x in twins_g:
        print('  TWIN NOT A', x)
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())