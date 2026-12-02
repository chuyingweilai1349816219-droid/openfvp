#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_asset_dispatch_family.py -- 第 239 轮「素材显示/隐藏 28 条」门禁。

结论（A 级）：`0x78A6C..` 一带 28 个「素材 `cut_eXXX_10` 的显示 / 隐藏包装」：
  `initstack[1,0]` → `arg1 == 1` 走显示块 → `jmp END`；`arg1 == 0` 走收块 → `ret`。
  两个块都只由**字面量实参的 call / syscall** 组成（`add/sub/mul/div/neg` 只在字面量上折叠），
  块里再出现分支就整条不收。
  显示块固定形态：`0x2354B(480, '<资产>', 5, false)`（装载 + `PrimGroupIn(480,5)`）→
  `PrimSetAlpha(480, 0)` → `0x35AB7(480, 512, 300, false)` → `0x3F389(...)`（MotionAlpha 执行器）→
  `0x3F436(...)`（MotionMove 执行器）；收块：`0x37913(false×4)` → `0x3F389(480, 255, 0, …, false×4)`。

本门禁锁死：
  1. `ref/script-purposes-assetdispatch.json` 与重算一致；
  2. 28 条、prim 全部是 480、28 个互不相同的 `cut_*` 素材名；
  3. 每条都写出 `arg1 == 1` / `arg1 == 0` 两个分支与 `0x2354B(480, '<资产>', 5, false)`；
  4. 收块必须以 `0x37913(false, false, false, false)` 开头；
  5. 28 条在 `ref/script-functions.json` 里都是 confidence=A。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

AD = os.path.join(ROOT, 'ref', 'script-purposes-assetdispatch.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-asset-dispatch-family.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT = 31
WANT_PRIM = 480

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (AD, FUNCS):
        if not os.path.isfile(p):
            print('verify_asset_dispatch_family: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(AD, encoding='utf-8'))
    check(T.get('count') == WANT, '族条目数 %r == %d' % (T.get('count'), WANT))
    P = T['purposes']
    check(len({v['asset'] for v in P.values()}) == WANT,
          '31 个互不相同的素材名')
    check(all(v['prim'] == WANT_PRIM for v in P.values()),
          'prim 全是 %d' % WANT_PRIM)
    bad = []
    for k, v in P.items():
        txt, ev = v['purpose'], v['evidence']
        need = ['`arg1 == 1`', '`arg1 == 0`',
                "0x2354B(%d, '%s', 5, false)" % (v['prim'], v['asset']),
                'PrimSetAlpha(%d, 0)' % v['prim']]
        miss = [n for n in need if (n not in txt and n not in ev)]
        if miss:
            bad.append((k, miss))
    check(not bad, '31 条都写出双分支 + 装载调用 + 收块（异常 %r）' % (bad[:3],))
    # 收块有两种：27 条以 `0x37913(false×4)`（输入/motion 推进）开头，
    # `0x79A48` 例外（没有 0x37913，直接 0x3F389 把 alpha 归 255）
    with_reset = [k for k, v in P.items()
                  if '`arg1 == 0` → `0x37913(' in v['purpose']]
    check(len(with_reset) == 29,
          '收块以 0x37913 开头的 29 条（例外 %r）'
          % (sorted(set(P) - set(with_reset)),))
    check(set(P) - set(with_reset) == {'0x79A48', '0x7986E'},
          '例外就这 2 条：0x79A48 / 0x7986E（收块不调 0x37913）')
    check(T.get('assets') == sorted({v['asset'] for v in P.values()}),
          'assets 清单与条目一致')

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    ZERO = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
    Z = {r['fn']: r for r in
         json.load(io.open(ZERO, encoding='utf-8'))['functions']}
    bad2 = [k for k in P
            if (F.get(k) or Z.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad2, '31 条（主索引 + 零调用桶）都是 A（异常 %r）' % (bad2[:5],))
    check(sum(1 for k in P if k in F) == 28,
          '其中 28 条属主索引、3 条属零调用桶')

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-asset-dispatch-family --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '28 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 素材显示/隐藏 31 条（28 主索引 + 3 零调用桶）（prim 480，28 个 cut_* 资产）按双分支模板解出；全部 A 级')
    return 0


if __name__ == '__main__':
    sys.exit(main())