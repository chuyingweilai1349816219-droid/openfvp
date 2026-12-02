#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_text_window_family.py -- 第 238 轮「文本窗口显示/隐藏 12 条」门禁。

结论（A 级）：`0x52F3B..0x53368` 是**6 个文本窗口 × (显示 / 隐藏)** 的状态函数，
骨架完全一致（见 `scripts/extract-text-window-family.py` 顶部注释）：
  ① 4 次 `0x23804(prim, draw)` 切窗口图元；
  ② `pushglobal G / pushint8 1 / (eq|neq) / jmpcond` 守卫；
  ③ `TextColor(w, r, g, b)` + `TextClear(w)` + `TextPrint(w, gT)` + `G = 新状态`；
  ④ 显示版再 `g101 = w`，并把 `g251` 由 false 抬 true；隐藏版把 `g251` 置 false。

本门禁锁死：
  1. `ref/script-purposes-textwindow.json` 与重算一致（`extract-text-window-family.py --check`）；
  2. 12 条、窗口 1..6 各两条；
  3. 图元四元组与窗口号一一对应：301/302/305/306、308/309/312/313、315/316/319/320、
     322/323/326/327、329/330/333/334、336/337/340/341；
  4. 显示版 draw = 0/1/0/1 + TextColor(w,10,16,100) + `g(106+w) = 1` + `g101 = w`；
     隐藏版 draw = 1/0/1/0 + TextColor(w,13,15,100) + `g(106+w) = 0`；
  5. 这 12 条在 `ref/script-functions.json` 里都是 confidence=A。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TW = os.path.join(ROOT, 'ref', 'script-purposes-textwindow.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-text-window-family.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT = 12
# 窗口号 → 图元四元组
PRIMS = {1: (301, 302, 305, 306), 2: (308, 309, 312, 313),
         3: (315, 316, 319, 320), 4: (322, 323, 326, 327),
         5: (329, 330, 333, 334), 6: (336, 337, 340, 341)}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (TW, FUNCS):
        if not os.path.isfile(p):
            print('verify_text_window_family: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(TW, encoding='utf-8'))
    check(T.get('count') == WANT, '族条目数 %r == %d' % (T.get('count'), WANT))
    check(T.get('windows') == [1, 2, 3, 4, 5, 6],
          '窗口集合 %r == [1..6]' % (T.get('windows'),))
    P = T['purposes']
    per = {}
    for k, v in P.items():
        per.setdefault((v['win'], v['tail']), []).append(k)
    check(len(per) == 12, '12 个 (窗口, 显示/隐藏) 组合齐全（%d）' % len(per))
    bad = []
    for k, v in P.items():
        w = v['win']
        prims = tuple(p[0] for p in v['pairs'])
        if prims != PRIMS[w]:
            bad.append((k, 'prims', prims))
            continue
        draws = tuple(p[1] for p in v['pairs'])
        want_draws = (0, 1, 0, 1) if v['tail'] == 'show' else (1, 0, 1, 0)
        if draws != want_draws:
            bad.append((k, 'draws', draws))
        txt = v['purpose']
        if v['tail'] == 'show':
            need = ['TextColor(%d, 10, 16, 100)' % w,
                    'g%d != 1' % (106 + w), '`g101 = %d`' % w]
        else:
            need = ['TextColor(%d, 13, 15, 100)' % w,
                    'g%d == 1' % (106 + w), '`g251 = false`']
        miss = [n for n in need if n not in txt]
        if miss:
            bad.append((k, 'text', miss))
    check(not bad, '12 条的图元/显示值/文字色/守卫/状态写回全对（异常 %r）'
          % (bad[:3],))

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    bad2 = [k for k in P if (F.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad2, '12 条在索引里都是 A（异常 %r）' % (bad2[:5],))

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-text-window-family --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '12 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 文本窗口族 12 条（6 窗口 × 显示/隐藏）按模板解出图元/显示值/文字色/守卫/状态；'
          '全部 A 级')
    return 0


if __name__ == '__main__':
    sys.exit(main())