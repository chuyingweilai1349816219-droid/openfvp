#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""引擎输入位掩码审计门禁（ref/exe-input-mask.json）。

背景：`TextSkip(127)` 的消费者在 `0x431084`（把 `mode&1 → 0x90`、`mode&2 → 0x60`
拼成掩码，再 `test %edx,0x43c(engine)`）。要真正实现它，需要"位 ↔ 按键"的映射。
本门禁断言这个问题的**证据状态**：

  1. 重新审计 == 基线（逐字节）；
  2. `engine+0x43C` 在 .text 里**只有 2 个读点、0 个写点**（0x4310A4 / 0x437770）；
  3. 键→位机制本身存在（`0x441610` 家族：读映射表 → `shl %cl,%edx` → `and/not`
     结构字段），但它操作的是 `engine+0x308`，不是 `0x43C`；
  4. 由此结论冻结为"0x43C 的值来自 exe 之外，位映射静态拿不到"，
     所以本引擎的合成输入掩码 `click_mask` 是**显式的引擎侧输入模型**；
  5. C 侧：`vm.click_mask` 字段仍然存在（门禁防止有人把它当成从原版抄来的常量）。

缺 `work/iroseka_HD.asm` 时 SKIP 并返回 0。

用法：python tests/verify_exe_input_mask.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
PY = sys.executable
SCRIPT = os.path.join(FVP, 'scripts', 'audit-input-mask.py')
REF = os.path.join(FVP, 'ref', 'exe-input-mask.json')
VM_H = os.path.join(FVP, 'src', 'vm.h')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    asm = os.path.join(FVP, 'work', 'iroseka_HD.asm')
    if not os.path.isfile(asm):
        print('SKIP: 缺原版程序清单 %s（work/ 不入库）' % asm)
        return 0
    if not os.path.isfile(REF):
        print('FAIL: 缺基线 %s' % REF)
        return 1

    print('== 1. 重新审计并与基线逐字节比对 ==')
    proc = subprocess.run([PY, '-X', 'utf8', SCRIPT, '--check'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=600)
    print(proc.stdout.decode('utf-8', 'replace').rstrip())
    check(proc.returncode == 0, 'audit-input-mask.py --check 退出码 0')

    ref = json.loads(io.open(REF, encoding='utf-8').read())
    fields = ref.get('fields') or {}
    sites = ref.get('sites') or []

    print('== 2. engine+0x43C：只有读点、没有写点 ==')
    f43c = fields.get('0x43c') or {}
    check(f43c.get('reads') == 2, '0x43C 有 2 个读点（实际 %r）' % f43c.get('reads'))
    check(f43c.get('writes') == 0, '0x43C **没有**写点（实际 %r）' % f43c.get('writes'))
    r43c = [(s['pc'], s['kind']) for s in sites if s['field'] == '0x43c']
    check(r43c == [('0x4310a4', 'read'), ('0x437770', 'read')],
          '两个读点就是 0x4310A4（TextSkip 测试）与 0x437770（输入查询）：%r' % (r43c,))

    print('== 3. 键→位机制在，但作用在 0x308 ==')
    f308 = fields.get('0x308') or {}
    check(f308.get('reads', 0) >= 1 and f308.get('writes', 0) >= 1,
          '0x308 有读也有写（reads=%r writes=%r）'
          % (f308.get('reads'), f308.get('writes')))
    kb = ref.get('keybit') or {}
    ops = {s['pc']: s['instr'] for s in kb.get('sites') or []}
    check('0x441624' in ops and 'shl' in ops['0x441624'],
          '0x441624 是 `shl %cl,%edx`（位号 → 掩码）')
    check('0x441628' in ops and '0x308' in ops['0x441628'],
          '0x441628 清的是 0x308 的位')
    check('0x308' in (kb.get('fields_touched') or ''),
          'keybit 写明作用字段是 0x308')

    print('== 4. 结论冻结为"0x43C 来自 exe 之外" ==')
    ans = ref.get('answer') or ''
    check('没有' in ans and '0x43C' in ans, 'answer 写明 exe 里对 0x43C 没有写点')
    check('exe 之外' in ans, 'answer 写明值来自 exe 之外')
    imp = ref.get('impact') or ''
    check('click_mask' in imp, 'impact 提到本引擎的合成 click_mask')
    side = ' '.join(ref.get('side_facts') or [])
    check('FVPKernel.dll' in side, '记录 FVPKernel.dll 与输入模型无关')
    check('GetAsyncKeyState' in side, '记录 exe 不直接轮询键盘（无 GetAsyncKeyState）')

    print('== 5. C 侧：click_mask 仍是显式输入模型 ==')
    vmh = io.open(VM_H, encoding='utf-8', errors='replace').read()
    check('click_mask' in vmh, 'src/vm.h 里有 click_mask 字段')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: engine+0x43C 的引用点审计（2 读 0 写）与"位映射来自 exe 之外"的结论已冻结')
    return 0


if __name__ == '__main__':
    sys.exit(main())