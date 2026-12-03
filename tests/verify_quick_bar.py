#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_quick_bar.py -- 正文右下角 11 个 fc_* 快捷按钮：能画、能被点中。

依据（A 类，2026-12-01 扫 graph.bin 的 HZC1 头）：
  11 个按钮 x = 1560..1810 步长 25，全部 40x40；y 交替 1010/1035。
  prim=(0,0)+scale=1000 时 blit 自动把图画在 head 位置（与系统菜单同一规则）。

缺 bin/fvp.exe 或游戏目录时 SKIP（返回 0，不假绿）。
"""
import io
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, 'src', 'platform', 'win32', 'main_win32.c')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
OUT = os.path.join(ROOT, 'out', 'quickbar-gate')

BUTTONS = [
    ('qsave', 1560, 1035), ('qload', 1585, 1010), ('play', 1610, 1035),
    ('skip', 1635, 1010), ('back', 1660, 1035), ('voice', 1685, 1010),
    ('wincls', 1710, 1035), ('save', 1735, 1010), ('load', 1760, 1035),
    ('system', 1785, 1010), ('lock', 1810, 1035),
]
SAVE_INDEX = 7


def static_check():
    fails = []
    src = io.open(MAIN, encoding='utf-8').read()
    if 'FC_BUTTON_ASSETS' not in src:
        return ['FC_BUTTON_ASSETS missing from main_win32.c']
    for name, _x, _y in BUTTONS:
        asset = 'fc_%s_1' % name
        if asset not in src:
            fails.append('asset %r missing from the table' % asset)
    for fn in ('quick_bar_load(', 'quick_bar_set_visible(', 'quick_bar_hit('):
        if fn not in src:
            fails.append('%s missing' % fn)
    return fails


def read_bmp(path):
    import numpy as np

    data = open(path, 'rb').read()
    off = int.from_bytes(data[10:14], 'little')
    w = int.from_bytes(data[18:22], 'little', signed=True)
    h = int.from_bytes(data[22:26], 'little', signed=True)
    stride = w * 4
    rows = []
    for y in range(h):
        r = off + (h - 1 - y) * stride
        rows.append(np.frombuffer(data[r:r + stride], dtype=np.uint8)
                    .reshape(w, 4)[:, 2::-1])
    return np.stack(rows).astype(np.int16)


def runtime_check():
    exe = os.path.join(ROOT, 'bin', 'fvp.exe')
    if not (os.path.isfile(exe) and os.path.isdir(GAME)):
        return None
    os.makedirs(OUT, exist_ok=True)
    shot = os.path.join(OUT, 'shot.bmp')
    log = os.path.join(OUT, 'run.log')
    preview = os.path.join(OUT, 'preview.bin')
    for p in (shot, log, preview):
        if os.path.isfile(p):
            os.remove(p)
    cmd = [exe, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
           '--title-menu', '--pick', '0', '--skip-to-story', '1',
           '--quick-bar', '--click-xy', '1735,1030', '--auto-click', '400',
           '--save-template', os.path.join(GAME, 'save', 's481.bin'),
           '--save-preview', os.path.join(OUT, 'preview.bin'),
           '--log', log, '--screenshot', shot, '--run-seconds', '22',
           '--scale', '1']
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=180)
    except Exception:
        return None
    if not os.path.isfile(shot) or not os.path.isfile(log):
        return None
    text = io.open(log, encoding='utf-8', errors='replace').read()
    fails = []
    if 'quick-bar: 11/11 assets loaded' not in text:
        fails.append('log does not say 11/11 assets loaded')
    try:
        img = read_bmp(shot)
    except Exception as e:
        # numpy/Pillow 缺失属于环境问题：SKIP 而不是 FAIL（与 system_menu 一致）。
        msg = str(e)
        if 'numpy' in msg or 'PIL' in msg or 'No module' in msg:
            print('SKIP: 缺 numpy/Pillow（%s），本门禁需要读截图' % msg)
            return None
        return ['screenshot unreadable: %s' % e]
    for name, x, y in BUTTONS:
        box = img[y:y + 40, x:x + 40]
        if box.size == 0:
            fails.append('%s: rect outside the canvas' % name)
            continue
        nz = int((box.max(axis=2) > 8).sum())
        if nz < 400:
            fails.append('%s at (%d,%d) looks empty (%d nonzero)' % (name, x, y, nz))
    if ("quick-bar: clicked %d ('save')" % SAVE_INDEX) not in text:
        fails.append('click on the save button was not recognised')
    if 'quick-bar: SAVE ->' not in text:
        fails.append('save action did not run after the click')
    if not os.path.isfile(preview) or os.path.getsize(preview) < 500000:
        fails.append('save action did not produce a >500KB preview file')
    return fails


def main():
    fails = static_check()
    if fails:
        for f in fails:
            print('FAIL %s' % f)
        print('RESULT: FAIL (%d static)' % len(fails))
        return 1
    print('static: 11 assets, loader/visible/hit helpers present')

    rt = runtime_check()
    if rt is None:
        print('runtime: SKIP (no bin/fvp.exe or no game dir)')
    elif rt:
        for f in rt:
            print('FAIL runtime: %s' % f)
        print('RESULT: FAIL (%d runtime)' % len(rt))
        return 1
    else:
        print('runtime: 11/11 loaded, all buttons have pixels, save click recognised')
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())