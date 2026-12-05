#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_click_to_story.py -- 真实点击选中标题项后进入正文（三路对照）。

背景
----
前两轮把链路拆成了两段并分别验证过：
  * `tests/verify_click_hit.py`：**原始鼠标左键位 `0x10` + 光标落在标题项上** ⇒
    脚本自己的 `PrimHit` 命中 ⇒ `g101 = 1`（但正文 0 行）；
  * `tests/verify_title_advance.py`：用 `--input-script` 直接注入**派生位 bit2**
    在 500k 步保持 2000 步 ⇒ `g101 = 1` + **2 行正文**。

本轮把两段接起来，并给出"到底缺什么"的三路对照（同一套点击参数，只改一个变量）：

| 运行 | 光标 | `InputGetState` | 期望 |
|---|---|---|---|
| A | 标题项上 (1600,530) | 常数 bit1（`--key-mask 2`） | `g101=1`、`g163=2000`、**正文 ≥2 行** |
| B | 画面中央 (960,540) | 同上 | `g101` 未设、正文 0 行 |
| C | 标题项上 (1600,530) | 不给（默认 0） | `g101=1`、**正文 0 行** |

⇒ 结论：**"点中标题项"与"进入正文"是两件独立的事** —— 前者只要真实点击 +
脚本自己的 PrimHit；后者还要求 `InputGetState` 的 bit1（键位表里 = CTRL）持续为 1。
`g163 = 2000` 是脚本在 `0x3EC4B pushint16 2000 / 0x3EC4E popglobal g163` 处**写成常量**
的状态值，`0x3B9DC` 里 `pushglobal g163 / pushint16 2000 / ge` 用它做门控。

可复算：python tests/verify_click_to_story.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
OUT = os.path.join(ROOT, 'out', 'click-story')
STEPS = 1200000
ON_ITEM = '1600,530'
OFF_ITEM = '960,540'

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run(tag, cursor, key_mask):
    os.makedirs(OUT, exist_ok=True)
    g = os.path.join(OUT, 'g-%s.txt' % tag)
    t = os.path.join(OUT, 't-%s.txt' % tag)
    cmd = [HEADLESS, os.path.join(find_game_dir(), 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', '0x10', '--cursor-jitter',
           '--dump-globals', g, '--text-out', t, '--quiet']
    if key_mask is not None:
        cmd += ['--key-mask', str(key_mask)]
    env = dict(os.environ)
    env['FVP_CURSOR'] = cursor
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600,
                           env=env)
    except Exception as e:  # pragma: no cover
        return None, None, 0, 'launch failed: %s' % e
    if r.returncode != 0:
        return None, None, 0, 'exit %d' % r.returncode
    gv = {}
    for line in open(g, encoding='utf-8', errors='replace'):
        p = line.split()
        if len(p) >= 2:
            gv[p[0]] = p[1]
    n = sum(1 for _ in open(t, encoding='utf-8', errors='replace'))
    return gv, None, n, None


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    print('== A. 点中标题项 + InputGetState bit1 ⇒ 进入正文 ==')
    a, _, na, ea = run('on-key2', ON_ITEM, 2)
    check(ea is None, 'A 跑通%s' % ('' if ea is None else '：' + ea))
    check(a is not None and a.get('101') == '1', 'A: g101 == 1（实际 %r）'
          % ((a or {}).get('101'),))
    check(a is not None and a.get('163') == '2000', 'A: g163 == 2000（实际 %r）'
          % ((a or {}).get('163'),))
    check(na >= 2, 'A: 正文 ≥2 行（实际 %d）' % na)

    print('== B. 光标不在项上 + 同样 key-mask ⇒ 不选中、不进入 ==')
    b, _, nb, eb = run('off-key2', OFF_ITEM, 2)
    check(eb is None, 'B 跑通%s' % ('' if eb is None else '：' + eb))
    check(b is not None and b.get('101') != '1', 'B: g101 != 1（实际 %r）'
          % ((b or {}).get('101'),))
    check(nb == 0, 'B: 正文 0 行（实际 %d）' % nb)

    print('== C. 点中标题项但 state 无 bit1 ⇒ 只选中、不进入正文 ==')
    c, _, nc, ec = run('on-nokey', ON_ITEM, None)
    check(ec is None, 'C 跑通%s' % ('' if ec is None else '：' + ec))
    check(c is not None and c.get('101') == '1', 'C: g101 == 1（实际 %r）'
          % ((c or {}).get('101'),))
    check(nc == 0, 'C: 正文仍是 0 行（实际 %d）' % nc)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 真实鼠标左键 + 光标在标题项上可选中（g101=1），加上 InputGetState bit1 '
          '后才能进入正文（g163=2000、正文 ≥2 行）；两件事彼此独立')
    return 0


if __name__ == '__main__':
    sys.exit(main())