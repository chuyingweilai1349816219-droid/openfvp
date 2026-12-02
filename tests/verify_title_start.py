#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_title_start.py —— 「点 New Game → 进正文」的门禁（7 项）。

背景（地址级证据都写在 docs/ingame-menu.md 附五 §10–§16）：

* 标题的"开始游戏"链需要 **`InputGetDown` 的位 2 或位 8**：
  `0x59C5A..0x59C64` 是 `test 位2 | test 位8`，两者都没有就跳到 `0x59E43`（留在标题）；
  有则落到 `0x59C6A` 的 `g101 == 1` 判定 → `0x59C86 jmp 0x59E48` → `MotionAlpha(264)` +
  `ThreadExit(9)` → `0x59E91` 调 `0x58198(arg1 = 0)` → `0x584D8` 出口 B（清 `g10`/`g74`，
  交棒给正文线程）。
* 我们的合成点击默认是 `0x0B`（位 0/1/3），**没有位 2/8** ⇒ 标题永远不交棒。
  实测：`--click-mask 0x0D`（位 0/2/3）→ 交棒发生、正文出字；`0x0F`（含位 1）反而不出字。

本门禁用 headless 外壳跑真实脚本，断言：
  1. `--typed-bool --click-mask 0x0D` 能出正文文本（≥2 行）；
  2. 交棒确实发生：`--dump-globals` 里不再有非零的 `g10` / `g74`（出口 B 把它们清 0）；
  3. 反证：同样的参数但 `--click-mask 0x0B`（旧默认）出 0 行 —— 钉住"位 2 是必需的"。
若没有游戏数据（`iroseka.hcb` 不存在），整个门禁跳过（打印 SKIP，退出码 0）。
"""
import glob
import io
import re
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
OUT = os.path.join(ROOT, 'out')

fails = []
passes = 0


def check(cond, msg):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(msg)


def find_hcb():
    for pat in (r'C:\Users\Mechrevo\Downloads\**\iroseka.hcb',):
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits[0]
    return None


def run(hcb, mask, tag, key_mask='3', extra=()):
    text = os.path.join(OUT, 'title-start-%s.txt' % tag)
    glob = os.path.join(OUT, 'title-start-%s-globals.txt' % tag)
    for p in (text, glob):
        if os.path.exists(p):
            os.unlink(p)
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    cmd = [HEADLESS, hcb, '--steps', '1500000', '--typed-bool',
           '--click', '2000', '--click-hold', '800',
           '--click-mask', mask, '--key-mask', key_mask, '--cursor-jitter',
           '--text-out', text, '--dump-globals', glob, '--quiet'] + list(extra)
    p = subprocess.run(cmd, capture_output=True, text=True, env=env,
                       encoding='utf-8', errors='replace', timeout=600)
    lines = 0
    if os.path.exists(text):
        lines = sum(1 for _ in io.open(text, encoding='utf-8',
                                       errors='replace'))
    gl = {}
    if os.path.exists(glob):
        for ln in io.open(glob, encoding='utf-8', errors='replace'):
            ln = ln.strip()
            if not ln:
                continue
            k, _, v = ln.partition(' ')
            gl[k] = v
    return p.returncode, lines, gl, (p.stdout or '') + (p.stderr or '')


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: %s missing (build with: make headless)' % HEADLESS)
        return 0
    hcb = find_hcb()
    if hcb is None:
        print('SKIP: iroseka.hcb not found under Downloads')
        return 0
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    # 正向：位 0/2/3 的掩码能交棒并出字
    rc, lines, gl, log = run(hcb, '0x0D', '0d')
    check(lines >= 2, 'click-mask 0x0D 应出正文（实际 %d 行）\n%s'
          % (lines, log[-800:]))
    check('10' not in gl, '交棒后 g10 应被清 0（dump=%r）' % gl.get('10'))
    check('74' not in gl, '交棒后 g74 应被清 0（dump=%r）' % gl.get('74'))
    check(gl.get('237') == '1', 'g237 应为 1（dump=%r）' % gl.get('237'))

    # 反证：旧默认掩码不交棒、不出字
    rc, lines0, gl0, log0 = run(hcb, '0x0B', '0b')
    check(lines0 == 0, 'click-mask 0x0B（旧默认）应不出正文（实际 %d 行）'
          % lines0)
    check(gl0.get('10') == '1', 'click-mask 0x0B 时 g10 应仍为 1（dump=%r）'
          % gl0.get('10'))

    # 掩码值本身：0x0D 含位 2、0x0B 不含
    check((0x0D & 0x04) != 0 and (0x0B & 0x04) == 0,
          '掩码常量应满足 0x0D 含位 2 / 0x0B 不含')

    # 第 352 轮：正文线程的分派器把 `InputGetState` 存进 slot0（`0x5AB20`），
    # 推进/跳过块 `0x5BD50` 判 `test 位 1, slot0` —— 所以 state 的位 1 必须存在。
    # 实测：key-mask 含位 1（3 或 2）才有 2 行；不含（0/1/4/8）都是 0 行。
    rc, lines_k0, _gl, _log = run(hcb, '0x0D', 'k0', key_mask='0')
    check(lines_k0 == 0,
          'key-mask 0（state 无位 1）应出 0 行（实际 %d 行）' % lines_k0)
    rc, lines_k2, _gl, _log = run(hcb, '0x0D', 'k2', key_mask='2')
    check(lines_k2 >= 2,
          'key-mask 2（state 位 1）应出正文（实际 %d 行）' % lines_k2)

    # 第 353 轮：脚本主循环判 InputGetState 的 25 处不同位（0x5AD16..0x5BD54），
    # 单一掩码不可能同时满足 —— 外壳改用「掩码轮播」（--click-masks），
    # 正文从 2 行涨到 80+ 行。这里钉住轮播配置的效果。
    rc, lines_rot, _gl, log_rot = run(
        hcb, '0x0D', 'rot', key_mask='2',
        extra=['--click-masks', '0x0D,0x0B,0x0F,0x104'])
    check(lines_rot >= 50,
          '掩码轮播应让正文明显推进（期望 ≥50 行，实际 %d 行）\n%s'
          % (lines_rot, log_rot[-600:]))

    # 第 356 轮：headless 现在能加载 GFXF 位图字体（--font），配 --render-every +
    # --screenshot-on-text 就能证明"引擎真的把文本画上屏了"（上一轮末尾帧统计的
    # 误判就是没有周期渲染造成的）。字体图集缺失时跳过（它由 scripts/make-font-atlas.py
    # 生成，不入库）。
    font = os.path.join(ROOT, 'bin', 'gfx-font-34.bin')
    if os.path.isfile(font):
        rc, _lines_f, _gl_f, log_f = run(
            hcb, '0x0D', 'font', key_mask='2',
            extra=['--click-masks', '0x0D,0x0B,0x0F,0x104',
                   '--render-every', '20000',
                   '--screenshot-on-text',
                   os.path.join(OUT, 'title-start-font.bmp'),
                   '--font', font])
        check('first text frame at step' in log_f,
              '加载字体后应至少有一帧画出了文本：%s' % log_f[-500:])
        check('glyphs=' in log_f, '字体应被 gfx_add_font 接受：%s'
              % log_f[-500:])
    else:
        print('SKIP: %s missing (run scripts/make-font-atlas.py)' % font)

    # 第 357 轮：阅读停顿（--pause-every/--pause-len）让脚本停在文本上，
    # 配合 --render-every 能采到大量文本帧（此前全程只有 4 次文本绘制）。
    if os.path.isfile(font):
        rc, _l, _g, log_p = run(
            hcb, '0x0D', 'pause', key_mask='2',
            extra=['--click-masks', '0x0D,0x0B,0x0F,0x104',
                   '--pause-every', '10000', '--pause-len', '6000',
                   '--render-every', '5000',
                   '--screenshot-text-dir',
                   os.path.join(OUT, 'title-start-frames'),
                   '--screenshot-text-max', '4',
                   '--font', font])
        m = re.search(r'texts_total=(\d+)', log_p)
        total = int(m.group(1)) if m else -1
        check(total >= 10,
              '阅读停顿应采到 ≥10 次文本绘制（实际 %d）\n%s'
              % (total, log_p[-500:]))
    else:
        print('SKIP: pause-window check needs %s' % font)

    print('verify_title_start: %d passed, %d failed' % (passes, len(fails)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())