#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_win32_shell.py —— 桌面外壳（`bin/fvp.exe`）端到端门禁（8 项）。

为什么需要它：headless 只验证 VM/渲染内核；真正"可交互"的载体是 Win32 外壳
（窗口 / GDI 呈现 / 60 Hz 帧循环 / 输入 / 音频）。该外壳自带一个可离线跑的回归模式：
`--run-seconds S --auto-click MS --screenshot FILE --log FILE`，跑完自动退出并留下日志。

本门禁跑一次真实脚本（约 45 秒），断言：

  1. 进程退出码 0，日志末尾 `exit: code=0`；
  2. 走完了 `--run-seconds`（`exit  run-seconds`）；
  3. **文本层真的收到内容**：`text out` 里 layer 0 的 a/b 都 > 0（正文层）；
  4. **人名层也收到内容**：layer 8 的 a/b > 0（2026-12-03 首次在桌面路径上看到人名板可见，
     画面：`真紅` + `屋上は、突然に始まった…`）；
  5. 历史（回想）条数 > 0（`history  count=N`）；
  6. **没有未实现命令**：`unimpl cmds    none`；
  7. 截图 BMP 存在且尺寸 = 1920*1080*4 + 54（32 位 BMP 头 54 字节）；
  8. 日志里没有致命的 `error`/`FAIL`。

没有游戏数据或 `bin/fvp.exe` 未构建时整体 SKIP（退出码 0）。跑一次约 45 秒，属"慢门禁"。
"""
import glob
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out')
FVP = os.path.join(ROOT, 'bin', 'fvp.exe')

RUN_SECONDS = 45
AUTO_CLICK_MS = 400
BMP_SIZE = 54 + 1920 * 1080 * 4

fails = []
passes = 0


def check(cond, msg):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(msg)


def find_game_dir():
    hits = glob.glob(r'C:\Users\Mechrevo\Downloads\**\iroseka.hcb', recursive=True)
    return os.path.dirname(hits[0]) if hits else None


def main():
    if not os.path.isfile(FVP):
        print('SKIP: %s missing (build with: build.ps1 win32)' % FVP)
        return 0
    game = find_game_dir()
    if game is None:
        print('SKIP: iroseka.hcb not found under Downloads')
        return 0
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    shot = os.path.join(OUT, 'win32-shell.bmp')
    log = os.path.join(OUT, 'win32-shell.log')
    for p in (shot, log):
        if os.path.exists(p):
            os.unlink(p)

    cmd = [FVP, '--game', game,
           '--run-seconds', str(RUN_SECONDS),
           '--auto-click', str(AUTO_CLICK_MS),
           '--screenshot', shot, '--log', log, '--no-audio']
    try:
        p = subprocess.run(cmd, capture_output=True, text=True,
                           encoding='utf-8', errors='replace',
                           timeout=RUN_SECONDS + 120)
    except subprocess.TimeoutExpired:
        check(False, '桌面外壳在 %d 秒内没有退出' % (RUN_SECONDS + 120))
        print('verify_win32_shell: %d passed, %d failed' % (passes, len(fails)))
        for f in fails:
            print('  FAIL:', f)
        return 1

    text = ''
    if os.path.exists(log):
        text = io.open(log, encoding='utf-8', errors='replace').read()
    else:
        text = (p.stdout or '') + (p.stderr or '')

    check(p.returncode == 0, '进程退出码应为 0（实际 %d）' % p.returncode)
    check('exit: code=0' in text, '日志应含 "exit: code=0"')
    check(re.search(r'exit\s+run-seconds', text) is not None,
          '日志应显示按 --run-seconds 正常退出')

    m = re.search(r'text out\s+layer 0:\s*a=(\d+) b=(\d+)', text)
    check(m is not None and int(m.group(1)) > 0 and int(m.group(2)) > 0,
          '正文层(0)应收到文本：%r' % (m.group(0) if m else None))
    m8 = re.search(r'text out\s+layer 8:\s*a=(\d+) b=(\d+)', text)
    check(m8 is not None and int(m8.group(1)) > 0 and int(m8.group(2)) > 0,
          '人名层(8)应收到文本：%r' % (m8.group(0) if m8 else None))

    mh = re.search(r'history\s+count=(\d+)', text)
    check(mh is not None and int(mh.group(1)) > 0,
          '回想历史条数应 > 0：%r' % (mh.group(0) if mh else None))
    check(re.search(r'unimpl cmds\s+none', text) is not None,
          '不应有未实现命令（unimpl cmds none）')

    check(os.path.isfile(shot) and os.path.getsize(shot) == BMP_SIZE,
          '截图应为 %d 字节的 1920x1080 32 位 BMP（实际 %r）'
          % (BMP_SIZE, os.path.getsize(shot) if os.path.exists(shot) else None))
    check(not re.search(r'\bFATAL\b|\bFAIL\b', text), '日志不应含 FATAL/FAIL')

    print('verify_win32_shell: %d passed, %d failed' % (passes, len(fails)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())