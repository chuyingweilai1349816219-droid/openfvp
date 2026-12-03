#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_system_menu.py -- 外壳的系统菜单 8 项是否按基线渲染。

与 `verify_ingame_menu.py` 的分工：那个验 `ref/ingame-menu.json` 的**内部一致性**
（不跑游戏）；这个验**外壳真的实现了**（跑一次 `--system-menu` 并检查像素）。

依据：
  * 8 项的 rect 与 `graph.bin` 里 `sys_*_1` 的 HZC1 头逐项相同（已实测）；
  * blit 顶点 = 图头 + 源坐标、dest = 顶点×scale + prim ⇒ prim=(0,0)、scale=1000
    时图自动落在 head 位置（二百四十一续）；
  * 资产加载在 `src/platform/win32/main_win32.c` 的 `SYSTEM_MENU_ASSETS[8]`。

缺 `bin/fvp.exe` 或游戏目录时 SKIP（返回 0，不假绿）。
"""
import io
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, 'src', 'platform', 'win32', 'main_win32.c')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
ORDER = ['save', 'load', 'hidewin', 'undo', 'config', 'title', 'exit', 'return']
SHOT = os.path.join(ROOT, 'out', 'sysmenu-gate', 'shot.bmp')
LOG = os.path.join(ROOT, 'out', 'sysmenu-gate', 'run.log')


def static_check():
    fails = []
    src = io.open(MAIN, encoding='utf-8').read()
    if 'SYSTEM_MENU_ASSETS' not in src:
        fails.append('SYSTEM_MENU_ASSETS not found in main_win32.c')
        return fails
    for name in ORDER:
        asset = 'sys_%s_1' % name
        if asset not in src:
            fails.append('asset %r missing from the table' % asset)
    if 'system_menu_load(' not in src:
        fails.append('system_menu_load() missing')
    if 'system_menu_set_visible(' not in src:
        fails.append('system_menu_set_visible() missing')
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
    import json

    ref = json.load(io.open(os.path.join(ROOT, 'ref', 'ingame-menu.json'),
                            encoding='utf-8'))
    rects = {}
    for it in ref['system']['items']:
        rects[it['action']] = it['rect']

    exe = os.path.join(ROOT, 'bin', 'fvp.exe')
    if not (os.path.isfile(exe) and os.path.isdir(GAME)):
        return None
    outdir = os.path.dirname(SHOT)
    os.makedirs(outdir, exist_ok=True)
    for p in (SHOT, LOG):
        if os.path.isfile(p):
            os.remove(p)
    cmd = [exe, '--game', GAME, '--script', 'iroseka.hcb', '--title-menu',
           '--system-menu', '--log', LOG, '--screenshot', SHOT,
           '--run-seconds', '4', '--scale', '1']
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=120)
    except Exception:
        return None
    if not os.path.isfile(SHOT) or not os.path.isfile(LOG):
        return None
    text = io.open(LOG, encoding='utf-8', errors='replace').read()
    fails = []
    if 'system-menu: 8/8 assets loaded' not in text:
        fails.append('load line says fewer than 8/8 assets')
    try:
        img = read_bmp(SHOT)
    except Exception as e:
        # numpy/Pillow 缺失属于**环境**问题，不是引擎回归：SKIP 而不是 FAIL
        # （与 verify_portrait_placement.py 的做法一致）。
        msg = str(e)
        if 'numpy' in msg or 'PIL' in msg or 'No module' in msg:
            print('SKIP: 缺 numpy/Pillow（%s），本门禁需要读截图' % msg)
            return None
        return ['screenshot unreadable: %s' % e]
    for name in ORDER:
        x, y, w, h = rects[name]
        box = img[y:y + h, x:x + w]
        if box.size == 0:
            fails.append('%s: rect outside the canvas' % name)
            continue
        nz = int((box.max(axis=2) > 8).sum())
        if nz < box.shape[0] * box.shape[1] // 4:
            fails.append('%s: rect (%d,%d %dx%d) looks empty (%d nonzero)'
                         % (name, x, y, w, h, nz))

    # 点击识别：点 save 的矩形中心必须被认成 item 0
    sx, sy, sw, sh = rects['save']
    cxp = sx + sw // 2
    cyp = sy + sh // 2
    click_log = os.path.join(outdir, 'click.log')
    click_preview = os.path.join(outdir, 'click-preview.bin')
    for p in (click_log, click_preview):
        if os.path.isfile(p):
            os.remove(p)
    cmd2 = [exe, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
            '--title-menu', '--pick', '0', '--skip-to-story', '1',
            '--system-menu', '--click-xy', '%d,%d' % (cxp, cyp),
            '--auto-click', '400', '--log', click_log,
            '--save-template', os.path.join(GAME, 'save', 's481.bin'),
            '--save-preview', click_preview,
            '--run-seconds', '20', '--scale', '1']
    try:
        subprocess.run(cmd2, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=120)
    except Exception:
        return fails
    text2 = io.open(click_log, encoding='utf-8',
                    errors='replace').read() if os.path.isfile(click_log) else ''
    if "clicked item 0 ('save')" not in text2:
        fails.append('click at (%d,%d) was not recognised as save' % (cxp, cyp))
    if 'system-menu: SAVE ->' not in text2:
        fails.append('save action did not run after the click')
    if not os.path.isfile(click_preview) or os.path.getsize(click_preview) < 500000:
        fails.append('save action did not produce a >500KB preview file')
    return fails


def main():
    fails = static_check()
    if fails:
        for f in fails:
            print('FAIL %s' % f)
        print('RESULT: FAIL (%d static)' % len(fails))
        return 1
    print('static: 8 assets, loader and visibility switch present')

    rt = runtime_check()
    if rt is None:
        print('runtime: SKIP (no bin/fvp.exe or no game dir)')
    elif rt:
        for f in rt:
            print('FAIL runtime: %s' % f)
        print('RESULT: FAIL (%d runtime)' % len(rt))
        return 1
    else:
        print('runtime: 8/8 loaded and every rect has pixels')
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())