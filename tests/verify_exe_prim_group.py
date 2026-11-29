#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`PrimGroupIn(73)` 父子链事实的门禁（A 类）。

`scripts/extract-exe-prim-group.py` 把 `0x43D640`（引擎）与 `0x43D6D0`
（syscall 包装）里的关键指令抄成 `ref/exe-prim-group.json`。本门禁断言：

  1. 重新提取 == 基线（逐字节）；
  2. 参数顺序：脚本 `PrimGroupIn(child, parent)`，包装交换后引擎第一参数是
     parent（`0x43D6FD..0x43D6FF`）；
  3. 写入字段：0x0A 父链、0x0E/0x10 兄弟、0x2A 首子、0x2C 末子、0x06 bit6；
  4. **不写** 0x04（type）与 0x0C（绘制派发 0x438AB0 的父链）；
  5. C 侧交叉核对：`case 73` 的 (child, parent) 取值、`gfx_prim_group_in`
     写 parent + children；并**如实记录**当前 C 侧仍会把父图元改成 type=1
     （与 exe 不符，是 `EF_e08` 白块的可疑点；修掉后这一条要翻成"没有它"）。

缺 `work/iroseka_HD.asm` 时 SKIP 并返回 0（原版程序清单不入库）。

用法：python tests/verify_exe_prim_group.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
PY = sys.executable
EXTRACT = os.path.join(FVP, 'scripts', 'extract-exe-prim-group.py')
REF = os.path.join(FVP, 'ref', 'exe-prim-group.json')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def read(path):
    return io.open(path, encoding='utf-8').read()


def main():
    asm = os.path.join(FVP, 'work', 'iroseka_HD.asm')
    if not os.path.isfile(asm):
        print('SKIP: 缺原版程序清单 %s（work/ 不入库）' % asm)
        return 0
    if not os.path.isfile(REF):
        print('FAIL: 缺基线 %s' % REF)
        return 1

    print('== 1. 重新提取并与基线逐字节比对 ==')
    proc = subprocess.run([PY, '-X', 'utf8', EXTRACT, '--check'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=600)
    print(proc.stdout.decode('utf-8', 'replace').rstrip())
    check(proc.returncode == 0,
          'extract-exe-prim-group.py --check 退出码 0（实际 %d）'
          % proc.returncode)

    ref = json.loads(read(REF))

    print('== 2. 参数顺序 ==')
    check(ref.get('func') == '0x43d640', '引擎实现 0x43d640')
    check(ref.get('wrapper') == '0x43d6d0', 'syscall 包装 0x43d6d0')
    check(ref.get('syscall') == 73, '命令号 73（PrimGroupIn）')
    args = ref.get('args') or {}
    check(args.get('script_order') == 'PrimGroupIn(child, parent)',
          '脚本顺序 = (child, parent)')
    check(args.get('engine_first') == 'parent' and
          args.get('engine_second') == 'child',
          '引擎第一参数 = parent（包装交换）')

    print('== 3. 写入的字段 ==')
    fields = ref.get('fields') or {}
    for off, want in (('0x0a', '父'), ('0x0e', '兄弟'), ('0x10', '兄弟'),
                      ('0x2a', '首个子图元'), ('0x2c', '末个子图元')):
        check(off in fields and want in fields[off],
              '字段 %s = %s' % (off, want))
    pcs = [w.get('pc') for w in ref.get('writes') or []]
    for pc in ('0x43D678', '0x43D680', '0x43D688', '0x43D68C', '0x43D690',
               '0x43D694', '0x43D6AD', '0x43D6B5'):
        check(pc in pcs, '写入点 %s 有记录' % pc)

    print('== 4. 不写的字段（白块的直接可疑点）==')
    nw = {w.get('field'): (w.get('why') or '')
          for w in ref.get('not_written') or []}
    check('0x04' in nw, 'PrimGroupIn 不写 type（0x04）')
    check('0x0c' in nw, 'PrimGroupIn 不写绘制父链（0x0c）')
    check('0x0c' in nw and '0x438ab0' in nw['0x0c'].lower(),
          '0x0c 的说明指向绘制派发 0x438AB0')
    check(bool(ref.get('open_questions')), '未定论项写进 open_questions')

    print('== 5. C 侧交叉核对 ==')
    sysc = read(os.path.join(FVP, 'src', 'syscall.c'))
    gfx = read(os.path.join(FVP, 'src', 'gfx.c'))
    check('case 73:' in sysc and 'int child = id;' in sysc,
          'syscall case 73 用 (id, arg1) = (child, parent)')
    check('int parent = fvp_gfx_int(&a[1]);' in sysc,
          'parent 取自 a[1]')
    check('gfx_prim_group_in(g, child, parent)' in sysc,
          '调用 gfx_prim_group_in(child, parent)')
    check('int gfx_prim_group_in(Gfx *g, int child, int parent)' in gfx,
          'C 实现签名 = (child, parent)')
    check('par->type = 1;' in gfx,
          '如实记录：当前 C 侧挂孩子时会把父图元改成 type=1'
          '（exe 不这么做；修掉后这条要翻成"没有它"）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: PrimGroupIn 的父子链字段/参数顺序与 exe 一致；'
          'type=1 / 0x0C 的差异已如实记录')
    return 0


if __name__ == '__main__':
    sys.exit(main())