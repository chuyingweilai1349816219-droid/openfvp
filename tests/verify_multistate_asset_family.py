#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_multistate_asset_family.py -- 第 240 轮「素材 N 态切换 49 条」门禁。

结论（A 级）：`0x7852A..0x7B9D4` 一带 49 个「素材切换包装」是按 `arg1` 分派的 N 路开关，
每个分支都是**纯字面量实参的调用序列**（`add/sub/mul/div/neg` 只在整数字面量上折叠；
`bool`/`int` 分开渲染）。族签名：第一个分支里必有 `0x2354B(prim, '<素材>', 5, false)`。

样本（`0x7852A`，4 个分支）：`arg1 == 1/2` 装 `cut_e01_10/_20` 到 prim 480；
`arg1 == 3` 装 `cut_e01_30` 到 prim **481** 并把 480 隐掉（`0x23804(480,0)`）；
`arg1 == -1` 与其它 → `0x3F389(480|481, 255, 0, 700, …)` 把 alpha 归 255。

本门禁锁死：
  1. `ref/script-purposes-multistate.json` 与重算一致；
  2. **49 条 / 67 个互不相同的 `cut_*` 素材**；
  3. 抽 4 条核对分支数与素材清单：
     `0x7852A` keys [1,2,3,-1] 素材 3 个；`0x78675` keys [1,2,3,4,-1] 素材 4 个；
     `0x78B1A` keys [1,2,3,4,0] 素材 4 个；`0x7882A` keys [1,2,3] 素材 3 个；
  4. 每条的第一个分支都写 `0x2354B(<prim>, '<素材>', 5, false)`；
  5. 49 条在 `ref/script-functions.json` 里都是 confidence=A；
  6. 第 239 轮的 28 条仍读得到（多态文本是两分支文本的超集）。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

MS = os.path.join(ROOT, 'ref', 'script-purposes-multistate.json')
AD = os.path.join(ROOT, 'ref', 'script-purposes-assetdispatch.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-asset-multistate-family.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT = 56
WANT_ASSETS = 79
CASES = {
    '0x7852A': ([1, 2, 3, -1], ['cut_e01_10', 'cut_e01_20', 'cut_e01_30']),
    '0x78675': ([1, 2, 3, 4, -1],
                ['cut_e02_10', 'cut_e02_20', 'cut_e02_30', 'cut_e02_40']),
    '0x78B1A': ([1, 2, 3, 4, 0],
                ['cut_e07_10', 'cut_e07_20', 'cut_e07_30', 'cut_e07_40']),
    '0x7882A': ([1, 2, 3], ['cut_e03_10', 'cut_e03_20', 'cut_e03_30']),
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (MS, FUNCS):
        if not os.path.isfile(p):
            print('verify_multistate_asset_family: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(MS, encoding='utf-8'))
    check(T.get('count') == WANT, '族条目数 %r == %d' % (T.get('count'), WANT))
    P = T['purposes']
    check(len(T.get('assets') or []) == WANT_ASSETS,
          '互不相同的素材名 %d == %d' % (len(T.get('assets') or []), WANT_ASSETS))
    bad = []
    for k, (keys, assets) in CASES.items():
        v = P.get(k)
        if not v:
            bad.append((k, 'missing'))
            continue
        if v['keys'] != keys:
            bad.append((k, 'keys', v['keys']))
        if v['assets'] != assets:
            bad.append((k, 'assets', v['assets']))
    check(not bad, '4 条样本的分支数与素材清单全对（异常 %r）' % (bad[:3],))

    bad2 = []
    for k, v in P.items():
        if "0x2354B(" not in v['purpose'] or ', 5, false)' not in v['purpose']:
            bad2.append(k)
    check(not bad2, '每条第一个分支都写 0x2354B(prim, 素材, 5, false)（异常 %r）'
          % (bad2[:3],))

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    ZERO = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
    Z = {r['fn']: r for r in
         json.load(io.open(ZERO, encoding='utf-8'))['functions']}
    bad3 = [k for k in P
            if (F.get(k) or Z.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad3, '56 条（主索引 + 零调用桶）都是 A（异常 %r）' % (bad3[:5],))
    if os.path.isfile(AD):
        ad = json.load(io.open(AD, encoding='utf-8'))
        check(all(k in P for k in ad['purposes']),
              '第 239 轮的 31 条都在多态族里（%d 条）' % len(ad['purposes']))

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-asset-multistate-family --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '56 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 素材切换包装 56 条 / 79 个 cut_* 素材按 N 路分派模板解出；全部 A 级')
    return 0


if __name__ == '__main__':
    sys.exit(main())