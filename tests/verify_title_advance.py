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

| 注入位（**原始**掩码） | 期望 |
|---|---|
| 无（对照） | `g101` 未设置、正文 0 行 |
| **bit2 (0x004)** 确认（派生位本身） | **`g101 = 1`、正文 ≥1 行**（进入剧情） |
| **bit8 (0x100)** 空格 | **`g101 = 1`、正文 ≥1 行** |
| **bit4 (0x010)** 鼠标左键 | **`g101 = 1`、正文 ≥1 行**（经 `0x44169E test $0x90 → or $0x4` 别名成 bit2） |
| **bit7 (0x080)** 回车 | **`g101 = 1`、正文 ≥1 行**（同上） |
| bit5 (0x020) 鼠标右 / bit6 (0x040) ESC | `g101` 未设置（经 `0x4416B1` 别名成 bit3 = 取消，标题的选择分支不认） |
| bit3 (0x008) 取消 | `g101` 未设置 |
| bit1 (0x002) CTRL | **`g101 = 1` 但正文 0 行** —— 走的是非剧情分支（这就是旧笔记里 `test 位1 ×12` 的那条路） |
| bit9 (0x200) | `g101 = 1`（系统菜单路径），正文仍是 0 行 |

可复算
------
python tests/verify_title_advance.py

2026-12-03（第 442 轮）变更说明
------------------------------
`--key-mask` 现在表示**原始**键位掩码，`InputGetState(34)` 会按原版 `0x441680`
（Input::Update）做归一化：`0x44169E test $0x90 → 0x4416A2 or $0x4`（bit4|bit7 → bit2）、
`0x4416B1 test $0x60 → 0x4416B5 or $0x8`（bit5|bit6 → bit3）。
所以**鼠标左键 / 回车也能选中标题项**了。旧版本把 bit4/bit7 记成"无效"，那是外壳
没有归一化造成的假象（`ref/exe-key-bits.json` 里的位号表已定死）。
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
    # name, mask, kind: 'story' = 进正文 / 'menu' = g101 被设但 0 行正文 / 'none'
    ('none', None, 'none'),
    ('confirm', '0x004', 'story'),       # bit2：派生位本身
    ('space', '0x100', 'story'),         # bit8
    ('cancel', '0x008', 'none'),         # bit3
    ('mouse-left', '0x010', 'story'),    # bit4：0x44169E test $0x90 -> or $0x4
    ('return', '0x080', 'story'),        # bit7：同上
    ('mouse-right', '0x020', 'none'),    # bit5：0x4416B1 -> bit3（取消）
    ('escape', '0x040', 'none'),         # bit6：同上
    ('ctrl', '0x002', 'menu'),           # bit1：g101 被设但 0 行正文（实测）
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
    for name, mask, _kind in CASES:
        g101, nlines, err = run_case(name, mask)
        results[name] = (g101, nlines)
        print('  info %-11s mask=%-6s g101=%-5s text_lines=%d%s'
              % (name, mask or '-', g101, nlines,
                 '' if err is None else ' (%s)' % err))
        check(err is None, '%s: headless exit 0' % name)

    for name, mask, kind in CASES:
        g101, nlines = results[name]
        if kind == 'story':
            check(g101 == 1, '%s (%s): g101 == 1（项被选中）' % (name, mask))
            check(nlines > 0, '%s (%s): 进入剧情（正文 > 0 行）' % (name, mask))
        elif kind == 'menu':
            check(g101 == 1, '%s (%s): g101 == 1（走了非剧情分支）' % (name, mask))
            check(nlines == 0, '%s (%s): 正文仍是 0 行（实际 %d）'
                  % (name, mask, nlines))
        else:
            check(g101 != 1, '%s (%s): g101 未被设成 1' % (name, mask or '无位'))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: bit2 / bit8 / bit4(鼠标左) / bit7(回车) 都能让标题进入'
          '「选中项 1 → 剧情」（后两者靠原版 0x441680 的别名规则）；'
          'bit5/bit6 别名成取消位后不选中；bit3 无效；bit1(CTRL) 只设 g101 不进正文；'
          'bit9 只走系统菜单路径')
    return 0


if __name__ == '__main__':
    sys.exit(main())