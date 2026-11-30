#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：构建目标的覆盖面——`all` 不产窗口二进制，必须用 `everything`。

为什么（2026-12-01，第 51/52 轮连续踩了两次）：`Makefile` 里

    all: $(BIN)        # $(BIN) = bin/fvm（headless），**不含** bin/fvp.exe
    win32: $(WIN32_BIN)
    everything: all win32 play

改共享源（`src/syscall.c`、`src/vm.c`、`src/gfx.c`…）后只跑 `make all`，窗口跑的
还是旧 `bin/fvp.exe`：

- 第 51 轮：`verify_scene_replay` 差 50148 px（live vs replay），其实是窗口二进制没重编；
- 第 52 轮：标题背景实验先量到 6.84（旧二进制），删掉 `bin/fvp.exe` 重编后才量到 28.43。

本门禁静态校验 Makefile（不执行 make，避免与套件并发）：

  1. 存在 `everything` 目标，且它依赖 `all`、`win32`（以及 `play`）；
  2. `.PHONY` 里有 `everything`；
  3. `all:` 的依赖不含 `$(WIN32_BIN)`/`bin/fvp`（记录"all 不产窗口二进制"这条事实）。

缺 `Makefile` 时 SKIP 并返回 0。用法：python tests/verify_makefile_targets.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
MAKEFILE = os.path.join(FVP, 'Makefile')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    if not os.path.isfile(MAKEFILE):
        print('SKIP: 缺 Makefile')
        return 0
    text = open(MAKEFILE, encoding='utf-8', errors='replace').read()

    m = re.search(r'^everything:([^\n]*)', text, re.M)
    check(m is not None, 'Makefile 有 everything 目标')
    if m is not None:
        deps = m.group(1).split()
        check('all' in deps, 'everything 依赖 all（实际 %s）' % deps)
        check('win32' in deps, 'everything 依赖 win32（实际 %s）' % deps)
        check('play' in deps, 'everything 依赖 play（实际 %s）' % deps)

    check(re.search(r'^\.PHONY:.*\beverything\b', text, re.M) is not None,
          '.PHONY 里声明了 everything')

    m = re.search(r'^all:([^\n]*)', text, re.M)
    check(m is not None, 'Makefile 有 all 目标')
    if m is not None:
        deps = m.group(1)
        check('WIN32_BIN' not in deps and 'fvp' not in deps,
              'all 不直接依赖窗口二进制（实际 %r）——所以改共享源后要 make everything'
              % deps.strip())

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: make everything = all + win32 + play；改共享源后用它，'
          '否则窗口二进制可能没重编')
    return 0


if __name__ == '__main__':
    sys.exit(main())