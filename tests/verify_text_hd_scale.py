#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`FVP_TEXT_HD_SCALE` 门禁：脚本的 TextSize 是**逻辑**尺寸，原版 HD 引擎会乘
逻辑→HD 因子；本门禁证明这个开关确实作用在 TextSize 上，且默认（不设）行为不变。

为什么需要（2026-11-30 用户实测「字号太小」）：脚本给正文层 TextSize(layer, 39, 19)，
19 是**逻辑**像素；原版 HD 引擎把逻辑坐标乘 1.6875（五彩斑斓，见
`ref/title-enter.json` 的 `logical_to_hd`：fx=1.875 / fy=1.6875），正文落到画布上是
32 px。我们现在直接拿 19 去挑字体图集（30/32/34/56/61）→ 没有 19 档 → 退回内建 8×16
点阵，正文明显偏小。`FVP_TEXT_HD_SCALE="1.875,1.6875"` 让 syscall 126 先做换算。

断言（同一帧、同一状态触发）：
  1. 不设开关：正文层 `tw0.size` 的**高** = 19（脚本原值）；
  2. 设开关：高度 = round(19 × 1.6875) = **32**（宽度 39 不动：宽度是"格宽"，\n     ×1.875=73 会撞 TextSize 的 64 上限，截断后反而变小）；
  3. 两次导出的场景里，正文图元 551 的落点**不变**（缩放只作用于字号，不动几何）。

缺 exe / 游戏数据时 SKIP 并返回 0。

用法：python tests/verify_text_hd_scale.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from fvps import parse_scene, prim_abs_xy  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'text-hd')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SCRIPT = os.path.join(GAME, 'iroseka.hcb')
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')
SCALE = '1.875,1.6875'

fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)
    return ok


def dump(tag, env_extra):
    scene = os.path.join(OUT, tag + '.fvps')
    log = os.path.join(OUT, tag + '.log')
    for p in (scene, log):
        if os.path.isfile(p):
            os.remove(p)
    env = dict(os.environ)
    env.update(env_extra)
    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb',
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', '35', '--no-audio',
            '--dump-scene', scene, '--dump-scene-prim', '551:255',
            '--log', log]
    proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, timeout=180, env=env)
    if proc.returncode != 0 or not os.path.isfile(scene):
        return None
    return parse_scene(scene)


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    if not os.path.isfile(SCRIPT):
        print('SKIP: 缺游戏数据 %s' % SCRIPT)
        return 0
    os.makedirs(OUT, exist_ok=True)

    print('== 1. 默认（不设开关）：TextSize 用脚本逻辑值 39x19 ==')
    base = dump('base', {})
    ok = check(base is not None, '导出场景（默认）')
    if ok:
        tw0 = base['texts'].get(0)
        ok = check(tw0 is not None, '正文层 0 在场景里')
        if ok:
            check((tw0['s0'], tw0['s1']) == (39, 19),
                  'tw0 尺寸 = 39x19（实际 %dx%d）' % (tw0['s0'], tw0['s1']))

    print('== 2. FVP_TEXT_HD_SCALE=%s：换算成画布尺寸 73x32 ==' % SCALE)
    hd = dump('hd', {'FVP_TEXT_HD_SCALE': SCALE})
    ok = check(hd is not None, '导出场景（带开关）')
    if ok:
        tw0 = hd['texts'].get(0)
        ok = check(tw0 is not None, '正文层 0 在场景里')
        if ok:
            check((tw0['s0'], tw0['s1']) == (39, 32),
                  'tw0 尺寸 = 39x32（高度换算、宽度不动；实际 %dx%d）'
                  % (tw0['s0'], tw0['s1']))

    print('== 3. 几何不变：551 落点两次相同 ==')
    if base is not None and hd is not None:
        xb = prim_abs_xy(base, 551)
        xh = prim_abs_xy(hd, 551)
        check(xb == xh, '551 绝对坐标相同（%s vs %s）' % (xb, xh))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: TextSize 的 HD 换算只改字号高度（39x19 → 39x32），不动图元几何；'
          '默认不设时行为不变')
    return 0


if __name__ == '__main__':
    sys.exit(main())