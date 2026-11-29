#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`0x42AE40`（精灵/文本上屏）落点事实的门禁（A 类）。

`scripts/extract-exe-sprite-blit.py` 把上屏函数的关键指令抄成
`ref/exe-sprite-blit.json`。本门禁断言：

  1. 重新提取 == 基线（逐字节）；
  2. 签名与字段：`(this=ecx, x, y, prim, surface)`、`0x10(%ebp)=prim`、
     `0x14(%ebp)=surface`、`0x8(%ebp)=x`、`0xc(%ebp)=y`、`ret $0x10`；
  3. **落点只有裁剪、没有居中**：`0x42AF55..0x42AFD6` 只做画布裁剪，
     `no_canvas_centring == True`，且 JSON 里没有 1920/1080 常量；
  4. C 侧交叉核对：`render_sprite()` 里确实有 `(g->w - cw) / 2` 的居中分支
     （我们自己的规则），而 `docs/c-gfx.md` 已把它标成待证伪。

缺 `work/iroseka_HD.asm` 时 SKIP 并返回 0（原版程序清单不入库）。

用法：python tests/verify_exe_sprite_blit.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
PY = sys.executable
EXTRACT = os.path.join(FVP, 'scripts', 'extract-exe-sprite-blit.py')
REF = os.path.join(FVP, 'ref', 'exe-sprite-blit.json')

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
          'extract-exe-sprite-blit.py --check 退出码 0（实际 %d）'
          % proc.returncode)

    ref = json.loads(read(REF))

    print('== 2. 签名与字段 ==')
    check(ref.get('func') == '0x42ae40', '上屏函数 0x42ae40')
    args = ref.get('args') or {}
    check('0x10' in (args.get('prim') or ''), 'prim 来自 [ebp+0x10]')
    check('0x14' in (args.get('surface') or ''), 'surface 来自 [ebp+0x14]')
    check('[ebp+0x8]' in (args.get('x') or ''), 'x 来自 [ebp+0x8]（调用方）')
    check('[ebp+0xc]' in (args.get('y') or ''), 'y 来自 [ebp+0xc]（调用方）')
    sf = ref.get('surface_fields') or {}
    for off in ('0x508', '0x510/0x512', '0x514/0x516', '0x518/0x51a'):
        check(off in sf, 'surface 字段 %s 有记录' % off)
    pf = ref.get('prim_fields') or {}
    for off in ('0x06', '0x07', '0x18/0x1a', '0x1c/0x1e', '0x20/0x22'):
        check(off in pf, 'prim 字段 %s 有记录' % off)

    print('== 3. 落点只有裁剪、没有居中 ==')
    check(ref.get('no_canvas_centring') is True,
          'no_canvas_centring == True')
    absents = ' '.join(ref.get('constants_absent') or [])
    check('1920' in absents and '1080' in absents,
          '函数体没有 1920/1080 常量（记录在 constants_absent）')
    check('居中' in (ref.get('placement') or ''),
          'placement 写明"没有 (W-w)/2、(H-h)/2 的居中"')

    print('== 4. C 侧与文档交叉核对 ==')
    gfx = read(os.path.join(FVP, 'src', 'gfx.c'))
    check('g->w - cw' in gfx and '/ 2' in gfx,
          'render_sprite() 里有我们自己的居中分支 (g->w - cw) / 2')
    cgfx = read(os.path.join(FVP, 'docs', 'c-gfx.md'))
    check('待证伪' in cgfx, 'docs/c-gfx.md 已把三锚点标成待证伪')
    check('0x42AE40' in cgfx or '0x42ae40' in cgfx,
          'docs/c-gfx.md 引用了 0x42AE40 的证据')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: exe 的上屏落点只有裁剪、不居中；我们的居中规则已标成待证伪')
    return 0


if __name__ == '__main__':
    sys.exit(main())