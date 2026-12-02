#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_modal_return.py -- 第 219 轮续：倍率模态 `0x3B220` 返回码门禁。

结论（只依赖 iroseka.hcb 字节）：
  函数 span = 0x3B220..0x3B9DA（ret2），返回码放 local12（`copystack 12`）。
  9 个写点：返回 1 = 确认/关闭（4 个）、返回 2 = 未确认/继续（5 个）。

    1 → 0x3B26C（第一确认链，先 call 0x3B9DC）
    1 → 0x3B2C6（第二确认链，先 call 0x3B9DC）
    1 → 0x3B32C（预确认链，g74 != 1 时进入；先 call 0x24093(0,false) 再 0x3B9DC）
    1 → 0x3B91D（0x3B916 call 0x3B9DC）
    2 → 0x3B289 / 0x3B34A / 0x3B3AC / 0x3B9B9 / 0x3B9D1

  骨架：0x3B233 jmpcond 0x3B2D2（g74 != 1 → 预确认链）、0x3B23D jmpcond 0x3B273（g75 != true）。
  预确认链里有两次 `syscall 36 InputGetWheel`（0x3B308 / 0x3B310）⇒ 滚轮也能触发确认。
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

FN = 0x3B220
END = 0x3B9DA
WANT_WRITES = {
    0x3B26C: 1,
    0x3B289: 2,
    0x3B2C6: 1,
    0x3B32C: 1,
    0x3B34A: 2,
    0x3B3AC: 2,
    0x3B91D: 1,
    0x3B9B9: 2,
    0x3B9D1: 2,
}
WANT_GATES = ((0x3B233, 0x3B2D2), (0x3B23D, 0x3B273))


def check(ins, pcs, pos):
    fails = []
    if ins.get(FN, (None, None))[1] != 'initstack':
        fails.append('0x%05X 不是 initstack' % FN)
    if ins.get(END, (None, None))[1] != 'ret2':
        fails.append('0x%05X 不是 ret2' % END)
    body = [p for p in pcs if FN <= p <= END]
    # 1) 函数体内第一个 ret2 恰好在 END
    rets = [p for p in body if ins[p][1] in ('ret', 'ret2')]
    if not rets or min(rets) != END:
        fails.append('函数体内第一个 ret/ret2 = %r，期望 0x%05X'
                     % (['0x%05X' % p for p in rets[:3]], END))
    # 2) local12 的写点与值
    writes = {}
    for p in body:
        if ins[p][1] == 'copystack' and ins[p][2] == [12]:
            prev = ins[pcs[pos[p] - 1]]
            if prev[1] in ('pushint8', 'pushint16', 'pushint32'):
                writes[p] = prev[2][0]
    if writes != WANT_WRITES:
        fails.append('local12 写点/值不符：多 %r 少 %r 值异 %r'
                     % (sorted(set(writes) - set(WANT_WRITES)),
                        sorted(set(WANT_WRITES) - set(writes)),
                        {('0x%05X' % k): (v, WANT_WRITES[k])
                         for k, v in writes.items() if k in WANT_WRITES
                         and v != WANT_WRITES[k]}))
    # 3) 末尾 pushstack 12 → ret2
    tail = [p for p in body if FN + 0x7B0 <= p <= END]
    if not any(ins[p][1] == 'pushstack' and ins[p][2] == [12] for p in tail):
        fails.append('末尾没有 pushstack 12 → ret2')
    # 4) 两道门确实跳到给定地址
    for at, want in WANT_GATES:
        e = ins.get(at)
        if not (e and e[1] == 'jmpcond' and e[2] and e[2][0] == want):
            fails.append('0x%05X 的 jmpcond 目标 %r != 0x%05X'
                         % (at, e and e[2], want))
    # 5) 预确认链的两次 InputGetWheel
    wheel = [p for p in body if ins[p][1] == 'syscall' and ins[p][2] == [36]]
    if [p for p in wheel if p in (0x3B308, 0x3B310)] != [0x3B308, 0x3B310]:
        fails.append('预确认链缺 InputGetWheel 站点 0x3B308/0x3B310（实际 %r）'
                     % [('0x%05X' % p) for p in wheel[:6]])
    # 6) 返回 1 的 4 个写点里，0x3B91D 之前必须 call 0x3B9DC
    for at in (0x3B265, 0x3B2BF, 0x3B325, 0x3B916):
        e = ins.get(at)
        if not (e and e[1] == 'call' and e[2] == [244188]):
            fails.append('0x%05X 不是 call 0x3B9DC（实为 %r）' % (at, e))
    return fails


def main():
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found -> nothing to verify')
        return 0
    import fvm_ref
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    pos = {p: i for i, p in enumerate(pcs)}
    fails = check(ins, pcs, pos)
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 0x3B220 返回码 local12 9 个写点（1×4 / 2×5）、两道门 0x3B233→0x3B2D2 与 '
          '0x3B23D→0x3B273、预确认链含两次 InputGetWheel、四个收尾点都 call 0x3B9DC')
    return 0


if __name__ == '__main__':
    sys.exit(main())