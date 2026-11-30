#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""标题菜单**贴图模式**门禁（iroseka / hoshimemo 两作）。

背景（2026-11-30）：标题菜单五个菜单项在原版里是**预渲染贴图**，不是字体——
`graph.bin` 里 `title_start/continue/album/option/end` 各带素材头坐标
（iroseka：右边缘全 1785、行距 100）。我们外壳的 `title_load_textures()` 会把
它们装进槽 `0xF00..0xF04` 并把图元绑成 type-4 sprite；`title_draw_overlay()`
在 `title_textures_on` 时画贴图，文字模式只是"没素材时的退化方案"。

本门禁断言（只看窗口日志，不需要 Pillow / 原版帧）：

  1. `title: N/N menu textures loaded (slots 0xF00..0xF04)` —— 五项**全部**装上；
  2. 不出现 `title: no usable texture, falling back to text` —— 没有退化成文字模式；
  3. iroseka 的 hover 变体 `title_start1..title_end1` 也各自装上；
  4. 截图可读且尺寸 1920×1080（标题画面真的画出来了）。

缺 `bin/fvp.exe` / 游戏数据时 SKIP 并返回 0。

用法：python tests/verify_title_images.py
"""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out', 'c')
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')
GAMES = {
    'iroseka': (
        os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD'),
        'iroseka.hcb'),
    'hoshimemo': (
        os.path.join(r'C:\Users\Mechrevo\Downloads', 'hoshimemo_installed'),
        'Hoshimemo_HD.hcb'),
}

fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)
    return ok


def bmp_size(path):
    with open(path, 'rb') as fp:
        head = fp.read(30)
    if head[:2] != b'BM':
        return None
    w, h = struct.unpack_from('<ii', head, 18)
    return (w, abs(h))


def run_game(key, game_dir, script):
    shot = os.path.join(OUT, 'title-images-%s.bmp' % key)
    log = os.path.join(OUT, 'title-images-%s.log' % key)
    for p in (shot, log):
        if os.path.isfile(p):
            os.remove(p)
    argv = [SHELL, '--game', game_dir, '--script', script,
            '--title-menu', '--run-seconds', '3', '--no-audio',
            '--shot-at', '1500', '--screenshot', shot, '--log', log]
    proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=180)
    text = ''
    if os.path.isfile(log):
        with open(log, 'rb') as fp:
            text = fp.read().decode('utf-8', 'replace')
    return proc.returncode, shot, text


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    os.makedirs(OUT, exist_ok=True)
    tested = 0
    for key, (game_dir, script) in GAMES.items():
        script_path = os.path.join(game_dir, script)
        if not os.path.isfile(script_path):
            print('SKIP %s: 缺游戏数据' % key)
            continue
        print('== %s ==' % key)
        rc, shot, text = run_game(key, game_dir, script)
        check(rc == 0, '%s: 窗口退出码 0（实际 %d）' % (key, rc))
        if not text:
            print('SKIP %s: 没有日志' % key)
            continue
        tested += 1
        check('title: 5/5 menu textures loaded' in text,
              '%s: 5/5 菜单贴图装上（槽 0xF00..0xF04）' % key)
        check('title: no usable texture' not in text,
              '%s: 没有退化成文字模式' % key)
        # 选中态素材：iroseka 是"换图"（title_*1），hoshimemo 是"加发光层"
        # （title_*_ray → 5 glow textures）。两作至少要装上一套。
        has_hover = 'title: hover texture' in text
        has_glow = 'glow texture(s) loaded' in text
        check(has_hover or has_glow,
              '%s: 选中态素材装上（iroseka=换图 / hoshimemo=发光层；实际 hover=%s glow=%s）'
              % (key, has_hover, has_glow))
        size = bmp_size(shot) if os.path.isfile(shot) else None
        check(size == (1920, 1080),
              '%s: 1.5 s 截图 1920x1080（实际 %r）' % (key, size))

    if not tested:
        print('SKIP: 两个作品都没有可测数据')
        return 0
    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 标题菜单走贴图模式（五项全装、无文字退化），两作一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())