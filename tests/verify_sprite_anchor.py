#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_sprite_anchor.py —— 站立立绘落点（`--sprite-anchor`）回归门禁（7 项）。

背景（docs/ingame-menu.md 附五 §46–§51）：
站立立绘（`graph_bs/CHR_*`）的落点长期是"已知不完美"的 `centre`（底边中点锚）。
2026-12-03 用两帧**稳定**立绘（alpha=255）逐帧对比后，发现模型

    x = 图头x + prim.x − rw/2
    y = 画布高 − rh            ← 图底落在画布底，天然藏掉图片自身的截断边

在这两帧上都给出正确构图，而 `centre` / `exe`(1:1) / `head`(图头=中心) 各自只能对上其中一帧。
本门禁把"`--sprite-anchor bottom` 在**这两帧**上的输出"冻结成基线（**只存 BMP 的 sha256，
不存画面**），从而：

  1. 两帧都能渲染出图（BMP 存在且尺寸 1920×1080 32 位）；
  2. 每帧的 sha256 与基线一致（落点逻辑被无意改动时立刻红）；
  3. `centre` 与 `bottom` 的输出**不同**（证明开关确实生效，不是空转）；
  4. 每个文件大小与基线记录一致。

没有游戏数据或 headless 未构建时整体 SKIP（退出码 0）。更新基线：
    python tests/verify_sprite_anchor.py --write-baseline
"""
import glob
import hashlib
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
BASELINE = os.path.join(HERE, 'sprite-anchor-baseline.json')
# headless 写 24 位 BMP（3 B/px），fvp.exe 写 32 位（4 B/px）——两者都接受。
BMP_SIZES = (54 + 1920 * 1080 * 3, 54 + 1920 * 1080 * 4)

# (标签, steps, 说明)：两帧都要求 alpha=255 的**稳定**立绘
FRAMES = [
    ('mio-2280000', '2280000', 'CHR_澪_基_夏制服L img(786,728) prim(0,0) 1250x1972 s0.6'),
    ('shinku-6420000', '6420000', 'CHR_真紅_基_白衣制服L img(645,982) prim(0,0) 1897x1718 s0.6'),
]
COMMON = ['--typed-bool', '--click', '2000', '--click-hold', '800',
          '--click-masks', '0x0D,0x0B,0x0F,0x104', '--key-mask', '2',
          '--cursor-jitter', '--quiet']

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


def render(hcb, steps, anchor, tag):
    path = os.path.join(OUT, 'sprite-anchor-%s-%s.bmp' % (tag, anchor))
    if os.path.exists(path):
        os.unlink(path)
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    cmd = [HEADLESS, hcb, '--steps', steps,
           '--screenshot', path] + COMMON
    if anchor != 'default':
        cmd += ['--sprite-anchor', anchor]
    subprocess.run(cmd, capture_output=True, env=env, timeout=900)
    if not os.path.exists(path):
        return None, None
    data = io.open(path, 'rb').read()
    return hashlib.sha256(data).hexdigest(), len(data)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not os.path.isfile(HEADLESS):
        print('SKIP: %s missing (build with: make headless)' % HEADLESS)
        return 0
    hcb = find_hcb()
    if hcb is None:
        print('SKIP: iroseka.hcb not found under Downloads')
        return 0
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    base = None
    if os.path.exists(BASELINE):
        base = json.load(io.open(BASELINE, encoding='utf-8'))
    if '--write-baseline' in argv:
        base = {'note': '站立立绘落点基线：只存 BMP 的 sha256/大小，不存画面；'
                        '由 tests/verify_sprite_anchor.py 生成',
                'anchor': 'bottom', 'frames': {}}

    results = {}
    for tag, steps, desc in FRAMES:
        sha_ch, _ = render(hcb, steps, 'chain', tag)
        sha_b, size = render(hcb, steps, 'bottom', tag)
        check(sha_b is not None and size in BMP_SIZES,
              '%s: --sprite-anchor bottom 应产出 %r 之一的 BMP（实际 %r）'
              % (tag, BMP_SIZES, size))
        if sha_b is None:
            continue
        sha_c, _ = render(hcb, steps, 'centre', tag)
        check(sha_c is not None and sha_c != sha_b,
              '%s: centre 与 bottom 的输出应不同（开关生效）' % tag)
        results[tag] = {'sha256': sha_b, 'bytes': size, 'desc': desc,
                        'chain_sha256': sha_ch}
        check(sha_ch is not None and sha_ch != sha_b,
              '%s: chain 与 bottom 的输出应不同（两个模型都在跑）' % tag)

    if base is not None:
        if '--write-baseline' in argv:
            base['frames'] = results
            io.open(BASELINE, 'w', encoding='utf-8', newline='\n').write(
                json.dumps(base, indent=1, ensure_ascii=False) + '\n')
            print('baseline written: %s' % BASELINE)
        else:
            for tag, got in results.items():
                want = base.get('frames', {}).get(tag)
                check(want is not None,
                      '%s: 基线里缺这一帧（用 --write-baseline 更新）' % tag)
                if want is not None:
                    check(want['sha256'] == got['sha256'],
                          '%s: sha256 应与基线一致（落点被改动？）' % tag)
                    check(want['bytes'] == got['bytes'],
                          '%s: 字节数应与基线一致' % tag)
                    check(want.get('chain_sha256') == got.get('chain_sha256'),
                          '%s: chain 模型的 sha256 应与基线一致'
                          '（图头不参与落点，第 390 轮结论）' % tag)
    else:
        print('SKIP: no %s yet (run with --write-baseline)' % BASELINE)

    # 默认（不传 --sprite-anchor）必须等于 bottom：2026-12-03 用户实测报
    # 「立绘的落点在窗口外」—— chain（父链 + prim，图头不参与）在多数帧把立绘画到
    # 画布左上角外沿；默认改回 bottom（脚贴画布底 + 图头居中，第 385 轮两帧都成立）。
    # 这条检查既钉住新默认，也防止哪天又悄悄改回 chain。
    if '--write-baseline' not in argv and os.path.isfile(BASELINE):
        for tag, steps, _desc in FRAMES:
            dflt, _ = render(hcb, steps, 'default', tag)
            bottom_sha, _ = render(hcb, steps, 'bottom', tag)
            check(dflt is not None and dflt == bottom_sha,
                  '%s: 默认落点模型应等于 bottom（engine 默认 = bottom，第 431 轮）'
                  % tag)

    print('verify_sprite_anchor: %d passed, %d failed' % (passes, len(fails)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())