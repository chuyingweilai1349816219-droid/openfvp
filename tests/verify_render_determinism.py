#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_render_determinism.py —— 渲染确定性门禁（6 项）。

背景：本引擎的"可验证"一直靠**文本行**与**图元几何**（`verify_text_prims.py`），
但画面本身没有回归判据。`--frame-hash-log FILE` 每个渲染帧写一行画布指纹
（FNV-1a 64，只存 8 字节 hash，不含游戏画面本身），于是可以：

  1. 同一组参数跑两次，指纹序列**逐字节相同**（确定性 —— 任何渲染改动都会让它红）；
  2. 帧数 ≥ `MIN_FRAMES`；
  3. 指纹不是常数（画面确实在变，不是一直同一帧）；
  4. 与基线 `tests/render-hash-baseline.json` 的序列 sha256 一致（跨轮次不漂移）；
  5. 基线里记录的帧数与本次一致；
  6. 每行格式合法（step=<数字> fnv=<16 位十六进制>）。

没有游戏数据或 headless 未构建时整体 SKIP（退出码 0）。更新基线：
    python tests/verify_render_determinism.py --write-baseline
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
BASELINE = os.path.join(HERE, 'render-hash-baseline.json')
LOG1 = os.path.join(OUT, 'render-hash-1.txt')
LOG2 = os.path.join(OUT, 'render-hash-2.txt')

STEPS = '12000000'      # 覆盖到角色 CG 场景（约 12M 步）
RENDER_EVERY = '200000'  # 12M/200k = 60 帧，跑得动
MIN_FRAMES = 40
LINE_RE = re.compile(r'^step=\d+ fnv=[0-9a-f]{16}$')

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


def run_once(hcb, fonts, log_path):
    if os.path.exists(log_path):
        os.unlink(log_path)
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    cmd = [HEADLESS, hcb, '--steps', STEPS, '--typed-bool',
           '--click', '2000', '--click-hold', '800',
           '--click-masks', '0x0D,0x0B,0x0F,0x104', '--key-mask', '2',
           '--cursor-jitter', '--render-every', RENDER_EVERY,
           '--frame-hash-log', log_path, '--quiet']
    for f in fonts:
        cmd += ['--font', f]
    p = subprocess.run(cmd, capture_output=True, text=True, env=env,
                       encoding='utf-8', errors='replace', timeout=1200)
    if not os.path.exists(log_path):
        return None, (p.stdout or '') + (p.stderr or '')
    return io.open(log_path, 'rb').read(), (p.stdout or '') + (p.stderr or '')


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

    d1, log = run_once(hcb, fonts, LOG1)
    if d1 is None:
        check(False, '第一次跑没有产出指纹日志：%s' % log[-600:])
        print('verify_render_determinism: %d passed, %d failed'
              % (passes, len(fails)))
        for f in fails:
            print('  FAIL:', f)
        return 1
    d2, log2 = run_once(hcb, fonts, LOG2)
    check(d1 == d2, '两次跑的画布指纹序列应逐字节相同（渲染确定性）\n%s'
          % log2[-400:])

    lines = d1.decode('utf-8', 'replace').splitlines()
    check(len(lines) >= MIN_FRAMES,
          '帧数应 ≥ %d（实际 %d）' % (MIN_FRAMES, len(lines)))
    check(all(LINE_RE.match(x.strip()) for x in lines),
          '每行应是 "step=<数字> fnv=<16 位十六进制>"')
    fnvs = {x.split('fnv=')[1].strip() for x in lines}
    check(len(fnvs) > 1, '指纹不应是常数（画面应该在变）')

    sha = hashlib.sha256(d1).hexdigest()
    if '--write-baseline' in argv:
        data = {'game': os.path.basename(hcb), 'steps': STEPS,
                'render_every': RENDER_EVERY, 'frames': len(lines),
                'sha256': sha}
        io.open(BASELINE, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(data, indent=2, ensure_ascii=False) + '\n')
        print('baseline written: %s' % BASELINE)
    if os.path.exists(BASELINE):
        base = json.load(io.open(BASELINE, encoding='utf-8'))
        check(base.get('sha256') == sha,
              '指纹序列 sha256 应与基线一致（渲染漂移？更新用 --write-baseline）')
        check(base.get('frames') == len(lines),
              '帧数应与基线一致（基线 %r vs 本次 %d）' % (base, len(lines)))
    else:
        print('SKIP: no %s yet (run with --write-baseline)' % BASELINE)

    print('verify_render_determinism: %d passed, %d failed (frames=%d)'
          % (passes, len(fails), len(lines)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())