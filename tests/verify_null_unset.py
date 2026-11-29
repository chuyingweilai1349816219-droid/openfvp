#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""未赋值 global 的读出口径：exe 的 Variant 全局数组零初始化 → type 0 = null。

为什么单独一道门禁（2026-11-29 第 334 轮）：

* exe 的 global 数组是 `Variant` 数组，进程启动时整块清零 → 每个 global 的
  类型字节是 0，而原版 Variant 的 type 0 就是 null/false；`popglobal` 才写入。
  所以"脚本没写过"的 global 读出来是 **null**。
* 我们的 `FvpValue` 把 int 排成 type 0、null 排成 type 3 —— 两者正好错开。
  于是没赋值过的 global 在我们这里是 `int 0`，和 null 既不相等也不同类。
* 后果（正文模板 `0x3A1F3..0x3A2B0`）：`g226`（当前文本行缓冲）第一次被读到时
  是 `int 0`，`0x3A21D` 的 `eq(g226, null)` 判假 → 走"续行"分支 →
  `0x3A6D8 TextPrint(0, g226)` 把 `int 0` 转成字符串打出一行 `[0] 0`。
  那不是正文，原版里不存在。

断言（都能复现）：
  1. `fvm --exe-frames`（旧口径）34 行，其中 2 行是 `[0] 0` 幽灵行 —— 两个不同的
     站点：`0x3A6D8`（g222=0，g226 未赋值）与 `0x3A547`（g222=99，g226 被
     `0x3A285` 的 `add(null, string)` 写成 int 0）。
  2. `fvm --exe-frames --null-unset` 33 行；`0x3A6D8` 那行消失，`0x3A547` 那行
     **还在**（诚实负面：它的根因是 0x25 的极性，不是未赋值 global）。
  3. 去掉消失的那一行后，34 行与 33 行逐字节相同（不是"少了一段"）。
  4. `fvm` 默认口径（legacy）的 200k 步输出是冻结核基线 ref/ref-900k.txt 的
     字节前缀 —— 这个开关只作用于 exe 口径，不碰基线。
"""
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.abspath(os.path.join(HERE, '..'))
EXE = os.path.join(FVP, 'bin', 'fvm.exe')
REF = os.path.join(FVP, 'ref', 'ref-900k.txt')
SCRIPT = r'C:\Users\Mechrevo\Downloads\五彩斑斓的世界HD\iroseka.hcb'
STEPS = '200000'

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run(out, extra):
    cmd = [EXE, SCRIPT, '--steps', STEPS, '--click', '600', '--enc', 'cp932',
           '--quiet', '--text-out', out] + extra
    return subprocess.run(cmd, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE).returncode


def lines(path):
    if not os.path.isfile(path):
        return []
    return io.open(path, 'rb').read().split(b'\r\n')


def main():
    if not os.path.isfile(EXE):
        print('SKIP: 缺 %s（先 mingw32-make -f Makefile all）' % EXE)
        return 0
    if not os.path.isfile(SCRIPT):
        print('SKIP: 缺脚本 %s' % SCRIPT)
        return 0
    out_dir = os.path.join(FVP, 'out', 'c')
    os.makedirs(out_dir, exist_ok=True)
    old = os.path.join(out_dir, 'nullunset-off.txt')
    new = os.path.join(out_dir, 'nullunset-on.txt')
    base = os.path.join(out_dir, 'nullunset-base.txt')

    print('== 1. exe 口径（未赋值 global = int 0，旧行为）==')
    rc = run(old, ['--exe-frames'])
    check(rc == 0, 'fvm --exe-frames 退出码 0（实际 %d）' % rc)
    a = lines(old)
    n_a = len([x for x in a if x != b''])
    n_zero = len([x for x in a if x == b'[0] 0'])
    check(n_a == 34, '34 行正文（实际 %d）' % n_a)
    check(n_zero == 2, '其中 2 行是 `[0] 0` 幽灵行（实际 %d）' % n_zero)

    print('== 2. exe 口径 + --null-unset（未赋值 global = null）==')
    rc = run(new, ['--exe-frames', '--null-unset'])
    check(rc == 0, 'fvm --exe-frames --null-unset 退出码 0（实际 %d）' % rc)
    b = lines(new)
    n_b = len([x for x in b if x != b''])
    check(n_b == 33, '33 行正文（实际 %d，少的是 0x3A6D8 那行）' % n_b)
    check(len([x for x in b if x == b'[0] 0']) == 1,
          '`[0] 0` 只剩 1 行：0x3A547 那条还在（根因是 0x25 极性，不是本开关）')

    print('== 3. 只少了 0x3A6D8 那行，其余逐字节相同 ==')
    # 幽灵行在 34 行版本里出现两次（第 2 行、第 30 行附近），删掉第一处。
    keep_a = list(a)
    for i, x in enumerate(keep_a):
        if x == b'[0] 0':
            del keep_a[i]
            break
    while keep_a and keep_a[-1] == b'':
        keep_a.pop()
    keep_b = [x for x in b if x != b'' or False]
    while keep_b and keep_b[-1] == b'':
        keep_b.pop()
    check(keep_a == keep_b,
          '删掉第一处 `[0] 0` 后与 --null-unset 的 33 行完全相同')

    print('== 4. 回归口径不受影响（冻结基线的前缀）==')
    rc = run(base, [])
    check(rc == 0, 'fvm 默认退出码 0（实际 %d）' % rc)
    ref = io.open(REF, 'rb').read()
    got = io.open(base, 'rb').read() if os.path.isfile(base) else b''
    # 200k 步比基线（900k 步）短，所以判据反过来：输出是基线的字节前缀。
    check(ref.startswith(got) and got.endswith(b'\r\n'),
          '200k 步的默认输出是 ref/ref-900k.txt 的字节前缀（%d / %d）'
          % (len(got), len(ref)))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: exe 的 global 零初始化语义（未赋值 = null）默认关、可开启，'
          '去掉正文里那行幽灵 `[0] 0`，且不动冻结基线')
    return 0


if __name__ == '__main__':
    sys.exit(main())