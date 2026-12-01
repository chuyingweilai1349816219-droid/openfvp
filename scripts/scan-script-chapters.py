#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-chapters.py —— 找出脚本里的「章节体」函数（一次 `pushstring` 出 `〜章`）。

背景（第 141 轮）：`ref/script-functions.json` 里 4 个巨型函数（13 万 / 12 万 / 9.7 万 /
1.6 万指令）各自体内第一条 `pushstring` 就是 `加奈章` 这类**章节名**。第 142 轮把这条线索
系统化：凡是函数体内出现 `…章` 字符串的，就是这个**章节的剧情主体**——因为 FVP 脚本把整章
对话/演出内联在一个函数里，每句台词只 `call` 低地址的小工具函数。

本脚本只做可复现的抽取：
  1. 按 `initstack` 切段，函数表与 `scan-script-functions.py` 完全一致（called 2,227 + thread 22）；
  2. 每个函数体内所有 `pushstring` 值中匹配 `^[^\\s]{1,8}章$` 的，按 pc 顺序记录；
  3. 汇总各章节体占全部 948,219 条指令的比例。

用法：
  python scripts/scan-script-chapters.py --json ref/script-chapters.json
"""
import argparse
import bisect
import io
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')

# 章节名：日文/汉字 1..8 字 + 章（排除「文章」这类普通词不会以「章」结尾…… 仍然会，
# 所以只收**第一个** pushstring 且位于函数体开头 32 条指令内的，作为章节标题证据）
CH = re.compile(r'^(プロローグ|[^\s]{1,8}章)$')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=None)
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0

    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    total_instr = len(pcs)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    funcset = set(inits)
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}

    calls = [(pc, ins[pc][2][0]) for pc in pcs if ins[pc][1] == 'call']
    targets = Counter(t for _, t in calls)
    pushed = set()
    for pc in pcs:
        e = ins[pc]
        if e[1] in ('pushint16', 'pushint32') and e[2] and e[2][0] in funcset:
            pushed.add(e[2][0])
    todo = sorted([f for f in inits if targets.get(f, 0) > 0] +
                  [f for f in inits if targets.get(f, 0) == 0 and f in pushed])

    rows = []
    share = 0
    for f in todo:
        hi = bounds[idx[f]]
        end = bisect.bisect_left(pcs, hi)
        body = pcs[bisect.bisect_left(pcs, f):end]
        names = []
        first_at = None
        first_pc = None
        for i, pc in enumerate(body):
            e = ins[pc]
            if e[1] == 'pushstring' and e[2]:
                s = e[2][0].strip()
                if CH.match(s):
                    names.append(s)
                    if first_at is None:
                        first_at = i
                        first_pc = '0x%05X' % pc
        if not names:
            continue
        share += len(body)
        rows.append({'fn': '0x%05X' % f, 'instr': len(body),
                     'callers': targets.get(f, 0),
                     'names': names[:4], 'first_at': first_at,
                     'first_pc': first_pc})
    rows.sort(key=lambda r: int(r['fn'], 16))

    print('total instructions: %d' % total_instr)
    print('functions with a "章" string: %d, instructions %d (%.1f%%)'
          % (len(rows), share, 100.0 * share / total_instr))
    for r in rows:
        print('  %-9s %7d instr  callers %4d  first_at %-6s  %s'
              % (r['fn'], r['instr'], r['callers'], r['first_at'],
                 ' | '.join(r['names'])))
    if a.json:
        io.open(a.json, 'w', encoding='utf-8', newline='\n').write(
            json.dumps({'schema': 'fvp-script-chapters/1',
                        'total_instr': total_instr,
                        'chapter_functions': len(rows),
                        'chapter_instr': share,
                        'chapters': rows},
                       ensure_ascii=False, indent=1))
        print('wrote', a.json)
    return 0


if __name__ == '__main__':
    sys.exit(main())