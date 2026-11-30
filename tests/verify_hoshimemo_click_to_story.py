#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""目标 ① 的门禁（第二部作品）：**不靠 `--pick`**，用"悬停 + 点击"把
《星空的记忆 HD》从标题点进正文。

iroseka 那条早有门禁（`tests/verify_title_click_to_story.py`，2026-11-29 第 354 轮），
但它只钉第一部作品。第二部作品从标题进正文的路径一直没单独验过——而两作的
**标题进场时间轴不同**（`ref/title-enter.json`：五彩 2000/2400/2560 共 4000 ms，
星空 1000/1400/1560 共 3000 ms），点击落在进场的哪一段、白场过渡何时开始，
都不是"第一部通了第二部就通"。

这条路径要真的走：`click_edges` → `fvp_title_profile_hit()` → `title_hover`
→ `picked` → 白场过渡 → `fvp_vm_start()`。所以门禁**不给 `--pick`**：

    bin/fvp.exe --title-menu --title-hover 0 --auto-click 1500
                --run-seconds 20 --shot-at 18000 --no-audio ...

`--title-hover 0` 把光标预置在 GAME START 上（等价于用户把鼠标移过去），
`--auto-click` 每 1.5 s 合成一次点击边沿。

断言（实测真值，改了要重钉）：
  1. 日志出现 `title: picked New Game`；
  2. 出现 `title: start transition`（白场过渡）与 `vm: started at pc=0x`；
  3. 20 s 内至少 5 条 `text:` 正文（星空开场有三张章节卡，第一句正文在 ~9.5 s）；
  4. 18 s 的截图不是白场（粗亮度 mean < 220）。

缺 `bin/fvp.exe` 或游戏数据时 SKIP 并返回 0。

用法：python tests/verify_hoshimemo_click_to_story.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
OUT = os.path.join(FVP, 'out')
GAME = r'C:\Users\Mechrevo\Downloads\hoshimemo_installed'
SHELL = os.path.join(FVP, 'bin', 'fvp.exe')
RUN_S = 20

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
    script = os.path.join(GAME, 'Hoshimemo_HD.hcb')
    if not os.path.isfile(script):
        print('SKIP: 缺游戏数据 %s' % script)
        return 0
    os.makedirs(OUT, exist_ok=True)
    shot = os.path.join(OUT, 'hoshimemo-click-story.bmp')
    log = os.path.join(OUT, 'hoshimemo-click-story.log')
    for p in (shot, log):
        if os.path.isfile(p):
            os.remove(p)

    argv = [SHELL, '--game', GAME, '--script', 'Hoshimemo_HD.hcb',
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', str(RUN_S), '--no-audio',
            '--shot-at', '18000', '--screenshot', shot, '--log', log]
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
    check(len(lines) >= 5, '%d s 内至少 5 条正文（实际 %d）'
          % (RUN_S, len(lines)))
    # 星空开场的章节标题是层 6（不是 iroseka 的层 9）：正文开始时它已经写进去了。
    check(any('text: [6]' in l for l in lines),
          '章节标题层 6 的写入出现过（星空的三张章节卡）')

    mean = read_bmp_mean(shot) if os.path.isfile(shot) else None
    check(mean is not None, '18 s 截图可读')
    if mean is not None:
        check(mean < 220.0, '18 s 已经离开白场（mean %.0f）' % mean)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 《星空的记忆 HD》标题→正文的点击路径可用（不依赖 --pick），'
          '第二部作品的故事段也能从窗口自行验收')
    return 0


if __name__ == '__main__':
    sys.exit(main())