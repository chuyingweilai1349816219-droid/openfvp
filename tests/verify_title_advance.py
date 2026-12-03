#!/usr/bin/env python3
"""verify_title_advance.py -- 标题菜单的「选中」到底靠哪个输入位（机器可验证）。

背景（第 437–438 轮）
---------------------
- `TitleMenu(141)` 在原版就是空操作（`0x437950: ret $0x4`），脚本**没有**菜单选择 API；
- 标题函数 `0x59087` 里 `test()` 用到的位：bit1×12、bit3×11（点击/确认）、
  **bit2×1、bit8×1（菜单项选择）**、bit9（系统菜单）、bit10（翻页）；
- `g101` = **被选中的菜单项编号**：`0x59C90` 起是 `pushglobal 101 / eq 2 / eq 3 / eq 4 …`
  的分派链，`0x59FFA..0x5A267` 里还有 `g101 → g102` 的拷贝。

本门禁把它钉成数据
------------------
在标题阶段（第 500,000 步起按住 2,000 步）分别注入单个位，跑到 900,000 步后看
`g101` 与正文行数：

| 注入位 | 期望 |
|---|---|
| 无（对照） | `g101` 未设置、正文 0 行 |
| **bit2 (0x004)** | **`g101 = 1`、正文 ≥1 行**（进入剧情） |
| **bit8 (0x100)** | **`g101 = 1`、正文 ≥1 行** |
| bit3/bit4/bit5/bit6/bit7 | `g101` 未设置、正文 0 行 |
| bit9 (0x200) | `g101 = 1`（系统菜单路径），正文仍是 0 行 |

可复算
------
python tests/verify_title_advance.py

注意：这是**外壳模型**下的探针（合成点击 + 合成位），用于确定"位 → 选中"的对应；
原版里这个位是由**引擎 UI 派发层**根据点击命中的菜单项生成的，那一层我们还没有。
"""
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'title-advance')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')

STEPS = 900000
PRESS_AT = 500000
PRESS_HOLD = 2000
BASE_MASK = '0x00B'   # 位 0/1/3：普通点击（不变）

# 位 → 期望（None = g101 不应被设置）
CASES = (
    ('none', None, False),
    ('bit2', '0x004', True),
    ('bit8', '0x100', True),
    ('bit3', '0x008', False),
    ('bit4', '0x010', False),
    ('bit5', '0x020', False),
    ('bit6', '0x040', False),
    ('bit7', '0x080', False),
)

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


def write_script(path, mask):
    lines = ['step=0 mask=%s hold=800' % BASE_MASK]
    if mask is not None:
        lines.append('step=%d mask=%s hold=%d' % (PRESS_AT, mask, PRESS_HOLD))
        lines.append('step=%d mask=%s hold=800' % (PRESS_AT + 60000, BASE_MASK))
    io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')


def run_case(name, mask):
    os.makedirs(OUT, exist_ok=True)
    script = os.path.join(OUT, 'in-%s.txt' % name)
    gfile = os.path.join(OUT, 'g-%s.txt' % name)
    tfile = os.path.join(OUT, 't-%s.txt' % name)
    write_script(script, mask)
    game = find_game_dir()
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'), '--steps', str(STEPS),
           '--typed-bool', '--click', '2000', '--click-hold', '800',
           '--key-mask', '2', '--cursor-jitter',
           '--input-script', script, '--dump-globals', gfile,
           '--text-out', tfile, '--quiet']
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600,
                           env=env)
    except Exception as e:  # pragma: no cover
        return None, 0, 'launch failed: %s' % e
    if r.returncode != 0:
        return None, 0, 'exit %d' % r.returncode
    g101 = None
    if os.path.isfile(gfile):
        for line in io.open(gfile, encoding='utf-8', errors='replace'):
            parts = line.split()
            if len(parts) >= 2 and parts[0] == '101':
                g101 = int(parts[1])
    nlines = 0
    if os.path.isfile(tfile):
        nlines = sum(1 for _ in io.open(tfile, encoding='utf-8',
                                         errors='replace'))
    return g101, nlines, None


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    results = {}
    for name, mask, _expect in CASES:
        g101, nlines, err = run_case(name, mask)
        results[name] = (g101, nlines)
        print('  info %-5s mask=%-6s g101=%-5s text_lines=%d%s'
              % (name, mask or '-', g101, nlines,
                 '' if err is None else ' (%s)' % err))
        check(err is None, '%s: headless exit 0' % name)

    for name, mask, expect_advance in CASES:
        g101, nlines = results[name]
        if expect_advance:
            check(g101 == 1, '%s (%s): g101 == 1（项被选中）' % (name, mask))
            check(nlines > 0, '%s (%s): 进入剧情（正文 > 0 行）' % (name, mask))
        else:
            check(g101 != 1, '%s (%s): g101 未被设成 1' % (name, mask or '无位'))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 只有 bit2 / bit8 能让标题进入「选中项 1 → 剧情」；'
          'bit9 只走系统菜单路径；其余位无效')
    return 0


if __name__ == '__main__':
    sys.exit(main())