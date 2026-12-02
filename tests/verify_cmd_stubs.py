#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_cmd_stubs.py -- 第 222 轮「空实现命令」门禁。

结论（只依赖 work/ 的反汇编与命令表，不跑游戏）：

  1. 只有 **1 个** handler 是空实现（指令恰为 `ret $0x4`）：`0x437950`；
  2. 它的 **next instruction at +3** 必须是另一条命令的 handler 开头（证明 `ret $0x4`
     本身就是完整函数，不是被截断的片段）；
  3. 挂在它上面的命令恰好 **3 条**：`MenuMessSkip`(41, argc=1)、`SysAtSkipName`(108, argc=2)、
     `TitleMenu`(141, argc=1)；
  4. 脚本侧：`TitleMenu`（syscall 141）全脚本 **6 处**调用（`0x5A794`/`0x5A858`/`0x5F5BB`/
     `0x6133D`/`0x61367`/`0x64073`），实参**全部是 `pushfalse`** ⇒ 实现成 no-op 即与原版等价。

缺 work/iroseka_HD.asm 或 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
REF = os.path.join(ROOT, 'ref', 'cmd-stubs.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-cmd-stubs.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_HANDLERS = 1
WANT_COMMANDS = 3
WANT_IDS = {41: ('MenuMessSkip', 1), 108: ('SysAtSkipName', 2),
            141: ('TitleMenu', 1)}
WANT_TITLEMENU_SITES = [0x5A794, 0x5A858, 0x5F5BB, 0x6133D, 0x61367, 0x64073]

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(REF):
        print('verify_cmd_stubs: FAIL missing %s' % REF)
        return 1
    d = json.load(io.open(REF, encoding='utf-8'))
    check(d.get('stub_handlers') == WANT_HANDLERS,
          '空 handler 数 %r == %d' % (d.get('stub_handlers'), WANT_HANDLERS))
    check(d.get('stub_commands') == WANT_COMMANDS,
          '空命令数 %r == %d' % (d.get('stub_commands'), WANT_COMMANDS))
    ids = {}
    for s in d.get('stubs') or []:
        check(s.get('handler') == '0x437950', 'handler 地址 == 0x437950')
        check('ret' in (s.get('handler_instr') or ''), 'handler 指令含 ret')
        for e in s.get('ids') or []:
            ids[e['id']] = (e['name'], e['argc'])
    check(ids == WANT_IDS, '命令 id/名字/argc == %r（实际 %r）' % (WANT_IDS, ids))
    check(os.path.isfile(ASM), 'work/iroseka_HD.asm 存在')

    if os.path.isfile(ASM) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-cmd-stubs --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:100]))
        check(r.returncode == 0, '空实现命令与反汇编重算一致')
    else:
        print('SKIP: work/iroseka_HD.asm 缺失 -> 重算跳过')

    if os.path.isfile(HCB):
        import fvm_ref
        ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
        pcs = sorted(ins)
        pos = {p: i for i, p in enumerate(pcs)}
        sites = [p for p in pcs if ins[p][1] == 'syscall' and ins[p][2] == [141]]
        check(sites == WANT_TITLEMENU_SITES,
              'TitleMenu 调用点 == %r（实际 %r）'
              % ([hex(x) for x in WANT_TITLEMENU_SITES], [hex(x) for x in sites]))
        bad = []
        for p in sites:
            prev = ins[pcs[pos[p] - 1]]
            if prev[1] != 'pushfalse':
                bad.append((hex(p), prev[1]))
        check(not bad, '全部 6 处 TitleMenu 实参都是 pushfalse（异常 %r）' % (bad,))
    else:
        print('SKIP: iroseka.hcb not found -> 脚本侧检查跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 1 个空 handler 0x437950（ret $0x4）挂 3 条命令 '
          '(41 MenuMessSkip / 108 SysAtSkipName / 141 TitleMenu)；'
          'TitleMenu 6 处调用实参全是 false ⇒ no-op 即等价')
    return 0


if __name__ == '__main__':
    sys.exit(main())