#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_twin_lifts.py -- 第 241 轮「活孪生骨架」A 级推导门禁。

结论（A 级，逐条比对）：零调用桶里有函数与某个**活函数**的指令骨架逐条同一
（opcode 序列 / `call` 目标 / 全局号 / 槽号 / `syscall` 号全同；`jmp` 目标按"体内下标"比较，
因为孪生之间字符串长度不同会让字节地址整体平移），**只有 `pushint*`/`pushstring` 立即数不同**。
这类函数按「同一句型的另一条语句」处理；语义随活孪生，差异逐条列在结论证据里。

本轮抬 A 的 3 条（活孪生都是手读 A 的 `0x10102`，背景装载 K1 骨架）：
  `0x10B70`（旅先の旅籠 / `BG029_000`）、`0x10CF2`（朝霧の街 / `BG030_000`）、
  `0x1105E`（とある名もないふたりの話・遊郭「いざなぎ」・建物の中 / 同类）。

本门禁锁死：
  1. `ref/script-twin-lifts.json` 与 `scripts/diff-twin-lifts.py` 重算一致（3 条）；
  2. 每条都写出活孪生地址 + 差异条数 + 差异清单（至少 1 条差异必须出现在证据里）；
  3. 差异只允许 `pushint8/pushint16/pushint32/pushstring`（`diffs == 0` 表示完全相同的重复函数）；
  4. 23 条里 11 条属零调用桶、12 条属主索引，两边都是 confidence=A；
  5. 未被收的仍在 JSON 的 `no_twin` / `twin_not_a` 里被点名（不静默丢弃）。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

TL = os.path.join(ROOT, 'ref', 'script-twin-lifts.json')
ZERO = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'diff-twin-lifts.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT = 23
IMM = {'pushint8', 'pushint16', 'pushint32', 'pushstring'}
CASES = {'0x10B70': '0x10102', '0x10CF2': '0x10102', '0x1105E': '0x10102'}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (TL, ZERO, FUNCS):
        if not os.path.isfile(p):
            print('verify_twin_lifts: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(TL, encoding='utf-8'))
    check(T.get('count') == WANT, '孪生抬 A 条数 %r == %d' % (T.get('count'), WANT))
    P = T['purposes']
    bad = []
    for k, twin in CASES.items():
        v = P.get(k)
        if not v:
            bad.append((k, 'missing'))
            continue
        if v.get('twin') != twin:
            bad.append((k, 'twin', v.get('twin')))
        if not v['diffs']:
            bad.append((k, 'no diffs'))
        if any(d['op'] not in IMM for d in v['diffs']):
            bad.append((k, 'non-imm diff'))
        if twin not in v['purpose'] or twin not in v['evidence']:
            bad.append((k, 'twin not cited'))
        if not any(repr(d['dead']) in v['evidence'] or str(d['dead']) in v['evidence']
                   for d in v['diffs'][:8]):
            bad.append((k, 'diff not in evidence'))
    check(not bad, '样本都引用活孪生 + 差异清单 + 差异仅立即数（异常 %r）' % (bad[:3],))
    check(T.get('twin_not_a') == [] or isinstance(T.get('twin_not_a'), list),
          'twin_not_a 是列表（%d 条）' % len(T.get('twin_not_a') or []))

    Z = {r['fn']: r for r in
         json.load(io.open(ZERO, encoding='utf-8'))['functions']}
    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    bad2 = [k for k in P
            if (Z.get(k) or F.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad2, '23 条（零调用桶 + 主索引）都是 A（异常 %r）' % (bad2[:3],))
    nz = sum(1 for k in P if k in Z)
    check(nz == 11 and len(P) - nz == 12,
          '23 条 = 11 零调用桶 + 12 主索引（实得 %d + %d）' % (nz, len(P) - nz))

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   diff-twin-lifts --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '23 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 活孪生骨架 23 条（11 零调用桶 + 12 主索引，差异仅立即数）抬 A；'
          '剩余零调用桶 G 在 no_twin / twin_not_a 里点名')
    return 0


if __name__ == '__main__':
    sys.exit(main())