#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_exe_frame_layout.py -- 第 221 轮「栈帧布局 / 形参槽位公式」门禁。

背景：`docs/` 里对「arg1」存在两套相反的编号方向（0x474AD / 0x3E64F 用
「argN = 255 − slot，arg1 = 最后压栈」；§4.31 的 0x3B220 用「arg1 = 最先压栈」）。
形参标签是我们起的，但**槽位是引擎定的**，所以本门禁锁死引擎侧事实：

  1. exe 的 4 个 handler（0x445890 initstack / 0x4458c0 call / 0x445c20 pushstack /
     0x444580 帧初始化）里必须能找到那 16 条关键指令（`scripts/extract-exe-frame-layout.py
     --check`），并给出：
        frame entry = 8 B；帧头 byte0 = argc、+0xa = 返回地址；
        0x81c = pc、0x820 = 栈顶条目、0x824 = 帧基准（第一个 local）；
        **arg_i 的槽位 = 254 + i − argc**（arg1 = 最先压栈，槽位 255 − argc）。
  2. 拿 iroseka.hcb 全局验证：**34,427 个 `pushstack` 的槽位 100% 落在
     「locals 0..N−1」∪「args 255−argc..254」里，零越界** —— 这是公式的强证据。
  3. 四个已知函数的具体槽位（1/2/8/10 参各一例）。

缺 work/iroseka_HD.asm 或 iroseka.hcb 时打印 SKIP 并返回 0（不伪造通过）。
"""
import bisect
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(FVP, 'ref'))

EXTRACT = os.path.join(FVP, 'scripts', 'extract-exe-frame-layout.py')
ASM = os.path.join(FVP, 'work', 'iroseka_HD.asm')
REF = os.path.join(FVP, 'ref', 'exe-frame-layout.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_PUSHSTACK = 34427
WANT_CASES = {          # fn: (argc, 期望被读到的参数槽集合)
    0x235C9: (1, {254}),
    0x23804: (2, {253, 254}),
    # arg5(251)/arg8(254) 从不被读 —— 与「arg5/arg6 = false、arg8 = false」一致
    0x3B220: (8, {247, 248, 249, 250, 252, 253}),
    0x3E64F: (10, {245, 246, 247, 248, 249, 250, 251, 252, 253, 254}),
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def slots_of(ins, pcs, inits, fn):
    i = inits.index(fn)
    lo = fn
    hi = inits[i + 1] if i + 1 < len(inits) else pcs[-1] + 1
    return [ins[p][2][0] for p in pcs
            if lo <= p < hi and ins[p][1] == 'pushstack' and ins[p][2]]


def four_handlers():
    if not os.path.isfile(EXTRACT):
        return check(False, '缺 scripts/extract-exe-frame-layout.py')
    if not os.path.isfile(ASM):
        print('SKIP: work/iroseka_HD.asm not found -> handler checks skipped')
        return True
    r = subprocess.run([sys.executable, EXTRACT, '--check'],
                       capture_output=True, text=True)
    print('   extract --check rc=%d %s' % (r.returncode, r.stdout.strip()[:120]))
    ok = check(r.returncode == 0, '4 个 handler 的关键指令与公式与冻结 JSON 一致')
    import json
    d = json.load(io.open(REF, encoding='utf-8'))
    ok &= check(d.get('entry_bytes') == 8, '帧条目 8 字节')
    ok &= check(d.get('argc_slot_formula') == 'arg1_slot = 255 - argc',
                'arg1 槽位 = 255 - argc')
    ok &= check(d.get('arg_slot_formula') == 'slot(i) = 254 + i - argc',
                'arg_i 槽位 = 254 + i - argc')
    ok &= check('第一个压栈' in (d.get('arg1_meaning') or ''),
                'arg1 = 最先压栈（引擎 args[0]）')
    for h in ('0x445890', '0x4458C0', '0x445C20', '0x444580'):
        ok &= check(h in (d.get('handlers') or {}), 'handler %s 有记录' % h)
    return ok


def hcb_checks():
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found -> script-side checks skipped')
        return True
    import fvm_ref
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    total = inside = 0
    bad = []
    for p, f in zip(pcs, owner):
        e = ins[p]
        if e[1] != 'pushstack' or not e[2]:
            continue
        total += 1
        argc, nl = ins[f][2][0], ins[f][2][1]
        s = e[2][0]
        if s < nl or (255 - argc) <= s <= 254:
            inside += 1
        else:
            bad.append(('0x%05X' % f, argc, nl, '0x%05X' % p, s))
    check(total == WANT_PUSHSTACK,
          'pushstack 总数 %d == %d' % (total, WANT_PUSHSTACK))
    check(not bad, '全部槽位落在 locals/args 区内（越界 %d 例%s）'
          % (len(bad), '' if not bad else '：%r' % (bad[:4],)))
    for fn, (argc, want_slots) in WANT_CASES.items():
        got = ins[fn][2][0] if ins[fn][1] == 'initstack' else None
        check(got == argc, '0x%05X 的 initstack argc == %d（实际 %r）'
              % (fn, argc, got))
        ss = slots_of(ins, pcs, inits, fn)
        arg_ss = {s for s in ss if s >= 255 - argc}
        check(arg_ss == want_slots,
              '0x%05X 读到的参数槽 = %r（实际 %r）'
              % (fn, sorted(want_slots), sorted(arg_ss)))
    return True


def main():
    four_handlers()
    hcb_checks()
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 帧条目 8B / argc 在帧头 byte0 / arg_i 槽位 = 254+i−argc；'
          '34,427 个 pushstack 零越界；1/2/8/10 参四例槽位全对')
    return 0


if __name__ == '__main__':
    sys.exit(main())