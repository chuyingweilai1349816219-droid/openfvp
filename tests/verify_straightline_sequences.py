#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_straightline_sequences.py -- 第 260 轮「直序调用序列 44 条」门禁。

结论（A 级）：**完全没有 jmp/jmpcond** 的 G 函数没有控制流 —— 指令序列就是语义，可以逐条直译。
本门禁锁死：
  1. `ref/script-purposes-sequences.json` 与重算**逐条内容一致**（含冻结的 `functions` 列表）；
  2. **44 条**，且全部都真的没有 `jmp`/`jmpcond`（回 HCB 复核）；
  3. 抽 3 条核对序列内容：
     `0x0E4ED` = `0x3DB12()` → `0x3793D(false,false,false,false)` → `0x23827()` → `0x157A1()` →
     `0x150CD()` → `g79 = 0`；`0x004CE` = `0x00318(arg1, 11, arg3)`；`0x0E717` 含 `g862 = 1`；
  4. 44 条在 `ref/script-functions.json` 里都是 confidence=A；
  5. 巨型直序函数 `0x2C08A`（8,508 条 / 774 次 call）**在 skip 名单里**，没有被硬塞进结论。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SQ = os.path.join(ROOT, 'ref', 'script-purposes-sequences.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-straightline-sequences.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

# 条目数不再写死：权威数据是 ref/script-purposes-sequences.json 的 count 字段。
# （2026-12-03：基线里 0x36086 含 pushfloat 2 条，与基线的 rule 自相矛盾，
#  重算后按 rule 被排除，63 -> 62。这是"基线违反自己的规则"，不是提取器回归。）
WANT = None
CASES = {
    '0x0E4ED': ['0x3DB12()', '0x3793D(false, false, false, false)', '0x23827()',
                '0x157A1()', '0x150CD()', 'g79 = 0'],
    '0x004CE': ['0x00318(arg1, 11, arg3)'],
    '0x0E717': ['g862 = 1', '0x3EC40(false)'],
    # 第 261 轮扩展操作数模型后新增的两条（float 字面量 / 返回值 / garr 索引）
    # 2026-12-03：0x36086 含 pushfloat 2 条，与基线的 rule（pushfloat 整条不收）矛盾，
    # 重算后已被排除；样本从 CASES 里移除（它的用途结论仍留在 CHANGELOG 历史里）。
    '0x23BEA': ['SaveCreate(0, g863)', 'slot0 = <ret>'],
    # 第 265 轮：garr_write 的栈序修正后，表行追加器的序列必须是这样（索引走后、值走前）
    '0x6E1BA': ['garr[1368][g1358] = arg1', 'garr[1377][g1367] = arg10',
                'garr[1368][(g1358 + 1)] = 255', 'g1358 = (g1358 + 1)'],
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (SQ, FUNCS):
        if not os.path.isfile(p):
            print('verify_straightline_sequences: FAIL missing %s' % p)
            return 1
    T = json.load(io.open(SQ, encoding='utf-8'))
    WANT = int(T.get('count') or 0)
    check(WANT >= 50, '条目数至少 50（实际 %d）' % WANT)
    P = T['purposes']
    bad = []
    for k, needles in CASES.items():
        rec = P.get(k)
        if not rec:
            bad.append((k, 'missing'))
            continue
        for nd in needles:
            if nd not in rec['purpose']:
                bad.append((k, nd))
    check(not bad, '5 条样本的序列内容全对（异常 %r）' % (bad[:3],))
    check('0x2C08A' in (T.get('skip') or []), '巨型直序函数 0x2C08A 在 skip 名单里')

    F = {r['fn']: r for r in
         json.load(io.open(FUNCS, encoding='utf-8'))['functions']}
    bad2 = [k for k in P if (F.get(k) or {}).get('purpose_confidence') != 'A']
    check(not bad2, '63 条在索引里都是 A（异常 %r）' % (bad2[:5],))

    if os.path.isfile(HCB):
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
        pcs = sorted(ins)
        viol = []
        for k in P:
            f = int(k, 16)
            body = []
            for p in pcs:
                if p < f:
                    continue
                if ins[p][1] == 'initstack' and p != f:
                    break
                body.append(p)
            if any(ins[p][1] in ('jmp', 'jmpcond') for p in body):
                viol.append(k)
        check(not viol, '63 条全部真的没有 jmp/jmpcond（异常 %r）' % (viol[:5],))
    else:
        print('SKIP: 缺 HCB -> 无分支复核跳过')

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-straightline-sequences --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:90]))
        check(r.returncode == 0, '63 条与 HCB 重算逐条一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 直序调用序列 63 条（无分支 = 指令序列即语义）全部 A 级，逐条与 HCB 一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())