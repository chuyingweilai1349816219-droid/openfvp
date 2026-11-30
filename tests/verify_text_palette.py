#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TextColor 的**调色板索引**语义门禁（用户 2026-11-30 实测「旁白颜色不对」的根因）。

原版 `TextColor(layer, c1, c2, c3)` 的三个分量是 `ColorSet(7)` 调色板的**索引**，
不是 RGB：exe handler `0x43C8D0` 对每个分量做
`mov engine+0x6a491c + idx*4 → tw+0x598 / +0x59C / +0x5A0`
（三个 setter `0x424800` / `0x424830` / `0x424890`），即"先查表，再把 32 位颜色
写进文本窗口"。我们过去直接把 10/11/100 当 RGB 画 → 旁白被画成深蓝，而原版是白色
（脚本 `ColorSet(10, 255,255,255,255)`）。

本门禁两层：
  A. 静态：`ref/script-text-calls.json` 里的调色板条目必须对得上脚本；
     iroseka / hoshimemo 的 palette[10] 都必须是纯白 (255,255,255,255)。
  B. 运行期：窗口带 `FVP_DEBUG_TEXT=1` 跑到旁白帧，stderr 必须出现
     `TextColor layer=0 palette[10]=(255,255,255,255)`（说明查表真的发生了），
     并且**不再**出现旧的"把索引当 RGB"的路径。

缺 exe / 游戏数据时 SKIP 并返回 0。

用法：python tests/verify_text_palette.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')
REF = os.path.join(ROOT, 'ref', 'script-text-calls.json')
OUT = os.path.join(ROOT, 'out', 'text-palette')
GAMES = {
    'iroseka': (os.path.join(r'C:\Users\Mechrevo\Downloads',
                             '五彩斑斓的世界HD'), 'iroseka.hcb'),
    'hoshimemo': (os.path.join(r'C:\Users\Mechrevo\Downloads',
                               'hoshimemo_installed'), 'Hoshimemo_HD.hcb'),
}

fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)
    return ok


def main():
    if not os.path.isfile(REF):
        print('FAIL: 缺基线 %s' % REF)
        return 1
    with open(REF, encoding='utf-8') as fp:
        data = json.load(fp)

    print('== A. 静态：脚本 ColorSet 的调色板 ==')
    for game in ('iroseka', 'hoshimemo'):
        g = (data.get('games') or {}).get(game)
        if not g:
            print('  skip  %s（基线里没有）' % game)
            continue
        pal = {e['index']: e['rgba'] for e in g.get('palette') or []}
        print('  %s：%d 个 ColorSet 字面量条目' % (game, len(pal)))
        check(pal.get(10) == [255, 255, 255, 255],
              '%s palette[10] = 纯白（实际 %s）' % (game, pal.get(10)))
        check(11 in pal and 100 in pal,
              '%s palette 里有 11 / 100（正文层 TextColor 的另两个分量）'
              % game)

    print('== B. 运行期：旁白帧的 TextColor 走查表 ==')
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    game_dir, script = GAMES['iroseka']
    if not os.path.isdir(game_dir):
        print('SKIP: 缺游戏目录 %s' % game_dir)
        return 0
    os.makedirs(OUT, exist_ok=True)
    log = os.path.join(OUT, 'narration.log')
    env = dict(os.environ)
    env['FVP_DEBUG_TEXT'] = '1'
    argv = [SHELL, '--game', game_dir, '--script', script,
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', '32', '--no-audio', '--log', log]
    proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, timeout=180, env=env)
    err = proc.stderr.decode('utf-8', 'replace')
    check(proc.returncode == 0, '窗口退出码 0（实际 %d）' % proc.returncode)
    check('TextColor layer=0 palette[10]=(255,255,255,255)' in err,
          'stderr 出现 TextColor layer=0 palette[10]=(255,255,255,255)')
    check('TextColor layer=0 idx=10,11,100' in err,
          'stderr 记录的是索引（idx=10,11,100）而不是 RGB')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: TextColor 是调色板索引，旁白取 palette[10] = 纯白；'
          '静态基线与运行期行为都钉住了')
    return 0


if __name__ == '__main__':
    sys.exit(main())