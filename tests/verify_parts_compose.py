#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_parts_compose.py -- 钉住「表情部件按位图头坐标合成」这条语义。

背景（docs/render-model.md §1.4）：`PartsSelect(partsId, frame)` 把该帧**按 parts
位图头的 x/y 直接贴进目标 graph 纹理**，不是独立图元。真紅例：body 1366×1905、
头 (884,709)；表情 227×181、头 (508,161)，第 13 帧贴上去正好落在脸部。

本门禁只做静态检查（读 src/gfx.c 的源码文本），不跑游戏、不改像素：

  1. `parts_apply()` 存在；
  2. 它把 overlay 的 x/y 取自 `p->tex->img.x` / `.y`（位图头），不是 0、不是 prim；
  3. `gfx_parts_load/assign/select/release` 四个入口都在；
  4. 合成后必须 `slot_drop_compo` + `compo_version++`（否则贴图不会刷新）。
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GFX = os.path.join(ROOT, 'src', 'gfx.c')


def main():
    src = io.open(GFX, encoding='utf-8').read()
    fails = []

    m = re.search(r'static int parts_apply\(Gfx \*g, int parts_id\)', src)
    if not m:
        print('FAIL parts_apply() not found')
        return 1
    body = src[m.start():m.start() + 4000]

    if not re.search(r'o->x\s*=\s*p->tex->img\.x;', body):
        fails.append('overlay x is not taken from the parts header (img.x)')
    if not re.search(r'o->y\s*=\s*p->tex->img\.y;', body):
        fails.append('overlay y is not taken from the parts header (img.y)')
    if 'slot_drop_compo(s)' not in body:
        fails.append('composite cache not dropped after parts update')
    if 'compo_version++' not in body:
        fails.append('compo_version not bumped after parts update')

    for fn in ('gfx_parts_load', 'gfx_parts_assign', 'gfx_parts_select',
               'gfx_parts_release'):
        if fn + '(' not in src:
            fails.append('%s() missing' % fn)

    if fails:
        for f in fails:
            print('FAIL %s' % f)
        print('RESULT: FAIL (%d)' % len(fails))
        return 1
    print('parts_apply uses header x/y, drops composite, bumps version; '
          '4 entry points present')
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())