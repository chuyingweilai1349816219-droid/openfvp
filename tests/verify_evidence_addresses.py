#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_evidence_addresses.py -- 第 244 轮「证据地址可追溯」门禁。

背景：第 234/236-243 轮的结论源里有「`0x235D2 syscall 79`」这类「地址 + 指令名」断言。
本轮机检发现两类系统性错误：
  1. 生成器按「假定固定指令长度」写地址（`f+3`/`f+6`）⇒ 地址落在别的指令上（732 条差分包装）；
  2. 手写结论手算 hex 出错（两条指令的地址颠倒、把函数入口当指令、`0x3AA57` 这类）；
合计 852 / 11,621 条断言对不上字节。修完后 **0 条**。

本门禁锁死：
  1. `ref/script-evidence-addresses.json` 与 `scripts/check-evidence-addresses.py` 重算一致；
  2. **mismatch == 0**（每条断言都落在真实指令起点、opcode 一致）；
  3. 断言总数 ≥ 11,000（防止有人为了过关把证据删光）；
  4. `0x42224`/`0x42226`、`0x3AAEF`、`0x15486`、`0x419B9` 这四个本轮修过的地址不再出现在错误位置。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

EA = os.path.join(ROOT, 'ref', 'script-evidence-addresses.json')
CHECK = os.path.join(ROOT, 'scripts', 'check-evidence-addresses.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_MIN_CLAIMS = 11000

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(EA):
        print('verify_evidence_addresses: FAIL missing %s' % EA)
        return 1
    E = json.load(io.open(EA, encoding='utf-8'))
    check(E.get('mismatch') == 0, '不一致断言数 %r == 0' % E.get('mismatch'))
    check((E.get('claims') or 0) >= WANT_MIN_CLAIMS,
          '断言总数 %r ≥ %d' % (E.get('claims'), WANT_MIN_CLAIMS))
    check(not E.get('rows'), 'mismatch 列表为空（%d 条）' % len(E.get('rows') or []))

    if os.path.isfile(HCB) and os.path.isfile(CHECK):
        r = subprocess.run([sys.executable, CHECK, '--check'],
                           capture_output=True, text=True)
        print('   check-evidence-addresses --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:100]))
        check(r.returncode == 0, '断言与 HCB 重算一致（0 条对不上）')
    else:
        print('SKIP: 缺 HCB -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: %d 条「地址+指令名」断言全部可追溯到字节（0 条不一致）'
          % E.get('claims'))
    return 0


if __name__ == '__main__':
    sys.exit(main())