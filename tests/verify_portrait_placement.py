#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：窗口路径下立绘按 exe 语义 1:1 落点（不再是"底边中点锚"）。

依据（A 类，静态分析）：

- `ref/exe-sprite-blit.json`：`0x42AE40` 的 dest 就是调用方传的 `(x,y)`，
  之后只做画布裁剪，**没有** `(W-w)/2` 也没有底边锚点（`no_canvas_centring: true`）；
- `0x438AB0..0x438B90`：`0x438AB0` 只沿父链把 `prim+0x14/0x16` 累加，
  `0x438B85` 直接把累加后的 `(x,y)` 交给 `0x42AE40`。

`docs/render-model.md` §2.2 的"立绘底边中点锚"是早期出图试出来的版式（B 类），
不是 exe 事实。第 50 轮把 `exe_leaf` 路径（窗口默认开）改成 1:1；旧版式只保留在
`--legacy-frames` 里给冻结基线用。

本门禁证明改动**在窗口路径里生效**（基线帧不含可见立绘的落点差异，离线
`verify_gfx` 仍是 289 px，所以只能这样验）：

  1. 默认（exe_leaf=1）与 `--legacy-frames` 两帧必须在**右半画面**有差异
     （立绘在右侧）；
  2. 默认帧不是黑屏（不是渲染失败）。

缺 `bin/fvp.exe`/游戏数据/Pillow 时 SKIP 并返回 0。

用法：python tests/verify_portrait_placement.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
RUN_S = 22

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def shot(tag, extra):
    path = os.path.join(OUT, 'portrait-%s.bmp' % tag)
    log = os.path.join(OUT, 'portrait-%s.log' % tag)
    for p in (path, log):
        if os.path.isfile(p):
            os.remove(p)
    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
            '--title-menu', '--pick', '0', '--run-seconds', str(RUN_S),
            '--no-audio', '--screenshot', path, '--log', log] + extra
    print('run: ' + ' '.join(argv[1:]))
    subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=RUN_S + 90)
    return path


def main():
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        print('SKIP: 缺 Pillow/numpy（这是可选门禁）')
        return 0
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    if not os.path.isfile(os.path.join(GAME, 'iroseka.hcb')):
        print('SKIP: 缺游戏数据')
        return 0
    os.makedirs(OUT, exist_ok=True)

    a = shot('new', [])
    b = shot('legacy', ['--legacy-frames'])
    check(os.path.isfile(a) and os.path.isfile(b), '两次截图都产出')
    if not (os.path.isfile(a) and os.path.isfile(b)):
        return 1
    ia = np.asarray(Image.open(a).convert('RGB')).astype(int)
    ib = np.asarray(Image.open(b).convert('RGB')).astype(int)
    check(ia.shape == ib.shape and ia.shape[0] > 100,
          '两张图尺寸一致且非空（%s）' % (ia.shape,))
    d = np.abs(ia - ib).max(axis=2)
    total = int((d > 0).sum())
    right = int((d[:, d.shape[1] // 2:] > 0).sum())
    check(total > 0, '默认与 --legacy-frames 有差异（%d px）' % total)
    check(right > 0,
          '右半（立绘侧）也有差异（%d px）——立绘落点确实变了' % right)
    check(float(ia.mean()) > 1.0, '默认帧不是黑屏（mean %.1f）' % float(ia.mean()))

    for p in (a, b):
        if os.path.isfile(p):
            os.remove(p)
    for tag in ('new', 'legacy'):
        log = os.path.join(OUT, 'portrait-%s.log' % tag)
        if os.path.isfile(log):
            os.remove(log)
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 窗口路径的立绘按 exe 1:1 落点（与 --legacy-frames 的旧版式不同，'
          '右半立绘侧有差异）')
    return 0


if __name__ == '__main__':
    sys.exit(main())