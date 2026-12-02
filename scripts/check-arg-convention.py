#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check-arg-convention.py —— 检查结论源里的「栈槽 ↔ 引擎 argN」配对是否用了统一口径。

背景（`docs/script-map.md` §2.1 / 第 221 轮的帧布局结论）：
  帧条目 8 B，`initstack[argc, locals]` 的 byte0 是 argc；**args 区 = 槽位 255−argc..254**，
  即 `slot(i) = 254 + i − argc`，**arg1 = 最先压栈的那个实参（引擎 args[0]）**。
  更早的稿子用的是相反口径 `argN = 255 − slot`（等价于把最后压栈的当 arg1），
  两套换算关系是 `i_new = argc + 1 − i_old`。

问题：`ref/script-purposes.json` 等结论源里夹着「`pushstack 253`(arg2)」这类配对，
一旦作者用的是旧口径，读者/实现者按引擎口径去读就会把参数**整条对调**。
本脚本把这类配对全部抽出来，逐个判定它符合哪套口径，并把**没标「旧口径」又不符合引擎口径**
的列出来当错误（`--check` 时非零退出）。

判定顺序（对每个配对 slot/arg）：
  1. 引擎口径（本函数）：arg == slot − (254 − argc_own)          → engine
  2. 引擎口径（窗口内提到的被调函数）：同上但用被调函数的 argc    → callee_engine
  3. 旧口径：arg == 255 − slot，且窗口里出现「旧口径」字样       → old_marked
  4. 其它                                                       → unmarked（错误）

输出：`ref/script-arg-convention.json`（统计 + 明细 + 未标注清单）。

用法：
  python scripts/check-arg-convention.py            # 写 json + 打印报告
  python scripts/check-arg-convention.py --check    # 只判定，有 unmarked 就 rc=1
"""
import argparse
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-arg-convention.json')

SOURCES = [
    'script-purposes.json',
    'script-zero-purposes.json',
    'script-purposes-generated.json',
    'script-purposes-wrappers.json',
    'script-purposes-lifted.json',
    'script-purposes-tables.json',
    'script-purposes-textwindow.json',
    'script-purposes-assetdispatch.json',
    'script-purposes-multistate.json',
    'script-twin-lifts.json',
    'script-purposes-namewrappers.json',
    'script-purposes-shapes-main.json',
    'script-purposes-sequences.json',
]

# slot↔arg 配对：slot 在前，或 arg 在前（两种书写顺序都收）
FORWARD = re.compile(r'(?:pushstack|slot)\s*(\d{3})[^0-9\n]{0,14}?arg\s*(\d+)')
OLD_ORDER = re.compile(r'arg\s*(\d+)[^0-9\n]{0,14}?(?:pushstack|slot)\s*(\d{3})')
ADDR = re.compile(r'0x([0-9A-Fa-f]{5})')
WINDOW = 90


def load_argc():
    """从 HCB 的 initstack 取每个函数的 argc。"""
    if not os.path.isfile(HCB):
        return None
    code = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932')
    argc = {}
    for p, (_op, name, args) in code.instr.items():
        if name == 'initstack':
            argc['0x%05X' % p] = args[0]
    return argc


def pairings(txt):
    """返回 [(slot, arg, 原始片段)]，同一片段不被两种顺序重复计数。"""
    seen = []
    for m in FORWARD.finditer(txt):
        seen.append((m.start(), int(m.group(1)), int(m.group(2)), m.group(0)))
    for m in OLD_ORDER.finditer(txt):
        st, arg, slot = m.start(), int(m.group(1)), int(m.group(2))
        if any(abs(st - s) < 16 and sl == slot for s, sl, _a, _t in seen):
            continue
        seen.append((st, slot, arg, m.group(0)))
    return [(sl, a, t) for _s, sl, a, t in sorted(seen)]


def classify(fn, slot, arg, txt, pos, argc):
    n_own = argc.get(fn)
    if n_own is not None and arg == slot - (254 - n_own):
        return 'engine', fn, None
    win = txt[max(0, pos - WINDOW): pos + WINDOW]
    for m in ADDR.finditer(win):
        callee = '0x' + m.group(1).upper()
        n2 = argc.get(callee)
        if n2 is not None and callee != fn and arg == slot - (254 - n2):
            return 'callee_engine', callee, None
    if n_own is not None and arg == 255 - slot:
        if '旧口径' in win:
            return 'old_marked', fn, None
        return 'unmarked', fn, '旧口径但未标注（引擎口径应为 arg%d）' % (
            slot - (254 - n_own))
    want = None if n_own is None else slot - (254 - n_own)
    return 'unmarked', fn, '两套口径都不符（引擎口径应为 arg%s）' % want


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    argc = load_argc()
    if argc is None:
        print('SKIP: iroseka.hcb not found')
        return 0

    rows = []
    by_kind = {'engine': 0, 'callee_engine': 0, 'old_marked': 0, 'unmarked': 0}
    for name in SOURCES:
        path = os.path.join(ROOT, 'ref', name)
        if not os.path.isfile(path):
            continue
        body = json.load(io.open(path, encoding='utf-8'))
        body = body.get('purposes', body) if isinstance(body, dict) else body
        for fn, rec in body.items():
            if not isinstance(rec, dict):
                continue
            txt = ' '.join(str(v) for k, v in rec.items()
                           if isinstance(v, str))
            if 'arg' not in txt:
                continue
            for slot, arg, frag in pairings(txt):
                pos = txt.find(frag)
                kind, owner, why = classify(fn, slot, arg, txt, pos, argc)
                by_kind[kind] += 1
                if kind in ('unmarked', 'old_marked'):
                    rows.append({'source': name, 'fn': fn, 'argc': argc.get(fn),
                                 'slot': slot, 'arg': arg, 'fragment': frag,
                                 'kind': kind, 'owner': owner, 'why': why})

    unmarked = [r for r in rows if r['kind'] == 'unmarked']
    res = {
        'schema': 'fvp-script-arg-convention/1',
        'note': ('结论源里「栈槽 ↔ 引擎 argN」配对的机检结果。口径见 docs/script-map.md §2.1：'
                 'slot(i) = 254 + i − argc，arg1 = 最先压栈；旧口径 argN = 255 − slot，'
                 '换算 i_new = argc + 1 − i_old。kind: engine=符合引擎口径、'
                 'callee_engine=符合窗口内被调函数的引擎口径、old_marked=旧口径且已标「旧口径」、'
                 'unmarked=未标注且不合引擎口径（错误）。'),
        'sources': SOURCES,
        'counts': dict(by_kind),
        'pairs': sum(by_kind.values()),
        'rows': rows,
    }
    if a.check:
        if unmarked:
            print('FAIL: %d 处 slot↔arg 配对未标注旧口径且不符合引擎口径：'
                  % len(unmarked))
            for r in unmarked:
                print('  %-28s %s argc=%s  %s  %s'
                      % (r['source'], r['fn'], r['argc'], r['fragment'], r['why']))
            return 1
        print('check: OK（%d 处配对：引擎 %d / 被调函数 %d / 已标旧口径 %d / 未标注 0）'
              % (res['pairs'], by_kind['engine'], by_kind['callee_engine'],
                 by_kind['old_marked']))
        return 0

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('slot↔arg 配对 %d 处：引擎 %d / 被调函数 %d / 已标旧口径 %d / 未标注 %d'
          % (res['pairs'], by_kind['engine'], by_kind['callee_engine'],
             by_kind['old_marked'], by_kind['unmarked']))
    for r in rows:
        print('  %-9s %-28s %s argc=%s  %s  %s'
              % (r['kind'], r['source'], r['fn'], r['argc'],
                 r['fragment'], r['why'] or ''))
    print('wrote', OUT)
    return 1 if unmarked else 0


if __name__ == '__main__':
    sys.exit(main())