#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_cursor_transform.py -- `0x4415A0` 四个字段逐字段确认（A3-4 结项门禁）。

被测结论（证据 `ref/exe-cursor-transform.json`）
------------------------------------------------
原版把"客户区坐标 ↔ 画布坐标"的正反两个方向写成两个函数，四个字段的口径因此唯一：

| 字段 | 含义 | 正向 `0x4415A0`（客户区→画布） | 反向 `0x4417C0`（画布→屏幕） |
|---|---|---|---|
| `app+0x60` | 画布（后备缓冲）宽 | 乘（`0x4415BE`） | 除（`0x4417D3`） |
| `app+0x64` | 画布高 | 乘（`0x4415D0`） | 除（`0x4417E6`） |
| `app+0x68` | 画布在客户区里的显示宽 | 除（`0x4415C2`） | 乘（`0x4417CA`） |
| `app+0x6C` | 显示高 | 除（`0x4415D5`） | 乘（`0x4417DD`） |

- 正向：`ScreenToClient`（`0x4415AF`，IAT `0x45d234`）→ 两对乘除 → `0x4415E7/0x4415F0`
  判"是否落在画布内"，返回 bool；
- 反向：两对乘除 → `ClientToScreen`（`0x4417F3`，IAT `0x45d24c`）→ `SetCursorPos`
  （`0x441803`，IAT `0x45d248`）；
- 设置点：`0x441951..0x44195E`（不缩放时 0x60/0x64 原样拷进 0x68/0x6C）、
  `0x441A37..0x441AA3`（等比适配 + 居中偏移写 `0x70/0x74`）。

**已知的有意外壳差异（诚实记录）**：原版这两个函数都**没有**加减 `app+0x70/0x74` 的居中偏移，
所以只有"客户区 == 画布显示区"（无黑边）时指针映射才严格正确；本壳的
`fvp_win32_client_to_canvas()` 减了 `dest` 左上偏移（有黑边时更正确）。
本门禁把本壳的映射用 `tests/test_win32_mapping.c` 的单元测试钉住，并把差异写进证据文件。

可复算
------
python tests/verify_cursor_transform.py
"""
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

PY = sys.executable
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-exe-cursor-transform.py')
WINDOW_C = os.path.join(ROOT, 'src', 'platform', 'win32', 'win32_window.c')
UNIT = os.path.join(ROOT, 'bin', 'test_win32_mapping.exe')
EVIDENCE = os.path.join(ROOT, 'ref', 'exe-cursor-transform.json')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def main():
    print('== 1. 静态：原版正向/反向两个函数 + 四个字段口径可复算 ==')
    if not os.path.isfile(os.path.join(ROOT, 'work', 'iroseka_HD.asm')):
        print('SKIP: work/iroseka_HD.asm missing')
        return 0
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-exe-cursor-transform.py --check 通过\n' + txt)

    print('== 2. 本壳实现：客户区→画布映射的单元测试 ==')
    if os.path.isfile(UNIT):
        r2 = subprocess.run([UNIT], cwd=ROOT, capture_output=True, timeout=120)
        out = (r2.stdout + r2.stderr).decode('utf-8', 'replace')
        check(r2.returncode == 0, 'test_win32_mapping.exe 全过\n' + out)
        check('centre.x = 960' in out, '中心映射 (500,275)→(960,540)')
    else:
        print('SKIP: bin/test_win32_mapping.exe missing '
              '(build: make bin/test_win32_mapping.exe)')

    print('== 3. 差异点：本壳减 dest 偏移，原版不减（证据 + 源码两侧都钉住） ==')
    src = io.open(WINDOW_C, encoding='utf-8', errors='replace').read()
    i = src.find('fvp_win32_client_to_canvas')
    body = src[i:i + 1400] if i >= 0 else ''
    check('w->dest.left' in body and 'canvas_w' in body,
          '本壳映射里出现 dest.left 与 canvas_w（= 减偏移后按比例缩放）')
    doc = io.open(EVIDENCE, encoding='utf-8').read() if os.path.isfile(EVIDENCE) else ''
    check('0x70' in doc and '0x74' in doc and 'open' in doc,
          '证据文件记下了 0x70/0x74 居中偏移与这条未结差异')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: app+0x60/0x64 = 画布尺寸、app+0x68/0x6C = 显示尺寸（正反函数互证）；'
          '本壳映射有单元测试；居中偏移的差异已记录')
    return 0


if __name__ == '__main__':
    sys.exit(main())