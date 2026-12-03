#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_exe_vm_opcodes.py -- the engine's bytecode dispatcher table, as data.

背景（第 449 轮）
----------------
`0x445440`（VM 单线程执行器，见 §207）每条指令做：

    0x4454C7  mov 0x4815e0(,%edx,4),%eax
    0x4454D0  call *%eax

即 opcode → handler 的表在 `0x4815E0`，256 个 dword。这个地址落在 `.data`（结束
`0x481400`）与 `.rsrc`（起始 `0x484000`）之间的**未初始化空洞**里 —— 文件里没有这张表，
它是启动时用直排代码登记的（`0x4463E0` 起：`movl $handler,0x4815e0+4*k`）。

本门禁钉住三件事：
  1. 重新提取 == 基线 `ref/exe-vm-opcodes.json`（逐字节）；
  2. 表里**恰好 40 项**（opcode `0x00..0x27`），40 个互不相同的 handler，
     `0x28..0xFF` 从未登记（⇒ 原版没有更多操作码）；
  3. 与本引擎 `src/hcb.c` 的 `fvp_opname[40]` 一致：都是 40 个，且 >=40 返回 "?"。

用法：python tests/verify_exe_vm_opcodes.py
入口：scripts/extract-exe-vm-opcodes.py
"""
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
PY = sys.executable
SCRIPT = os.path.join(FVP, 'scripts', 'extract-exe-vm-opcodes.py')
REF = os.path.join(FVP, 'ref', 'exe-vm-opcodes.json')
HCB_C = os.path.join(FVP, 'src', 'hcb.c')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def our_names():
    src = io.open(HCB_C, encoding='utf-8', errors='replace').read()
    m = re.search(r'fvp_opname\[40\]\s*=\s*\{(.*?)\};', src, re.S)
    if not m:
        return []
    return re.findall(r'"([^"]*)"', m.group(1))


def main():
    asm = os.path.join(FVP, 'work', 'iroseka_HD.asm')
    if not os.path.isfile(asm):
        print('SKIP: missing %s (work/ is not in the repo)' % asm)
        return 0
    if not os.path.isfile(REF):
        print('FAIL: missing baseline %s' % REF)
        return 1

    print('== 1. 重新提取并与基线逐字节比对 ==')
    proc = subprocess.run([PY, '-X', 'utf8', SCRIPT, '--check'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=600)
    print(proc.stdout.decode('utf-8', 'replace').rstrip())
    check(proc.returncode == 0, 'extract-exe-vm-opcodes.py --check 退出码 0')

    ref = json.loads(io.open(REF, encoding='utf-8').read())
    ops = ref.get('opcodes') or {}

    print('== 2. 表结构：40 项、opcode 0..39、handler 互不相同 ==')
    check(ref.get('table_base') == '0x4815e0',
          'table_base == 0x4815e0（实际 %r）' % ref.get('table_base'))
    check(ref.get('dispatch_pc') == '4454c7',
          '分派指令在 0x4454C7（实际 %r）' % ref.get('dispatch_pc'))
    check(ref.get('registered') == 40, '登记 40 项（实际 %r）' % ref.get('registered'))
    check(ref.get('distinct_handlers') == 40,
          '40 个互不相同的 handler（实际 %r）' % ref.get('distinct_handlers'))
    keys = sorted(int(k) for k in ops)
    check(keys == list(range(40)),
          'opcode 恰好是 0..39（实际 %r..%r，共 %d）'
          % (keys[0] if keys else None, keys[-1] if keys else None, len(keys)))
    check(ref.get('missing_slots') and ref['missing_slots'][0] == 40,
          '0x28 及以上从未登记（missing 从 %r 开始）'
          % (ref.get('missing_slots') or [None])[0])
    for op in range(40):
        h = ops.get(str(op))
        if not h or not h.startswith('0x'):
            check(False, 'opcode %d 的 handler 形状不对：%r' % (op, h))
            break
    else:
        print('  ok   40 个 handler 地址形状全部合格')

    print('== 3. 与本引擎 src/hcb.c 的 fvp_opname[40] 对齐 ==')
    names = our_names()
    check(len(names) == 40, 'fvp_opname 有 40 个名字（实际 %d）' % len(names))
    src = io.open(HCB_C, encoding='utf-8', errors='replace').read()
    check('op < 40u' in src, 'fvp_opcode_name 对 >=40 返回 "?"（找到 `op < 40u`）')
    check('fvp_opcode_name' in src, 'fvp_opcode_name 存在')

    print('== 4. 对照表（opcode → 我们的名字 → exe handler） ==')
    for op in range(len(names)):
        print('  0x%02x  %-12s %s' % (op, names[op], ops.get(str(op))))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 操作码表 40 项（0x00..0x27）与 src/hcb.c 完全对齐；'
          '0x28..0xFF 在原版没有登记')
    return 0


if __name__ == '__main__':
    sys.exit(main())