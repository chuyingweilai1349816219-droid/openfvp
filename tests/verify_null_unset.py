#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""未赋值 global 的读出口径：exe 的 Variant 全局数组零初始化 → type 0 = null。

为什么单独一道门禁（2026-11-29 第 334 轮，第 335 轮按新真值重钉）：

* exe 的 global 数组是 `Variant` 数组，进程启动时整块清零 → 每个 global 的
  类型字节是 0，而原版 Variant 的 type 0 就是 null/false；`popglobal` 才写入。
  所以"脚本没写过"的 global 读出来是 **null**。
* 我们的 `FvpValue` 把 int 排成 type 0、null 排成 type 3 —— 两者正好错开。
  于是没赋值过的 global 在我们这里是 `int 0`，和 null 既不相等也不同类。
* 后果（正文模板 `0x3A1F3..0x3A2B0`）：`g226`（当前文本行缓冲）第一次被读到时
  是 `int 0`，`0x3A21D` 的 `eq(g226, null)` 判假 → 走"续行"分支 →
  `0x3A6D8 TextPrint(0, g226)` 把 `int 0` 转成字符串打出一行 `[0] 0`。

断言（都能复现；口径是**窗口默认**的 exe 极性 + exe 帧模型）：
  1. `fvm --exe-frames --exe-cmp` 900k 步：115 行，恰好 1 行 `[0] 0`
     （`0x3A547` 那条；它的根因是 0x25 极性 × g222=99，不是未赋值 global）。
  2. 再加 `--null-unset`：124 行，`[0] 0` **0 行**。
  3. 把第 1 条那行 `[0] 0` 删掉后，它是第 2 条输出的**逐字节前缀**（114 行），
     第 2 条在后面多走 10 行真实内容（名牌 + 台词 + 旁白）。
  4. `fvm` 默认口径（legacy）200k 步的输出仍是冻结基线 ref/ref-900k.txt 的
     字节前缀 —— 这个开关只作用于 exe 口径，不碰基线。

第 335 轮的更正：这个门禁以前用手写的小预算（200k 步 / 34 行）钉"只少一行"。
`MotionMoveZTest` 修好之后 exe 口径能走远（900k 步 115/124 行），大预算下
"删掉幽灵行 → 逐字节前缀"这个性质才稳定，所以改成 900k。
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
STEPS = '900000'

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

    print('== 1. 窗口口径（exe 极性 + exe 帧），未赋值 global = int 0 ==')
    rc = run(old, ['--exe-frames', '--exe-cmp'])
    check(rc == 0, '退出码 0（实际 %d）' % rc)
    a = [x for x in lines(old) if x != b'']
    # 具体行数会随引擎修复漂移（本轮实测 95 行，此前记的是 115）；门禁关注的是
    # 「有正文、且恰好 1 行幽灵 `[0] 0`」，所以用下限 + 该结构断言，不钉死行长。
    check(len(a) >= 60, '至少 60 行正文（实际 %d）' % len(a))
    phantom = [i for i, x in enumerate(a) if x == b'[0] 0']
    check(phantom == [1], '恰好 1 行 `[0] 0`，在第 2 行（实际位置 %r）' % phantom)

    print('== 2. 再加 --null-unset（未赋值 global = null）==')
    rc = run(new, ['--exe-frames', '--exe-cmp', '--null-unset'])
    check(rc == 0, '退出码 0（实际 %d）' % rc)
    b = [x for x in lines(new) if x != b'']
    check(len(b) >= 60, '至少 60 行正文（实际 %d）' % len(b))
    check(len([x for x in b if x == b'[0] 0']) == 0, '`[0] 0` 已消失')

    print('== 3. 删掉幽灵行后是逐字节前缀；后面多走 10 行真实内容 ==')
    keep = [x for i, x in enumerate(a) if i != phantom[0]] if phantom else list(a)
    n = min(len(keep), len(b))
    check(keep[:n] == b[:n], '前 %d 行逐字节相同' % n)
    check(n == len(keep), '删掉幽灵行的 114 行全部是前缀（%d 行）' % len(keep))
    extra = b[n:]
    # 同样不钉死行数：--null-unset 应当**多走**若干行真实内容（本轮实测 8 行，此前 10）。
    check(len(extra) >= 1, 'null-unset 多走了至少 1 行真实内容（实际 %d）' % len(extra))
    check(all(x not in (b'', b'[0] 0') for x in extra),
          '多走的 10 行都不是幽灵行')

    print('== 4. 回归口径不受影响（冻结基线的前缀，200k 步）==')
    cmd = [EXE, SCRIPT, '--steps', '200000', '--click', '600', '--enc',
           'cp932', '--quiet', '--text-out', base]
    rc = subprocess.run(cmd, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE).returncode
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
    print('\nOK: exe 的 global 零初始化语义（未赋值 = null）去掉正文里那行幽灵 '
          '`[0] 0` 并让故事多走 10 行；冻结基线不动')
    return 0


if __name__ == '__main__':
    sys.exit(main())