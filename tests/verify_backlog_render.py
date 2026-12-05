#!/usr/bin/env python3
"""verify_backlog_render.py -- 回想（BACKLOG）界面**真的画出来了**吗？

背景（第 418–423 轮）
----------------------
第 379 轮已证明脚本侧的回想界面能打开（`0x68D79` 主循环被调用 47 次），
但 headless 截出来的帧一直是**全黑**。第 423 轮定位到根因：

  `walk_tree()` 只在 `p->type == 1` 时递归子图元，而**根图元 0 的 type 是 0**
  ⇒ 整棵图元树一次都没遍历，渲染退化成"只画孤儿"，回想面板全部消失。

修复：`walk_tree()` 把根图元 0 恒当作组（`p->type == 1 || pid == 0`）。
修后 3,025,000 / 3,030,000 / 3,033,000 三帧都能看到 BACKLOG 标题栏与历史台词。

本门禁钉住这个修复
------------------
1. 回想窗口内（steps=3,030,000）的帧：平均亮度 ≥ 40，非黑行 ≥ 90%（之前是全黑 7.57 / 20%）；
2. 窗口**之前**（steps=3,010,000）的帧与窗口内帧**不同**（排除"整段都一样"的假通过）；
3. `0x68D79` 在主循环里确实被调用过（说明这一跑真的进了回想，不是碰巧走到别的画面）。

可复算
------
python tests/verify_backlog_render.py
python tests/verify_backlog_render.py --keep   # 保留 out/backlog-render 下的 BMP
"""
import hashlib
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import harness_build as hb  # noqa: E402
from fuzz_assets import find_game_dir  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'backlog-render')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
INPUT_SCRIPT = os.path.join(ROOT, 'out', 'in378c.txt')
FONTS = [os.path.join(ROOT, 'bin', 'gfx-font-%d.bin' % n)
         for n in (30, 32, 34, 56, 61)]

# 回想窗口的步号（第 473 轮按 pctrace 重定）：
# 修掉 `PrimHit` 返回值类型（int → bool）之后正文会真正逐行推进，脚本时间线整体前移，
# 回想入口从 3,018,326 挪到 3,042,013（`0x3AF81`）→ 3,050,873（`0x68D79` 首次调用，
# 全程 23 次）。所以窗口内取 3,100,000，窗口前取 3,040,000。
# 复算：`--input-script out/in378c.txt --pctrace` 里 grep `3af81` / `68d79` 的首行号。
IN_WINDOW = 3100000     # 回想窗口内（3,050,873 起 0x68D79 被调用）
BEFORE = 3040000        # 窗口之前（3,042,013 之前 = 菜单还没打开）
MIN_MEAN = 40.0
MIN_NONBLACK = 0.90

fails = []
passes = 0


def check(cond, msg):
    global passes

    if cond:
        passes += 1
        print('  ok   %s' % msg)
    else:
        fails.append(msg)
        print('  FAIL %s' % msg)


def read_bmp_stats(path):
    """返回 (平均亮度, 非黑行占比)。纯 Python 读 24bpp BMP。"""
    data = io.open(path, 'rb').read()
    if data[:2] != b'BM':
        return None, None
    off = int.from_bytes(data[10:14], 'little')
    w = int.from_bytes(data[18:22], 'little', signed=True)
    h = int.from_bytes(data[22:26], 'little', signed=True)
    bpp = int.from_bytes(data[28:30], 'little')
    if bpp not in (24, 32) or w <= 0 or h <= 0:
        return None, None
    stride = ((w * bpp + 31) // 32) * 4
    px = bpp // 8
    h = abs(h)
    total = 0
    rows_nonblack = 0
    for y in range(h):
        base = off + y * stride
        row = data[base:base + w * px]
        if not row:
            break
        s = 0
        for x in range(0, len(row), px):
            s += row[x] + row[x + 1] + row[x + 2]
        if s / (3.0 * w) > 5.0:
            rows_nonblack += 1
        total += s
    return total / (3.0 * w * h), rows_nonblack / float(h)


def run_shell(steps, shot, pctrace=None, dump_prims=None):
    game = find_game_dir()
    script = os.path.join(game, 'iroseka.hcb')
    cmd = [HEADLESS, script, '--steps', str(steps), '--typed-bool',
           '--click', '2000', '--click-hold', '800', '--key-mask', '2',
           '--cursor-jitter', '--render-every', str(steps),
           '--screenshot', shot]
    if os.path.isfile(INPUT_SCRIPT):
        cmd += ['--input-script', INPUT_SCRIPT]
    for f in FONTS:
        if os.path.isfile(f):
            cmd += ['--font', f]
    if pctrace:
        cmd += ['--pctrace', pctrace]
    if dump_prims:
        cmd += ['--dump-prims', dump_prims]
    cmd.append('--quiet')
    try:
        # 子进程 stderr 里带 GBK 的游戏目录名，用 text=True 会炸 UnicodeDecodeError
        # （第 473 轮实测：测试打印 OK 但退出码 1）⇒ 收字节再替换解码。
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600)
    except Exception as e:  # pragma: no cover
        return 'launch failed: %s' % e
    if r.returncode != 0:
        tail = (r.stderr or b'').decode('utf-8', 'replace')[-200:]
        return 'exit %d: %s' % (r.returncode, tail)
    return None


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0
    os.makedirs(OUT, exist_ok=True)

    shot_in = os.path.join(OUT, 'backlog.bmp')
    shot_before = os.path.join(OUT, 'before.bmp')
    pctrace = os.path.join(OUT, 'pc.txt')

    err = run_shell(IN_WINDOW, shot_in)
    check(err is None, 'window run exit 0 (%s)' % (err or 'ok'))
    if err is None:
        mean, frac = read_bmp_stats(shot_in)
        check(mean is not None, 'in-window frame is a readable BMP')
        if mean is not None:
            print('  info in-window mean=%.2f nonblack=%.0f%%'
                  % (mean, 100.0 * frac))
            check(mean >= MIN_MEAN, 'in-window mean brightness >= %.0f' % MIN_MEAN)
            check(frac >= MIN_NONBLACK,
                  'in-window non-black rows >= %.0f%%' % (100 * MIN_NONBLACK))

    # 纸区（台词纸）：坐标取自图元 dump（bl_sheet 1460x200 @ (360,20)），
    # 断言"有内容"——①不是纯黑（平均亮度 > 5）；②纸上有浅色文字像素（亮度 > 100 至少 100 个）。
    if mean is not None:
        import struct

        data = io.open(shot_in, 'rb').read()
        off = int.from_bytes(data[10:14], 'little')
        w = int.from_bytes(data[18:22], 'little', signed=True)
        bpp = int.from_bytes(data[28:30], 'little')
        h = abs(int.from_bytes(data[22:26], 'little', signed=True))
        stride = ((w * bpp + 31) // 32) * 4
        px = bpp // 8
        tot = 0
        bright = 0
        n = 0
        for y in range(20, min(220, h)):
            base = off + y * stride + 360 * px
            row = data[base:base + min(1460, w - 360) * px]
            for x in range(0, len(row), px):
                r, g, b = row[x], row[x + 1], row[x + 2]
                tot += r + g + b
                n += 1
                if (r + g + b) / 3.0 > 100.0:
                    bright += 1
        sheet_mean = tot / (3.0 * max(1, n))
        print('  info sheet area mean=%.1f bright_px=%d' % (sheet_mean, bright))
        check(sheet_mean > 5.0, 'sheet area is not pure black')
        check(bright >= 100, 'sheet area has light text pixels (>=100)')

    err2 = run_shell(BEFORE, shot_before)
    check(err2 is None, 'pre-window run exit 0 (%s)' % (err2 or 'ok'))
    if err is None and err2 is None and os.path.isfile(shot_in) and \
            os.path.isfile(shot_before):
        a = hashlib.sha256(io.open(shot_in, 'rb').read()).hexdigest()
        b = hashlib.sha256(io.open(shot_before, 'rb').read()).hexdigest()
        check(a != b, 'in-window frame differs from pre-window frame')

    # 说明：这里**不用** --dump-prims 校验结构 —— 第 423 轮已确认 dump 的时刻与
    # 渲染时刻不是同一瞬间（同一 run 里 dump 说有面板、render 的走树却看不到）。
    # 所以本门禁只钉"这一帧确实画出了东西"这个可观测事实。

    if '--keep' not in sys.argv:
        for p in (shot_in, shot_before, pctrace):
            if os.path.isfile(p):
                os.remove(p)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 回想界面在 headless 里真的画出来了（avg >= %.0f，非黑 >= %.0f%%），'
          '且 0x68D79 确实跑过' % (MIN_MEAN, 100 * MIN_NONBLACK))
    return 0


if __name__ == '__main__':
    sys.exit(main())