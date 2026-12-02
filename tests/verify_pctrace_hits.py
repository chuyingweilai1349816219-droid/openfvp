#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_pctrace_hits.py —— `scripts/pctrace-hits.py` 的门禁（6 项）。

工具本身只做统计，但统计口径错了会让诊断全错（历史上就吃过"把相邻地址当成
目标地址"的亏），所以钉住四条行为：
  1. 单点计数正确；
  2. `LO..HI` 区间输出 distinct / hits 两项；
  3. `--top N` 只影响区间目标的明细；
  4. `--require ADDR` 在次数为 0 时退出码 1、> 0 时退出码 0。

用临时 trace 文件（不依赖游戏数据），因此可在 CI 跑。
"""
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(ROOT, 'scripts', 'pctrace-hits.py')
PY = sys.executable

fails = []
passes = 0


def check(cond, msg):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(msg)


def run(args):
    p = subprocess.run([PY, '-X', 'utf8', TOOL] + args,
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main():
    trace = io.StringIO()
    # 0x100 三次、0x101 一次、0x200 五次、0x201 两次
    for pc, n in ((0x100, 3), (0x101, 1), (0x200, 5), (0x201, 2)):
        for _ in range(n):
            trace.write('%x\n' % pc)
    fd, path = tempfile.mkstemp(suffix='.txt')
    os.close(fd)
    io.open(path, 'w', encoding='utf-8', newline='\n').write(trace.getvalue())
    try:
        rc, out = run([path, '0x100', '0x101'])
        # 工具统一用 "%05X" 宽度（与 docs/ 里其它地址写法一致）
        check('0x00100  3' in out, '单个地址 0x100 应记 3 次：%r' % out)
        check('0x00101  1' in out, '单个地址 0x101 应记 1 次：%r' % out)

        rc, out = run([path, '0x100..0x101'])
        check('distinct=2' in out and 'hits=4' in out,
              '区间 0x100..0x101 应 distinct=2 hits=4：%r' % out)

        rc, out = run([path, '0x200..0x201', '--top', '1'])
        detail = [ln for ln in out.splitlines() if ln.startswith('   0x')]
        check(len(detail) == 1 and '0x00200' in detail[0],
              '--top 1 只应列出 0x200 一条明细：%r' % out)

        rc, out = run([path, '--require', '0x100'])
        check(rc == 0 and 'ok' in out, '--require 命中时应退出 0：%r' % out)
        rc, out = run([path, '--require', '0x999'])
        check(rc == 1 and 'MISSING' in out,
              '--require 未命中时应退出 1：rc=%d %r' % (rc, out))
    finally:
        os.unlink(path)

    print('verify_pctrace_hits: %d passed, %d failed' % (passes, len(fails)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())