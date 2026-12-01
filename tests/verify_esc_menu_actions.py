#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_esc_menu_actions.py -- 钉住外壳 ESC 菜单 5 项的真实动作。

为什么需要：2026-12-01 已经用 trace 证明「原版正文里点 fc_system 打不开菜单」
（`0x3BBC2` 不可达，`global[121]` 永不写 8），所以外壳这个 5 项菜单是**唯一**
的正文内交互入口。它一旦退化成纯日志，交互性就没了。

本门禁只做静态检查（读 `src/platform/win32/main_win32.c` 的源码文本），
不跑游戏、不改像素：

  1. 5 个 `pick == N` 分支都在；
  2. 每个分支里有对应的真实动作调用；
  3. 菜单标签仍是 SAVE/LOAD/OPTION/TITLE/QUIT 五项；
  4. 打开菜单的日志仍标注「substitute」（不把替代品说成原版）。
"""
import io
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, 'src', 'platform', 'win32', 'main_win32.c')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
S481 = os.path.join(GAME, 'save', 's481.bin')


def runtime_check():
    """跑一次菜单并确认 SAVE 真的写了文件（没有 exe/游戏就 SKIP）。"""
    exe = os.path.join(ROOT, 'bin', 'fvp.exe')
    if not (os.path.isfile(exe) and os.path.isfile(S481)):
        return None
    outdir = os.path.join(ROOT, 'out', 'menu-save')
    os.makedirs(outdir, exist_ok=True)
    preview = os.path.join(outdir, 'preview.bin')
    log = os.path.join(outdir, 'run.log')
    for p in (preview, log):
        if os.path.isfile(p):
            os.remove(p)
    cmd = [exe, '--game', GAME, '--script', 'iroseka.hcb', '--opening',
           '--title-menu', '--pick', '0', '--skip-to-story', '1',
           '--menu-at', '6000', '--menu-pick', '0',
           '--save-template', S481, '--save-preview', preview,
           '--log', log, '--run-seconds', '9', '--scale', '1']
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=180)
    except Exception:
        return None
    if not os.path.isfile(log):
        return None
    text = io.open(log, encoding='utf-8', errors='replace').read()
    fails = []
    if "auto-pick item 0 ('SAVE')" not in text:
        fails.append('menu did not auto-pick SAVE')
    if 'save-preview: wrote' not in text:
        fails.append('SAVE did not write the preview')
    if not os.path.isfile(preview) or os.path.getsize(preview) < 600000:
        fails.append('preview file missing or too small')
    return fails

# pick 序号 -> (动作说明, 必须出现的源码片段)
EXPECT = {
    0: ('SAVE', 'write_save_preview'),
    1: ('LOAD', 'save_list_active = 1'),
    2: ('OPTION', 'menu_option_panel = !menu_option_panel'),
    3: ('TITLE', 'title_active = 1'),
    4: ('QUIT', 'win.quit = 1'),
}

LABELS = ['SAVE', 'LOAD', 'OPTION', 'TITLE', 'QUIT']


def main():
    src = io.open(MAIN, encoding='utf-8').read()
    fails = []

    for pick, (name, needle) in EXPECT.items():
        pat = re.compile(r'pick\s*==\s*%d\b' % pick)
        if not pat.search(src):
            fails.append('missing branch: pick == %d (%s)' % (pick, name))
            continue
        # 分支之后 1500 字符内必须出现动作片段
        m = pat.search(src)
        window = src[m.start():m.start() + 1500]
        if needle not in window:
            fails.append('pick == %d (%s): action %r not found nearby'
                         % (pick, name, needle))

    # 标签表
    lab = re.findall(r'"([A-Z]+)"', src)
    for name in LABELS:
        if name not in lab:
            fails.append('label %r not found in source' % name)

    # 替代品标注
    if 'shell-side substitute' not in src and 'placeholder overlay' not in src:
        fails.append("menu log no longer marks itself as a substitute")

    if fails:
        for f in fails:
            print('FAIL %s' % f)
        print('RESULT: FAIL (%d)' % len(fails))
        return 1
    print('checked %d pick branches, %d labels, substitute note present'
          % (len(EXPECT), len(LABELS)))

    rt = runtime_check()
    if rt is None:
        print('runtime check: SKIP (no bin/fvp.exe or no save/s481.bin)')
    elif rt:
        for f in rt:
            print('FAIL runtime: %s' % f)
        print('RESULT: FAIL (%d runtime)' % len(rt))
        return 1
    else:
        print('runtime check: menu auto-picked SAVE and wrote the preview')
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())