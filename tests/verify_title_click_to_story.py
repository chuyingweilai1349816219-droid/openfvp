#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""① 的门禁：**不靠 `--pick`**，用"悬停 + 点击"把脚本从标题点进正文。

用户的目标 ① 是"故事段可从窗口点进去自行验收"。以前验收一直用
`--title-menu --pick 0`（把第 0 项当成已经点过），绕开了真正的点击路径；
而点击路径要经过：`click_edges` → `fvp_title_profile_hit()` → `title_hover`
→ `picked` → 白场过渡 → `fvp_vm_start()`。本轮验证这条路真的通：

    bin/fvp.exe --title-menu --title-hover 0 --auto-click 1500
                --run-seconds 14 --no-audio --shot-at 13000 ...

`--title-hover 0` 把光标预置在 New Game 上（等价于用户把鼠标移到菜单项），
`--auto-click` 每 1.5 s 合成一次点击边沿；**不给 `--pick`**。

断言（当前已验证的真值，改了要重钉）：
  1. 日志出现 `title: picked New Game`；
  2. 出现 `title: start transition`（白场过渡）与 `vm: started at pc=0x`；
  3. 14 s 内至少 4 条 `text:` 正文；
  4. 13 s 的截图不是白场（mean < 220）；
  5. 当前 exe 口径下正文里 `」` 0 条（第 335 轮的结果）。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_title_click_to_story.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def read_bmp_mean(path):
    """读 32 位 BMP 的粗亮度（不需要 numpy）。"""
    import struct

    with open(path, 'rb') as f:
        data = f.read()
    if len(data) < 54:
        return None
    off = struct.unpack_from('<I', data, 10)[0]
    w = struct.unpack_from('<i', data, 18)[0]
    h = struct.unpack_from('<i', data, 22)[0]
    bpp = struct.unpack_from('<H', data, 28)[0]
    if bpp != 32 or w <= 0 or h <= 0:
        return None
    h = abs(h)
    stride = w * 4
    total = 0
    n = 0
    for yy in range(0, h, 16):
        base = off + yy * stride
        for xx in range(0, w, 16):
            o = base + xx * 4
            total += data[o] + data[o + 1] + data[o + 2]
            n += 1
    return total / (3.0 * n) if n else None


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    script = os.path.join(GAME, 'iroseka.hcb')
    if not os.path.isfile(script):
        print('SKIP: 缺游戏数据 %s' % script)
        return 0
    os.makedirs(OUT, exist_ok=True)
    shot = os.path.join(OUT, 'click-story.bmp')
    log = os.path.join(OUT, 'click-story.log')
    for p in (shot, log):
        if os.path.isfile(p):
            os.remove(p)

    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb',
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', '14', '--no-audio',
            '--shot-at', '13000', '--screenshot', shot, '--log', log]
    print('run: ' + ' '.join(argv[1:]))
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=180)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 180 s 没有退出（可能卡在模态框/死循环）')
        return 1
    out = proc.stdout.decode('utf-8', 'replace')
    check(proc.returncode == 0, 'shell exit 0（实际 %d）' % proc.returncode)
    text = ''
    if os.path.isfile(log):
        with open(log, 'rb') as f:
            text = f.read().decode('utf-8', 'replace')
    if not text:
        text = out
    check('title: picked New Game' in text, '点击选中了 New Game')
    check('title: start transition' in text, '进入白场过渡')
    check('vm: started at pc=0x' in text, '脚本在过渡里启动')
    lines = [l for l in text.splitlines() if l.strip().startswith('[')
             and '] ' in l and 'text:' in l]
    check(len(lines) >= 4, '14 s 内至少 4 条正文（实际 %d）' % len(lines))
    brackets = [l for l in lines if '」' in l]
    check(len(brackets) == 0, '正文里 `」` 0 条（实际 %d）' % len(brackets))
    mean = read_bmp_mean(shot) if os.path.isfile(shot) else None
    check(mean is not None, '13 s 截图可读')
    if mean is not None:
        check(mean < 220.0, '13 s 已经离开白场（mean %.0f）' % mean)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 标题→正文的点击路径可用（不依赖 --pick），'
          '故事段可从窗口自行验收')
    return 0


if __name__ == '__main__':
    sys.exit(main())