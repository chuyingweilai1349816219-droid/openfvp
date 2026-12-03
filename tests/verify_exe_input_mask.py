#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""引擎输入位掩码审计门禁（ref/exe-input-mask.json）。

背景：`TextSkip(127)` 的消费者在 `0x431084`（把 `mode&1 → 0x90`、`mode&2 → 0x60`
拼成掩码，再 `test %edx,0x43c(engine)`）。要真正实现它，需要"位 ↔ 按键"的映射。
本门禁断言这个问题的**证据状态**：

  1. 重新审计 == 基线（逐字节）；
  2. `engine+0x43C` 在 .text 里**只有 2 个字面量读点、0 个字面量写点**
     （0x4310A4 / 0x437770）；
  3. 键→位机制本身存在（`0x441610` 家族：读映射表 → `shl %cl,%edx` → `and/not`
     结构字段），它操作的是 `engine+0x308`（原始掩码）；
  4. **2026-12-03 第 442 轮更正**：0x43C 并不是"来自 exe 之外"——它是全局
     `app[0x481368]` 的绝对偏移，等于输入子对象（`app+0x120`）的 `+0x31C`，
     写入在 `0x4416EF mov %edx,0x31C(%esi)`（相对基址写入，所以按字面量搜不到）。
     本门禁现在断言**更正后的结论**：correction 证据、field_map 五条换算；
  5. 位号表落成数据 `ref/exe-key-bits.json`（22 条 keymap + 鼠标 bit4/bit5 +
     别名 bit2/bit3），门禁逐条核对；
  6. C 侧：归一化已落地（`fvp_input_normalize` / `fvp_input_edges` 在
     `src/vm.h` 有声明），`click_mask` 不再是"没有依据的自造常量"。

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

    print('== 4. 更正后的结论：0x43C 就是输入对象 +0x31C ==')
    ans = ref.get('answer') or ''
    check('有' in ans and '0x4416EF' in ans, 'answer 写明 0x43C 的写点是 0x4416EF')
    check('0x120' in ans, 'answer 写明基址是 app+0x120')
    corr = ref.get('correction') or {}
    ev = ' '.join(corr.get('evidence') or [])
    check('0x4416ef' in ev.lower(), 'correction 证据里列出 0x4416EF（相对基址写入）')
    fmap = corr.get('field_map') or {}
    check(fmap.get('app+0x43c', '').find('0x31c') >= 0,
          'field_map 写明 app+0x43C = input+0x31C')
    check(len(fmap) >= 5, 'field_map 至少 5 条（Down/Up/State/Repeat/Wheel）')
    imp = ref.get('impact') or ''
    check('click_mask' in imp, 'impact 提到本引擎的合成 click_mask')
    check('bit4' in imp or '0x10' in imp, 'impact 写明真实点击是 bit4/bit7')
    side = ' '.join(ref.get('side_facts') or [])
    check('FVPKernel.dll' in side, '记录 FVPKernel.dll 与输入模型无关')
    check('GetAsyncKeyState' in side, '记录 exe 不直接轮询键盘（无 GetAsyncKeyState）')

    print('== 5. 位号表落成 ref/exe-key-bits.json（22 条 + 鼠标 + 别名） ==')
    keybits_path = os.path.join(FVP, 'ref', 'exe-key-bits.json')
    check(os.path.isfile(keybits_path), 'ref/exe-key-bits.json 存在')
    if os.path.isfile(keybits_path):
        kbj = json.loads(io.open(keybits_path, encoding='utf-8').read())
        ent = (kbj.get('keymap') or {}).get('entries') or []
        check(len(ent) == 22, 'keymap 条目 22 条（实际 %d）' % len(ent))
        bits = sorted(e['bit'] for e in ent)
        check(bits == sorted(set(bits)) and bits[0] == 0 and bits[-1] == 25,
              '位号覆盖 0..25 且不重复（实际 %r）' % (bits,))
        nk = {e['bit'] for e in kbj.get('non_keymap_bits') or []}
        check(nk == {4, 5}, '鼠标直置位是 bit4/bit5（实际 %r）' % (sorted(nk),))
        dv = {e['bit']: e['from'] for e in kbj.get('derived_bits') or []}
        check(dv.get(2) == ['bit4', 'bit7'], 'bit2(确认) 来自 bit4|bit7（实际 %r）'
              % (dv.get(2),))
        check(dv.get(3) == ['bit5', 'bit6'], 'bit3(取消) 来自 bit5|bit6（实际 %r）'
              % (dv.get(3),))

    print('== 6. C 侧：归一化已落地（第 443 轮） ==')
    vmh = io.open(VM_H, encoding='utf-8', errors='replace').read()
    check('click_mask' in vmh, 'src/vm.h 里有 click_mask 字段')
    check('fvp_input_normalize' in vmh, 'src/vm.h 声明 fvp_input_normalize')
    check('fvp_input_edges' in vmh, 'src/vm.h 声明 fvp_input_edges')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 0x43C = 输入对象 +0x31C（直接写点 0 个、相对基址写点 0x4416EF）；'
          '位号表 22 条 + 鼠标 bit4/bit5 + 别名 bit2/bit3 已冻结为数据；'
          'C 侧归一化已实现')
    return 0


if __name__ == '__main__':
    sys.exit(main())