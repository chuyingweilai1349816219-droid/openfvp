#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_command_returns.py -- 命令返回值类型审计（A1-4 结项门禁）。

被测结论（证据 `ref/exe-command-returns.json`）
----------------------------------------------
约定：线程结构 `thread+0x814` = 返回 Variant 的**类型字节**、`+0x818` = 值；
类型 0 = false/null、1 = true(bool)、2 = int、5 = float、6 = str/其它。

三个 `movb $0,0x814` 是**线程状态复位**（伴随 `+0x810 让出` / `+0x808 状态` / `+0x820 计数`），
不是命令返回值：`0x441D7B`、`0x4447BF`、`0x444A10`。

本作里**返回 bool（类型 1）的命令只有 6 条**：
`AudioState(3)`、`DissolveWait(15)`、`FlagGet(18)`、`MotionMoveS2Test(56)`、
`PrimHit(76)`、`TextPrint(123)`。

本引擎修复状态：
  * `PrimHit(76)`：第 473 轮改 `fvp_vm_make_bool`；
  * `AudioState(3)` / `FlagGet(18)`：第 482 轮改 `fvp_vm_make_bool`（原来 `fvp_make_int`）；
  * `DissolveWait(15)` / `MotionMoveS2Test(56)`：早已按 legacy/faithful 分叉；
  * `TextPrint(123)`：我们没写返回值；脚本 48 个调用点里 **0** 个读它。

本门禁钉四件事
--------------
1. `scripts/extract-exe-command-returns.py --check` 把返回类型表重新对上；
2. bool 命令集合恰好是 `[3, 15, 18, 56, 76, 123]`；
3. 三处线程复位被排除（不在 commands 表里）；
4. `src/syscall.c` 里 case 3 / 18 / 76 的返回走 `fvp_vm_make_bool`（防回退成 int）。

可复算
------
python tests/verify_command_returns.py
"""
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-exe-command-returns.py')
EVIDENCE = os.path.join(ROOT, 'ref', 'exe-command-returns.json')
SYSCALL = os.path.join(ROOT, 'src', 'syscall.c')
BOOL_IDS = [3, 15, 18, 56, 76, 123]
RESETS = ['0x441D7B', '0x4447BF', '0x444A10']

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def case_body(src, cid):
    """截取 `case <cid>:` 到下一个 `case ` 之间的源码。"""
    m = re.search(r'^(\s*)case %d:' % cid, src, re.M)
    if not m:
        return ''
    m2 = re.search(r'^\s*case \d+:', src[m.end():], re.M)
    if m2:
        return src[m.start():m.end() + m2.start()]
    return src[m.start():m.end() + 2000]


def main():
    print('== 1. 静态：返回类型表可复算 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-exe-command-returns.py --check 通过\n' + txt)

    if not os.path.isfile(EVIDENCE):
        check(False, '%s 缺失' % EVIDENCE)
        return 1
    doc = json.load(io.open(EVIDENCE, encoding='utf-8'))

    print('== 2. bool 命令集合 ==')
    check(doc.get('bool_commands') == BOOL_IDS,
          'bool 命令 = %r（实际 %r）' % (BOOL_IDS, doc.get('bool_commands')))
    names = {c['id']: c['name'] for c in doc.get('commands') or []}
    for cid in BOOL_IDS:
        check(cid in names, '命令 %d（%s）在表里' % (cid, names.get(cid, '?')))
    check(names.get(3) == 'AudioState' and names.get(18) == 'FlagGet'
          and names.get(76) == 'PrimHit' and names.get(123) == 'TextPrint',
          '命令名对得上（AudioState / FlagGet / PrimHit / TextPrint）')

    print('== 3. 线程复位不在返回表里 ==')
    conv = doc.get('convention') or {}
    sites = [x.get('pc') for x in (conv.get('thread_reset_sites') or [])]
    check(sites == RESETS, '三处线程复位 = %r（实际 %r）' % (RESETS, sites))
    all_pcs = set()
    for c in doc.get('commands') or []:
        for r2 in c.get('returns') or []:
            all_pcs.add(r2['pc'])
    check(not (all_pcs & set(RESETS)), '复位点没被算进任何命令的返回值')

    print('== 4. 本引擎实现：bool 命令走 fvp_vm_make_bool ==')
    src = io.open(SYSCALL, encoding='utf-8', errors='replace').read()
    for cid in (3, 18, 76):
        body = case_body(src, cid)
        check('fvp_vm_make_bool' in body,
              'case %d 的返回走 fvp_vm_make_bool' % cid)

    print('== 5. TextPrint 的返回值脚本不读（诚实缺口） ==')
    tu = doc.get('textprint_script_usage') or {}
    check(tu.get('sites', 0) > 0, 'TextPrint 调用点 > 0（实际 %r）' % tu.get('sites'))
    check(tu.get('reads_return') == 0,
          '读 TextPrint 返回值的调用点 = 0（实际 %r）' % tu.get('reads_return'))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 命令返回类型审计完成 —— bool 命令恰好 6 条；PrimHit/AudioState/FlagGet 已在'
          '本引擎按 bool 返回；TextPrint 的返回值无人读（已知缺口）')
    return 0


if __name__ == '__main__':
    sys.exit(main())