#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_text_prims.py —— 文本图元几何的**确定性 + 结构**门禁（8 项）。

为什么需要它：2026-12-03 之前我们无法回答"引擎到底把文本画在哪"，只能靠肉眼看截图；
现在 headless 的 `--dump-text-prims FILE` 会把**每一帧**的 type-5 文本图元几何写出来
（`prim=.. tw=.. abs=x,y draw=.. alpha=.. lines=.. size=WxH`，只有几何与计数，**不含素材内容**）。
有了它就能把"文本按图元绝对坐标绘制"这条渲染要求变成可机检的断言：

  1. 同一组参数跑两次，dump **逐字节相同**（确定性 —— 任何重构只要改变渲染时序就会红）；
  2. dump 里至少有 `MIN_TEXT_FRAMES` 个帧真的画了文本（`lines>0` 的图元）；
  3. 所有 `tw` 落在 0..31（`PrimSetText` handler 0x43BDC0 的取值域）；
  4. 所有 `abs` 落在画布内（1920x1080）；
  5. `size` 非零；
  6. 帧数（`step=` 行）≥ `MIN_FRAMES`；
  7. 与基线文件（`tests/text-prims-baseline.json`）的 sha256 一致（结构没漂）；
  8. 基线里的基线帧数/绘制帧数与本次统计一致。

没有游戏数据（`iroseka.hcb`）时整体 SKIP（退出码 0）—— 该门禁需要真实脚本才能跑。

用法（更新基线）：
  python tests/verify_text_prims.py --write-baseline
"""
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
BASELINE = os.path.join(HERE, 'text-prims-baseline.json')
DUMP = os.path.join(OUT, 'verify-text-prims.txt')

MIN_FRAMES = 150
MIN_TEXT_FRAMES = 5

fails = []
passes = 0


def check(cond, msg):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(msg)


def find_hcb():
    hits = glob.glob(r'C:\Users\Mechrevo\Downloads\**\iroseka.hcb', recursive=True)
    return hits[0] if hits else None


def find_fonts():
    return sorted(glob.glob(os.path.join(ROOT, 'bin', 'gfx-font-*.bin')))


def run_once(hcb, fonts, dump_path):
    if os.path.exists(dump_path):
        os.unlink(dump_path)
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    cmd = [HEADLESS, hcb, '--steps', '1400000', '--typed-bool',
           '--click', '2000', '--click-hold', '800',
           '--click-masks', '0x0D,0x0B,0x0F,0x104', '--key-mask', '2',
           '--cursor-jitter', '--pause-every', '10000', '--pause-len', '6000',
           '--render-every', '5000', '--dump-text-prims', dump_path, '--quiet']
    for f in fonts:
        cmd += ['--font', f]
    p = subprocess.run(cmd, capture_output=True, text=True, env=env,
                       encoding='utf-8', errors='replace', timeout=1200)
    if not os.path.exists(dump_path):
        return None, (p.stdout or '') + (p.stderr or '')
    return io.open(dump_path, 'rb').read(), (p.stdout or '') + (p.stderr or '')


def parse_layers(data):
    """按帧统计每个 tw 的最大行数与是否可见（alpha>0）。返回 frames[step][tw] =
    (max_lines, max_alpha)。"""
    frames = {}
    cur = None
    for line in data.decode('utf-8', 'replace').splitlines():
        line = line.strip()
        if line.startswith('step='):
            cur = int(line.split('=')[1])
            frames[cur] = {}
            continue
        m = re.match(r'prim=(\d+) tw=(-?\d+) abs=(-?\d+),(-?\d+) draw=(\d+) '
                     r'alpha=(\d+) lines=(\d+)', line)
        if not m or cur is None:
            continue
        tw = int(m.group(2))
        alpha = int(m.group(6))
        lines = int(m.group(7))
        prev = frames[cur].get(tw, (0, 0))
        frames[cur][tw] = (max(prev[0], lines), max(prev[1], alpha))
    return frames


def parse(data):
    """返回 (frame_count, text_frames, prims[]) —— prims 是 (prim, tw, x, y, draw,
    alpha, lines, w, h) 元组列表。"""
    frames = 0
    text_frames = 0
    prims = []
    cur_has_text = False
    for line in data.decode('utf-8', 'replace').splitlines():
        line = line.strip()
        if line.startswith('step='):
            if cur_has_text:
                text_frames += 1
            cur_has_text = False
            frames += 1
            continue
        m = re.match(r'prim=(\d+) tw=(-?\d+) abs=(-?\d+),(-?\d+) draw=(\d+) '
                     r'alpha=(\d+) lines=(\d+) size=(\d+)x(\d+)$', line)
        if not m:
            continue
        vals = [int(v) for v in m.groups()]
        prims.append(tuple(vals))
        if vals[6] > 0:
            cur_has_text = True
    if cur_has_text:
        text_frames += 1
    return frames, text_frames, prims


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not os.path.isfile(HEADLESS):
        print('SKIP: %s missing (build with: make headless)' % HEADLESS)
        return 0
    hcb = find_hcb()
    if hcb is None:
        print('SKIP: iroseka.hcb not found under Downloads')
        return 0
    fonts = find_fonts()
    if not fonts:
        print('SKIP: no bin/gfx-font-*.bin (run scripts/make-font-atlas.py)')
        return 0
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    d1, log = run_once(hcb, fonts, DUMP)
    if d1 is None:
        check(False, '第一次跑没有产出 dump：%s' % log[-600:])
        print('verify_text_prims: %d passed, %d failed' % (passes, len(fails)))
        for f in fails:
            print('  FAIL:', f)
        return 1

    d2, log2 = run_once(hcb, fonts, DUMP + '.2')
    check(d1 == d2, '两次跑的 dump 应逐字节相同（确定性）')
    if os.path.exists(DUMP + '.2'):
        os.unlink(DUMP + '.2')

    frames, text_frames, prims = parse(d1)
    check(frames >= MIN_FRAMES, '帧数应 ≥ %d（实际 %d）' % (MIN_FRAMES, frames))
    check(text_frames >= MIN_TEXT_FRAMES,
          '画了文本的帧数应 ≥ %d（实际 %d）' % (MIN_TEXT_FRAMES, text_frames))
    check(all(0 <= p[1] <= 31 for p in prims), '所有 tw 应在 0..31')
    check(all(0 <= p[2] < 1920 and 0 <= p[3] < 1080 for p in prims),
          '所有 abs 应落在 1920x1080 内')
    check(all(p[7] > 0 and p[8] > 0 for p in prims), '所有 size 应为正')
    check(len(prims) > 0, '至少应有一个文本图元')

    # 第 359 轮：正文层（tw=0）必须真的"可见"地渲染。上一轮只看了末尾帧就以为
    # 正文没画，实际 99/113 个采样帧的 body alpha 是 153 或 255。
    layers = parse_layers(d1)
    body_visible = sum(1 for d in layers.values()
                       if d.get(0, (0, 0))[0] > 0 and d.get(0, (0, 0))[1] > 0)
    check(body_visible >= 20,
          '正文层(tw=0)应有 ≥20 个可见帧（实际 %d）' % body_visible)
    body_alpha = sorted({d[0][1] for d in layers.values() if 0 in d})
    check(any(a > 0 for a in body_alpha),
          '正文层应出现过 alpha>0（实测 alpha 取值 %r）' % body_alpha)

    sha = hashlib.sha256(d1).hexdigest()
    if '--write-baseline' in argv:
        name_visible = sum(1 for d in layers.values()
                           if d.get(8, (0, 0))[0] > 0 and
                           d.get(8, (0, 0))[1] > 0)
        data = {'game': os.path.basename(hcb), 'frames': frames,
                'text_frames': text_frames, 'prims': len(prims),
                'body_visible_frames': body_visible,
                'name_visible_frames': name_visible,
                'sha256': sha}
        io.open(BASELINE, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(data, indent=2, ensure_ascii=False) + '\n')
        print('baseline written: %s' % BASELINE)
    if os.path.exists(BASELINE):
        base = json.load(io.open(BASELINE, encoding='utf-8'))
        check(base.get('sha256') == sha,
              'dump sha256 应与基线一致（结构漂移？更新用 --write-baseline）')
        check(base.get('frames') == frames and
              base.get('text_frames') == text_frames,
              '帧数/文本帧数应与基线一致（基线 %r vs 本次 %d/%d）'
              % (base, frames, text_frames))
    else:
        print('SKIP: no %s yet (run with --write-baseline)' % BASELINE)

    print('verify_text_prims: %d passed, %d failed (frames=%d text_frames=%d '
          'prims=%d)' % (passes, len(fails), frames, text_frames, len(prims)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())