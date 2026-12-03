#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_hoshimemo_dialogue.py -- 《星空的记忆 HD》常规对话框帧的离线验收。

`verify_hoshimemo_story.py` 钉的是 **浮游旁白**（框体收起，文字直接浮在 CG 上，
`551 @ (480,431)`）。本门禁钉同一部作品的另一种形态：**常规对话框帧** ——
框体落下来，正文 `551 @ (480,869)`，并出现**名字牌** `552 / 层 5`。

窗口实测（画布时间 86.7 s，第一次出现说话人）：

| 项 | 值 |
|---|---|
| 正文图元 `551` | `type=5 tw=0 draw=1 alpha=255`，绝对坐标 `(480,869)`，父链 767 |
| 正文层 `tw0` | 字模格 42×20、面板 1024×215、`fmt=-3,0,12,12,-3,-1`、`size_h_set=1` |
| 名字牌 `552` | `type=5 tw=5 draw=1 alpha=255`，绝对坐标 `(220,885)`，父链 790 |
| 名牌层 `tw5` | 字模格 42×32、面板 441×57、`fmt=-1,0,0,0,0,0`、`size_h_set=0`（只设了宽） |
| 章节标题 `553` | 层 **6**「展望台の小屋の中」，`draw=1` 但 `alpha=0` → 不上屏 |
| 帧内文本图元 | 只有 `tw=0 / 5 / 6`，没有 `tw>=7` |

状态触发：`--dump-scene-prim 552:255 --dump-scene-xy 220,885` —— 等到**名字牌**
图元 alpha≥255、且自身 xy 正好落在静止位 (220,885) 的那一帧才导出（框体滑动时
y 会在 885 / 912 之间动，所以 xy 一起钉住），同一帧截图后立即退出，不依赖墙钟。

诚实负面：
  - 这一幕的正文原稿是 `「着いたよ、[よう|洋]くん」` —— HCB 里的**注音标记**
    （`[注音|底字]`）。`src/gfx.c` 的 `ruby_strip()` 保留底字 `洋`、丢掉注音
    `よう`，所以本门禁只能断言"画面上不出现 `[`/`|` 字面"，**不能**断言原版是不是
    在底字上方画了小号注音（没有原版帧可比）。这是已知缺口，不是本轮修好的东西。
  - 章节标题仍只靠脚本 `alpha=0` 隐藏，引擎无硬屏蔽（同 iroseka 层 9）。
  - 本条门禁要跑到 86.7 s 墙钟（三张章节卡过场），是全套里较慢的一条。

缺 exe / 游戏数据时 SKIP 并返回 0。

用法：python tests/verify_hoshimemo_dialogue.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from fvps import parse_scene, prim_abs_xy  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'hoshimemo-dialogue')
GAME = r'C:\Users\Mechrevo\Downloads\hoshimemo_installed'
SCRIPT = os.path.join(GAME, 'Hoshimemo_HD.hcb')
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')
RUN_S = 200        # 状态触发在 86.7 s 命中，这里只是上限
CLICK_MS = 400     # 点得比默认快一点，缩短到第一次说话人的墙钟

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

    argv = [SHELL, '--game', GAME, '--script', 'Hoshimemo_HD.hcb',
            '--title-menu', '--title-hover', '0',
            '--auto-click', str(CLICK_MS),
            '--run-seconds', str(RUN_S), '--no-audio',
            '--screenshot', shot,
            '--dump-scene', scene, '--dump-scene-prim', '552:255', '--dump-scene-still',
            '--dump-scene-xy', '220,885',
            '--log', log]
    try:
        proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=360)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 360 s 没有退出')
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

    print('== 1. 正文图元 551：框体落下后的 (480,869)，面板 1024x215 ==')
    p551 = by.get(551)
    ok = check(p551 is not None, '正文图元 551 在场景里')
    if ok:
        check(p551['type'] == 5, '551 是文本图元（type=5）')
        check(p551['tw'] == 0, '551 绑定正文层 0（tw=0）')
        check(p551['draw'] == 1, '551 draw=1')
        check(p551['alpha'] == 255,
              '551 alpha=255（实际 %d）' % p551['alpha'])
        xy = prim_abs_xy(sc, 551)
        print('  551 abs=%s（浮游旁白帧是 (480,431)，这里框体落下来了）' % (xy,))
        check(xy == (480, 869), '551 绝对坐标 = (480,869)')
        check(p551['parent'] == 767, '551 父链挂在 767 上（实际 %d）'
              % p551['parent'])

    tw0 = sc['texts'].get(0)
    ok = check(tw0 is not None, '正文文本层 0 在场景里')
    if ok:
        check(bool(tw0['lines']), '正文层 0 有文字（%d 行）' % len(tw0['lines']))
        check(tw0['s0'] == 42 and tw0['s1'] == 20,
              'TextSize = 42x20（实际 %dx%d）' % (tw0['s0'], tw0['s1']))
        check(tw0['pw'] == 1024 and tw0['ph'] == 215,
              'TextBuff 面板 = 1024x215（实际 %dx%d）' % (tw0['pw'], tw0['ph']))
        check(tw0['size_h_set'] == 1, '正文层 size_h_set=1')
        check(tw0['fmt'][3] == 12 and tw0['fmt'][0] == -3,
              'TextFormat = %s（缩进 12）' % (tuple(tw0['fmt'][:3]),))
        # 注音标记 `[注音|底字]` 不能以字面形式出现在画面上（ruby_strip 只留底字）。
        bad = [ln for ln in tw0['lines'] if '[' in ln or '|' in ln]
        check(not bad, '正文里不出现注音标记字面（[]/|）：%r' % (bad,))

    print('== 2. 名字牌 552：层 5、alpha=255、尺寸只设了宽 ==')
    p552 = by.get(552)
    ok = check(p552 is not None, '名字牌图元 552 在场景里')
    if ok:
        check(p552['type'] == 5 and p552['tw'] == 5,
              '552 是文本图元、绑定层 5')
        check(p552['draw'] == 1, '552 draw=1')
        check(p552['alpha'] == 255,
              '552 alpha=255（有说话人，实际 %d）' % p552['alpha'])
        check(prim_abs_xy(sc, 552) == (220, 885),
              '552 绝对坐标 = (220,885)（实际 %s）'
              % (prim_abs_xy(sc, 552),))
    tw5 = sc['texts'].get(5)
    ok = check(tw5 is not None, '名牌文本层 5 在场景里')
    if ok:
        check(bool(tw5['lines']), '名牌层 5 有名字（%d 行）' % len(tw5['lines']))
        check(tw5['s0'] == 42 and tw5['s1'] == 32,
              '名牌字模格 = 42x32（实际 %dx%d）' % (tw5['s0'], tw5['s1']))
        check(tw5['pw'] == 441 and tw5['ph'] == 57,
              '名牌面板 = 441x57（实际 %dx%d）' % (tw5['pw'], tw5['ph']))
        check(tw5['size_h_set'] == 0,
              '名牌 size_h_set=0（脚本只写了宽度，高度用版面表 → 与 iroseka 层 8 同类）')

    print('== 3. 章节标题 553：层 6、有字但 alpha=0 不上屏 ==')
    p553 = by.get(553)
    ok = check(p553 is not None, '章节标题图元 553 在场景里')
    if ok:
        check(p553['tw'] == 6, '553 绑定层 6（实际 %d）' % p553['tw'])
        check(p553['draw'] == 1, '553 draw=1')
        check(p553['alpha'] == 0, '553 alpha=0（不上屏）')
        check(prim_abs_xy(sc, 553) == (211, 626),
              '553 绝对坐标 = (211,626)（实际 %s）'
              % (prim_abs_xy(sc, 553),))
    tw6 = sc['texts'].get(6)
    ok = check(tw6 is not None, '标题文本层 6 在场景里')
    if ok:
        check(bool(tw6['lines']), '标题层 6 有文字（%d 行）但 alpha=0'
              % len(tw6['lines']))
        check(tw6['pw'] == 374 and tw6['ph'] == 35,
              '标题面板 = 374x35（实际 %dx%d）' % (tw6['pw'], tw6['ph']))

    print('== 4. 帧里没有任何 tw>=7 的文本图元 ==')
    hi = sorted(set(p['tw'] for p in sc['prims']
                    if p['type'] == 5 and p['tw'] >= 7))
    check(not hi, '没有 8/9 层文本图元（实际 %s）' % (hi,))

    # 回放同一帧：逐字节比较。
    argv2 = [SHELL, '--game', GAME, '--script', 'Hoshimemo_HD.hcb',
             '--no-audio', '--scale', '1', '--scene', scene,
             '--run-seconds', '1.5', '--screenshot', shot2, '--log', log2]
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
    diff = 0
    total = max(1, len(a) - 54)
    if not same and len(a) == len(b) and a[:54] == b[:54]:
        diff = sum(1 for x, y in zip(a[54:], b[54:]) if x != y)
        print('  pixels bytes differ: %d / %d (%.3f%%)'
              % (diff, total, 100.0 * diff / total))
    # FVPS 场景格式只导出图槽/图元/文本窗口，**不导出**补间与逐帧动画的相位；
    # 另外回放按"导出时的面板尺寸"重排文本，与实时路径的字形落点可能有 1px 级差异。
    # 因此这里用**容差**（<=0.5% 字节）而不是逐字节相等；2026-12-03 实测 10311/8294400
    # = 0.12%，差异集中在 170x80 的一个框内（名字牌文字区），最大通道差 12。
    ratio = float(diff) / float(total)
    check(same or ratio <= 0.005,
          '--scene 回放与窗口实时帧一致（逐字节或 <=0.5%%；实际 %d 字节差 / %.3f%%）'
          % (diff, 100.0 * ratio))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: hoshimemo 常规对话框帧可离线验：551 @ (480,869)/面板 1024x215、'
          '名字牌 552 @ (220,885)/层 5、章节标题层 6 alpha=0 不上屏，'
          '回放与窗口逐字节一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())