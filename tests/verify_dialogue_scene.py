#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_dialogue_scene.py -- 正文「常规对话框」那一帧的离线验收。

`verify_narration_scene.py` 验的是**浮游旁白**（图元 551 在显式几何 (461,435)、
面板 1024×540）。但正文还有另一种形态：**常规对话框**——脚本用窗口设置函数的
缺省几何，画布落点 (431,880)、`TextBuff` 面板 1024×202，并带**名字牌**
（图元 552 / 层 8）。

本门禁把这一帧也钉住：

  1. 窗口按状态触发导出：`--dump-scene-prim 551:255 --dump-scene-xy 431,880`
     —— 等到图元 551 是 type-5、绑定层有字、alpha=255、且自身 xy 正好是
     (431,880) 的那一帧（同一帧截图，随后立即退出）；
  2. 解 FVPS（`tests/fvps.py`，与旁白门禁共用解析器）并断言：
     - 图元 `551`：type=5、tw=0、draw=1、alpha=255、xy=(431,880)；
     - 正文层 `tw0`：字模格 39×19、面板 **1024×202**、有文字；
       `TextFormat` 的 `fmt[3]=27` 是脚本级设置（与旁白帧同一份样式块，**不是**
       按几何分支改的），所以这里也应是 27；
     - 名字牌：图元 `552` type=5、tw=8、draw=1、alpha=255、xy=(375,852)，
       层 `tw8` 面板 431×162、有文字；
     - 层 9（图元 `553`「空」）`draw=1` 但 `alpha=0` → 不上屏（用户要求 #1）；
  3. `bin/fvp.exe --scene` 回放同一帧，与窗口截图**逐字节**比对。

缺 exe / 游戏数据时 SKIP 并返回 0。

用法：python tests/verify_dialogue_scene.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from fvps import parse_scene, prim_abs_xy  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'c')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
SCRIPT = os.path.join(GAME, 'iroseka.hcb')
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')
RUN_S = 90         # 常规对话框比旁白晚出现（实测 ~57 s 墙钟），状态触发只是上限

fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)
    return ok


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    if not os.path.isfile(SCRIPT):
        print('SKIP: 缺游戏数据 %s' % SCRIPT)
        return 0
    os.makedirs(OUT, exist_ok=True)
    scene = os.path.join(OUT, 'dialogue.fvps')
    shot = os.path.join(OUT, 'dialogue-live.bmp')
    shot2 = os.path.join(OUT, 'dialogue-replay.bmp')
    log = os.path.join(OUT, 'dialogue-live.log')
    log2 = os.path.join(OUT, 'dialogue-replay.log')
    for p in (scene, shot, shot2, log, log2):
        if os.path.isfile(p):
            os.remove(p)

    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb',
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', str(RUN_S), '--no-audio',
            '--screenshot', shot,
            '--dump-scene', scene, '--dump-scene-prim', '551:255',
            '--dump-scene-xy', '431,880',
            '--log', log]
    try:
        proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=240)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 240 s 没有退出')
        return 1
    if proc.returncode != 0:
        print('FAIL: 窗口退出码 %d' % proc.returncode)
        return 1
    if not os.path.isfile(scene) or not os.path.isfile(shot):
        print('FAIL: 没有产出场景/截图（状态触发没等到？改看 %s）' % log)
        return 1

    sc = parse_scene(scene)
    if sc is None:
        print('FAIL: 场景文件解不动')
        return 1
    print('scene v%d %dx%d, graphs %d, prims %d, texts %d'
          % (sc['version'], sc['w'], sc['h'], len(sc['graphs']),
             len(sc['prims']), len(sc['texts'])))
    check(sc['version'] == 5, 'FVPS v5（文本带 TextFormat 参数 + size_h_set）')

    by = {p['id']: p for p in sc['prims']}

    print('== 1. 正文图元 551：缺省几何 (431,880) ==')
    p551 = by.get(551)
    ok = check(p551 is not None, '正文图元 551 在场景里')
    if ok:
        check(p551['type'] == 5, '551 是文本图元（type=5）')
        check(p551['tw'] == 0, '551 绑定正文层 0')
        check(p551['draw'] == 1, '551 draw=1')
        check(p551['alpha'] == 255, '551 alpha=255（在画面上，实际 %d）'
              % p551['alpha'])
        xy = prim_abs_xy(sc, 551)
        print('  551 xy=%d,%d abs=%s（缺省几何 (230×1.875, 522×1.6875)）'
              % (p551['x'], p551['y'], xy))
        check(xy == (431, 880), '551 绝对坐标 = (431,880)')

    print('== 2. 正文层 tw0：面板 1024×202 ==')
    tw0 = sc['texts'].get(0)
    ok = check(tw0 is not None, '正文层 0 在场景里')
    if ok:
        check(tw0['lines'], '正文层 0 有文字（%d 行）' % len(tw0['lines']))
        check(tw0['s0'] == 39 and tw0['s1'] == 19,
              'TextSize = 39x19（实际 %dx%d）' % (tw0['s0'], tw0['s1']))
        check(tw0['pw'] == 1024 and tw0['ph'] == 202,
              'TextBuff 面板 = 1024x202（实际 %dx%d）' % (tw0['pw'], tw0['ph']))
        check(tw0['size_h_set'] == 1,
              '正文层 size_h_set=1（脚本 TextSize 写过高度）')
        check(tw0['fmt'][3] == 27,
              'TextFormat fmt[3]=27 是脚本级样式（与旁白帧同值，实际 %d）'
              % tw0['fmt'][3])

    print('== 3. 名字牌 552 / 层 8 ==')
    p552 = by.get(552)
    ok = check(p552 is not None, '名字牌图元 552 在场景里')
    if ok:
        check(p552['type'] == 5 and p552['tw'] == 8, '552 是 type-5、绑定层 8')
        check(p552['draw'] == 1, '552 draw=1')
        check(p552['alpha'] == 255, '552 alpha=255（在画面上，实际 %d）'
              % p552['alpha'])
        xy = prim_abs_xy(sc, 552)
        check(xy == (375, 852), '552 绝对坐标 = (375,852)（实际 %s）' % (xy,))
    tw8 = sc['texts'].get(8)
    ok = check(tw8 is not None, '名字层 8 在场景里')
    if ok:
        check(tw8['lines'], '名字层 8 有文字（%d 行）' % len(tw8['lines']))
        check(tw8['pw'] == 431 and tw8['ph'] == 162,
              'TextBuff 面板 = 431x162（实际 %dx%d）' % (tw8['pw'], tw8['ph']))
        check(tw8['s0'] == 39, 'TextSize 宽度 = 39（实际 %d）' % tw8['s0'])
        check(tw8['size_h_set'] == 0,
              '名字层 size_h_set=0：高度分量**没被脚本写过**（32 只是结构体初值），'
              '实际字号取版面表的 34 —— 场景回放必须带这个标志才画得一样')

    print('== 4. 要求 #1：层 9 不画 ==')
    p553 = by.get(553)
    ok = check(p553 is not None, '章节标题图元 553（层 9）在场景里')
    if ok:
        check(p553['tw'] == 9, '553 绑定层 9')
        check(p553['draw'] == 1, '553 draw=1')
        check(p553['alpha'] == 0,
              '553 alpha=0（不上屏；若变红说明层 9 开始被画）')

    print('== 5. --scene 回放逐字节一致 ==')
    argv2 = [SHELL, '--game', GAME, '--script', 'iroseka.hcb', '--no-audio',
             '--scale', '1', '--scene', scene, '--run-seconds', '1.5',
             '--screenshot', shot2, '--log', log2]
    try:
        proc = subprocess.run(argv2, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=120)
    except subprocess.TimeoutExpired:
        print('FAIL: --scene 回放没有退出')
        return 1
    if proc.returncode != 0 or not os.path.isfile(shot2):
        print('FAIL: --scene 回放失败（rc=%s）' % proc.returncode)
        return 1
    a = read_bytes(shot)
    b = read_bytes(shot2)
    same = a == b
    if not same and len(a) == len(b) and a[:54] == b[:54]:
        diff = sum(1 for x, y in zip(a[54:], b[54:]) if x != y)
        print('  pixel bytes differ: %d / %d' % (diff, len(a) - 54))
    check(same, '--scene 回放与窗口实时帧逐字节一致（常规对话框帧）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 常规对话框帧可离线验：551 @ (431,880)/面板 1024×202、'
          '名字牌 552 @ (375,852)/431×162、层 9 不上屏、回放逐字节一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())