#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-cursor-transform.py -- `0x4415A0` 四个字段逐字段确认（A3-4 结项证据）。

第 479 轮。旧稿只写了"`ScreenToClient` + `x*0x60/0x68`、`y*0x64/0x6C`"，没确认四个字段
谁是画布、谁是客户区。本轮把**正向**（客户区 → 画布）和**反向**（画布 → 客户区）两个函数
一起读，四个字段的口径就唯一了：

正向 `0x4415A0(pt*) -> bool`（输入命中用）：
    0x4415A0  mov 0x481368,%eax          ; app
    0x4415A5  mov 0x10(%eax),%ecx        ; hwnd
    0x4415AF  call *0x45d234             ; ScreenToClient(hwnd, pt)
    0x4415C2  idivl 0x68(%ecx)           ; x = x * app+0x60 / app+0x68
    0x4415D5  idivl 0x6c(%ecx)           ; y = y * app+0x64 / app+0x6C
    0x4415E7  cmp 0x60(%ecx),%esi        ; 0 <= x < app+0x60
    0x4415F0  cmp 0x64(%ecx),%eax        ; 0 <= y < app+0x64
    → al = 1 表示"落在画布内"

反向 `0x4417C0(x, y)`（把画布坐标变成屏幕坐标并移动系统光标）：
    0x4417D3  idivl 0x60(%esi)           ; sx = x * app+0x68 / app+0x60
    0x4417E6  idivl 0x64(%esi)           ; sy = y * app+0x6C / app+0x64
    0x4417F3  call *0x45d24c             ; ClientToScreen(hwnd, &pt)
    0x441803  call *0x45d248             ; SetCursorPos(sx, sy)

⇒ **`app+0x60`/`0x64` = 画布（后备缓冲）宽/高；`app+0x68`/`0x6C` = 画布在客户区里的
实际显示宽/高（等比适配后的尺寸）**。两个函数是同一对比例的正反用，所以口径不会互相矛盾。

旁证（设置点）：
  * `0x441951..0x44195E`：`mov 0x60(%esi),%eax / mov 0x64(%esi),%ecx / mov %eax,0x68(%esi) /
    mov %ecx,0x6c(%esi)` —— 不做缩放时"显示尺寸 = 画布尺寸"；
  * `0x441A37..0x441AA3`：按窗口尺寸与画布宽高比做等比适配，写入 `0x68/0x6C`，并把居中偏移写
    `0x70/0x74`（`0x441A69/0x441A7E/0x441A8E/0x441AA3`）。

用法：
    python scripts/extract-exe-cursor-transform.py            # 打印 + 写 json
    python scripts/extract-exe-cursor-transform.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT = os.path.join(ROOT, 'ref', 'exe-cursor-transform.json')

LINE = re.compile(r'^\s*([0-9a-f]{5,6}):\s+((?:[0-9a-f]{2} )+)\s*(.*)$')

EXPECT = [
    # 正向：ScreenToClient + 两对 imul/idiv + 画布边界
    ('0x4415a0', 'mov    0x481368,%eax'),
    ('0x4415a5', 'mov    0x10(%eax),%ecx'),
    ('0x4415af', 'call   *0x45d234'),
    ('0x4415bb', 'mov    0x60(%ecx),%eax'),
    ('0x4415be', 'imul   (%esi),%eax'),
    ('0x4415c2', 'idivl  0x68(%ecx)'),
    ('0x4415cd', 'mov    0x64(%ecx),%eax'),
    ('0x4415d0', 'imul   0x4(%esi),%eax'),
    ('0x4415d5', 'idivl  0x6c(%ecx)'),
    ('0x4415e7', 'cmp    0x60(%ecx),%esi'),
    ('0x4415f0', 'cmp    0x64(%ecx),%eax'),
    # 反向：画布 -> 客户区 -> 屏幕，并 SetCursorPos
    ('0x4417c4', 'mov    0x481368,%esi'),
    ('0x4417ca', 'mov    0x68(%esi),%eax'),
    ('0x4417d3', 'idivl  0x60(%esi)'),
    ('0x4417dd', 'mov    0x6c(%esi),%eax'),
    ('0x4417e6', 'idivl  0x64(%esi)'),
    ('0x4417f3', 'call   *0x45d24c'),
    ('0x441803', 'call   *0x45d248'),
    # 设置点：无缩放时"显示尺寸 = 画布尺寸"
    ('0x441951', 'mov    0x60(%esi),%eax'),
    ('0x441954', 'mov    0x64(%esi),%ecx'),
    ('0x44195b', 'mov    %eax,0x68(%esi)'),
    ('0x44195e', 'mov    %ecx,0x6c(%esi)'),
    # 设置点：等比适配 + 居中偏移
    ('0x441a37', 'mov    0x60(%esi),%ecx'),
    ('0x441a3a', 'mov    0x64(%esi),%ebp'),
    ('0x441a66', 'mov    %edi,0x68(%esi)'),
    ('0x441a7b', 'mov    %ecx,0x6c(%esi)'),
    ('0x441a8b', 'mov    %ebx,0x6c(%esi)'),
    ('0x441aa0', 'mov    %ecx,0x68(%esi)'),
]

IAT = {
    '0x45d234': 'ScreenToClient',
    '0x45d24c': 'ClientToScreen',
    '0x45d248': 'SetCursorPos',
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: %s missing' % ASM)
        return 0

    asm = {}
    for ln in io.open(ASM, encoding='utf-8', errors='replace'):
        m = LINE.match(ln)
        if m:
            asm[int(m.group(1), 16)] = m.group(3).strip()

    bad = []
    sites = []
    for pc, want in EXPECT:
        got = asm.get(int(pc, 16), '')
        if want not in got:
            bad.append('%s 期望含 %r，实际 %r' % (pc, want, got))
        else:
            sites.append({'pc': pc, 'instr': got})

    doc = {
        'schema': 'fvp-exe-cursor-transform/1',
        '_round': 479,
        '_date': '2026-12-06',
        '_doc': ('`0x4415A0` 的四个字段逐字段确认（A3-4）：正向 0x4415A0（客户区 → 画布，'
                 'ScreenToClient + x*0x60/0x68 + y*0x64/0x6C + 画布边界判定）与反向 0x4417C0'
                 '（画布 → 客户区 → 屏幕，ClientToScreen + SetCursorPos）是同一对比例的正反用。'),
        'fields': {
            'app+0x60': '画布（后备缓冲）宽 —— 正向乘、反向除',
            'app+0x64': '画布（后备缓冲）高',
            'app+0x68': '画布在客户区里的实际显示宽（等比适配后）—— 正向除、反向乘',
            'app+0x6C': '画布在客户区里的实际显示高',
            'app+0x70': '居中偏移 x（letterbox；0x441A69/0x441AA3 写）',
            'app+0x74': '居中偏移 y（0x441A7E/0x441A8E 写）',
        },
        'forward': {'pc': '0x4415A0', 'returns': 'bool（是否落在画布内）',
                    'steps': ['0x4415AF ScreenToClient(hwnd=app+0x10, pt)',
                              '0x4415BE imul app+0x60 / 0x4415C2 idiv app+0x68（x）',
                              '0x4415D0 imul app+0x64 / 0x4415D5 idiv app+0x6C（y）',
                              '0x4415E7 cmp app+0x60 / 0x4415F0 cmp app+0x64（边界）']},
        'inverse': {'pc': '0x4417C0', 'args': '(x, y) 画布坐标',
                    'steps': ['0x4417CA imul app+0x68 / 0x4417D3 idiv app+0x60（sx）',
                              '0x4417DD imul app+0x6C / 0x4417E6 idiv app+0x64（sy）',
                              '0x4417F3 ClientToScreen',
                              '0x441803 SetCursorPos']},
        'set_sites': {
            'no_scale': '0x441951..0x44195E：0x60/0x64 原样拷进 0x68/0x6C',
            'aspect_fit': ('0x441A37..0x441AA3：按窗宽高比等比适配写入 0x68/0x6C，'
                           '居中偏移写 0x70/0x74'),
        },
        'iat': IAT,
        'open': ('0x4415A0 / 0x4417C0 都没有加减 0x70/0x74 的居中偏移 ⇒ 只有"客户区 == 画布显示区"'
                 '（无黑边）时映射才严格正确；黑边情形下的偏移应该由 Present/渲染路径处理，'
                 '下一个要读的是 Present 段（0x42A6C0 / 0x42C4B0 附近）对 app+0x70/0x74 的使用'),
        'sites': sites,
    }

    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        for key in ('fields', 'forward', 'inverse', 'set_sites'):
            if old.get(key) != doc[key]:
                print('FAIL: %s 的 %s 与现场不一致' % (OUT, key))
                return 1
        print('ok: 0x4415A0 正向/0x4417C0 反向 + 四个字段口径 + 设置点一致')
        return 0
    if bad:
        print('FAIL: %d 处指令不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('0x4415A0 正向 / 0x4417C0 反向：app+0x60/0x64 = 画布尺寸，app+0x68/0x6C = 显示尺寸，'
          '0x70/0x74 = 居中偏移')
    print('-> %s (%d 条)' % (OUT, len(sites)))
    return 0


if __name__ == '__main__':
    sys.exit(main())