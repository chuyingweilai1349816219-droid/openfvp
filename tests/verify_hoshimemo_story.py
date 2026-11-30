#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_hoshimemo_story.py -- 《星空的记忆 HD》正文浮游旁白帧的离线验收。

正文门禁原本有两份（`verify_narration_scene.py` 浮游旁白、`verify_dialogue_scene.py`
常规对话框），但两份都只钉住第一部作品（iroseka.hcb）。本门禁把同一套
**状态触发导出 + FVPS v5 回放**验收扩到第二部作品 `Hoshimemo_HD.hcb`，用来证明
"文本按图元绝对坐标绘制"不是 iroseka 的特例，而是两份脚本各自的 `PrimSetText`
几何。

窗口实测（画布时间 9.1 s，脚本第一句正文「　俺は彼女が好きだった。」）：
  - 正文图元 **551 / type=5 / tw=0**，画布落点 **(480,431)**（父链 767 在原点，
    绝对坐标 = 图元自身坐标），`TextBuff` 面板 **1024×215**，字模格 **42×20**，
    `TextFormat` 参数 `(-3,0,12,12,-3,-1)`、`size_h_set=1`；
  - iroseka 的浮游旁白是 (461,435) / 1024×540 / 39×19 / fmt[3]=27 —— 两份脚本
    几何完全不同，正好说明几何跟着脚本走、固定版面表只会**看起来**一样；
  - 章节标题「　丘の上　」在 hoshimemo 用的是 **层 6**（iroseka 是层 9）：图元
    553 / tw=6 / draw=1、面板 374×35、字模格 26×32，但 **alpha=0 → 不上屏**；
  - 名牌图元 552 / tw=5，本场（无人说话）alpha=0、文本层为空；
  - 帧里**没有任何 tw>=7 的文本图元** —— hoshimemo 这一帧根本没用到 8/9 层。

状态触发：`--dump-scene-prim 551:255 --dump-scene-xy 480,431`，即等到图元 551 是
type-5、绑定层有字、alpha=255、且自身 xy 正好 (480,431) 的**那一帧**才导出
（同一帧截图后立即退出），不依赖墙钟。
先测过两次独立运行：场景文件与实时截图都逐字节相同（确定性），回放再逐字节
相同；本门禁只用两次比较里更硬的那条（实时 vs 回放）。

诚实负面：
  - 章节标题不上屏**只**因为脚本把 alpha 写成 0，引擎里没有"层 6 不许画"的硬
    判断（与 iroseka 层 9 同一类限制）；本门禁钉住 alpha=0 这个事实，钉不住
    "将来脚本把 alpha 设成 255 时引擎也不画"。
  - 字模格 42×20 在字体图集（30/32/34/56/61）里没有 20 px 这一档，正文实际用
    内建点阵字（窗口日志 `builtin=1`），与原版 GDI 字体形状的差异未验。

缺 exe / 游戏数据时 SKIP 并返回 0。

用法：python tests/verify_hoshimemo_story.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from fvps import parse_scene, prim_abs_xy  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'hoshimemo-story')
GAME = r'C:\Users\Mechrevo\Downloads\hoshimemo_installed'
SCRIPT = os.path.join(GAME, 'Hoshimemo_HD.hcb')
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')
RUN_S = 60         # 状态触发在 9.1 s 命中，这里只是上限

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
    scene = os.path.join(OUT, 'story.fvps')
    shot = os.path.join(OUT, 'story-live.bmp')
    shot2 = os.path.join(OUT, 'story-replay.bmp')
    log = os.path.join(OUT, 'story-live.log')
    log2 = os.path.join(OUT, 'story-replay.log')
    for p in (scene, shot, shot2, log, log2):
        if os.path.isfile(p):
            os.remove(p)

    argv = [SHELL, '--game', GAME, '--script', 'Hoshimemo_HD.hcb',
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', str(RUN_S), '--no-audio',
            '--screenshot', shot,
            '--dump-scene', scene, '--dump-scene-prim', '551:255',
            '--dump-scene-xy', '480,431',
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
    check((sc['w'], sc['h']) == (1920, 1080), '画布 1920x1080')

    by = {p['id']: p for p in sc['prims']}

    print('== 1. 正文图元 551：脚本几何 (480,431)，面板 1024x215 ==')
    p551 = by.get(551)
    ok = check(p551 is not None, '正文图元 551 在场景里')
    if ok:
        check(p551['type'] == 5, '551 是文本图元（type=5）')
        check(p551['tw'] == 0, '551 绑定正文层 0（tw=0）')
        check(p551['draw'] == 1, '551 draw=1')
        check(p551['alpha'] == 255,
              '551 alpha=255（在画面上，实际 %d）' % p551['alpha'])
        xy = prim_abs_xy(sc, 551)
        print('  551 xy=%d,%d abs=%s（脚本 PrimSetText 落点）'
              % (p551['x'], p551['y'], xy))
        check(xy == (480, 431), '551 绝对坐标 = (480,431)')
        check(p551['parent'] == 767, '551 父链挂在 767 上（实际 %d）'
              % p551['parent'])

    tw0 = sc['texts'].get(0)
    ok = check(tw0 is not None, '正文文本层 0 在场景里')
    if ok:
        check(bool(tw0['lines']), '正文层 0 有文字（%d 行）' % len(tw0['lines']))
        check(tw0['s0'] == 42 and tw0['s1'] == 20,
              'TextSize = 42x20（实际 %dx%d；iroseka 是 39x19）'
              % (tw0['s0'], tw0['s1']))
        check(tw0['pw'] == 1024 and tw0['ph'] == 215,
              'TextBuff 面板 = 1024x215（实际 %dx%d；iroseka 是 1024x540）'
              % (tw0['pw'], tw0['ph']))
        check(tw0['size_h_set'] == 1,
              '正文层 size_h_set=1（脚本 TextSize 写过高度）')
        check(tw0['fmt'][3] == 12,
              'TextFormat 行首缩进 fmt[3]=12（实际 %d；iroseka 是 27）'
              % tw0['fmt'][3])
        check(tw0['fmt'][0] == -3,
              'TextFormat fmt[0]=-3（实际 %d）' % tw0['fmt'][0])

    print('== 2. 章节标题「丘の上」是层 6，不 8/9；而且 alpha=0 不上屏 ==')
    p553 = by.get(553)
    ok = check(p553 is not None, '章节标题图元 553 在场景里')
    if ok:
        check(p553['tw'] == 6,
              '553 绑定层 6（tw=6；iroseka 的章节标题是层 9，实际 %d）'
              % p553['tw'])
        check(p553['draw'] == 1, '553 draw=1')
        check(p553['alpha'] == 0,
              '553 alpha=0（不上屏；若变红说明它开始被画）')
        check(prim_abs_xy(sc, 553) == (211, 626),
              '553 绝对坐标 = (211,626)（实际 %s）' % (prim_abs_xy(sc, 553),))
    tw6 = sc['texts'].get(6)
    ok = check(tw6 is not None, '标题文本层 6 在场景里')
    if ok:
        check(bool(tw6['lines']),
              '标题层 6 有文字但图元 alpha=0 → 不上屏（%d 行）'
              % len(tw6['lines']))
        check(tw6['pw'] == 374 and tw6['ph'] == 35,
              '标题面板 = 374x35（实际 %dx%d）' % (tw6['pw'], tw6['ph']))
        check(tw6['s0'] == 26 and tw6['s1'] == 32,
              '标题字模格 = 26x32（实际 %dx%d）' % (tw6['s0'], tw6['s1']))

    print('== 3. 名牌图元 552：本场无人说话，alpha=0 ==')
    p552 = by.get(552)
    ok = check(p552 is not None, '名牌图元 552 在场景里')
    if ok:
        check(p552['tw'] == 5, '552 绑定层 5（tw=5）')
        check(p552['alpha'] == 0, '552 alpha=0（实际 %d）' % p552['alpha'])

    print('== 4. 帧里没有任何 tw>=7 的文本图元 ==')
    hi = sorted(set(p['tw'] for p in sc['prims']
                    if p['type'] == 5 and p['tw'] >= 7))
    check(not hi, '没有 8/9 层文本图元（实际 %s）' % (hi,))

    # 回放同一帧：逐字节比较（write_bmp32 同一路径，尺寸一致可直接比字节）。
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
    if not same and len(a) == len(b) and a[:54] == b[:54]:
        diff = sum(1 for x, y in zip(a[54:], b[54:]) if x != y)
        print('  pixels bytes differ: %d / %d' % (diff, len(a) - 54))
    check(same, '--scene 回放与窗口实时帧逐字节一致（hoshimemo 旁白帧）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: hoshimemo 正文旁白帧可离线验：图元 551 @ (480,431)/层 0/alpha 255，'
          'TextBuff 1024x215，章节标题（层 6）alpha=0 不上屏，回放与窗口逐字节一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())