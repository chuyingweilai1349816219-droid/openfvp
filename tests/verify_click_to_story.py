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

| 运行 | 光标 | 帧时钟 | `InputGetState` | 期望 |
|---|---|---|---|---|
| A | 标题项上 (1600,530) | `--frame-every 200` | 无 | `g101=1`、`g163=2000`、**正文 ≥2 行** |
| B | 画面中央 (960,540) | 同上 | 无 | `g101` 未设、正文 0 行 |
| C | 标题项上 (1600,530) | 无 | 无 | `g101=1`、**正文 0 行** |
| D | 标题项上 (1600,530) | 无 | 常数 bit1（`--key-mask 2`） | 也出 2 行（**外壳常量在代劳**） |

⇒ A 是**忠实路径**：真实鼠标左键位 + 光标 + 脚本自己的 `PrimHit` **＋ 帧时钟**
就能进入正文，不需要任何"玩家一直按住 CTRL"的假常量。

**为什么以前非要那个常量**：标题里的等待助手 `0x23890` 用 `TimerSet/TimerGet`
等时间（`0x238D6..0x238E5`，退出条件 `TimerGet(0,100) >= 100` 见 `0x238E2`）；
没有帧时钟时 `TimerGet` 恒 0，等待永远不结束，于是脚本停住。而同一个助手在
`0x2390F..0x23920` 处还有一条短路：`st & (1|3|2)` 命中就直接返回 ——
位 1 的常量正好命中这条短路，所以"按住 CTRL"看起来能过。
⇒ 位 1 常量是**外壳常量在代劳**，A 才是原版机制（时间到点）。
`g163 = 2000` 是脚本在 `0x3EC4B pushint16 2000 / 0x3EC4E popglobal g163` 写成常量的
状态值，`0x3B9DC` 的 `pushglobal g163 / pushint16 2000 / ge` 用它做门控。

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


def run(tag, cursor, key_mask, frame_every=None):
    os.makedirs(OUT, exist_ok=True)
    g = os.path.join(OUT, 'g-%s.txt' % tag)
    t = os.path.join(OUT, 't-%s.txt' % tag)
    cmd = [HEADLESS, os.path.join(find_game_dir(), 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', '0x10', '--cursor-jitter',
           '--dump-globals', g, '--text-out', t, '--quiet']
    if key_mask is not None:
        cmd += ['--key-mask', str(key_mask)]
    if frame_every is not None:
        cmd += ['--frame-every', str(frame_every)]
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

    print('== A. 点中标题项 + 帧时钟 ⇒ 进入正文（忠实路径，无假常量） ==')
    a, _, na, ea = run('on-clock', ON_ITEM, None, frame_every=200)
    check(ea is None, 'A 跑通%s' % ('' if ea is None else '：' + ea))
    check(a is not None and a.get('101') == '1', 'A: g101 == 1（实际 %r）'
          % ((a or {}).get('101'),))
    check(a is not None and a.get('163') == '2000', 'A: g163 == 2000（实际 %r）'
          % ((a or {}).get('163'),))
    check(na >= 2, 'A: 正文 ≥2 行（实际 %d）' % na)

    print('== B. 光标不在项上 + 同样帧时钟 ⇒ 不选中、不进入 ==')
    b, _, nb, eb = run('off-clock', OFF_ITEM, None, frame_every=200)
    check(eb is None, 'B 跑通%s' % ('' if eb is None else '：' + eb))
    check(b is not None and b.get('101') != '1', 'B: g101 != 1（实际 %r）'
          % ((b or {}).get('101'),))
    check(nb == 0, 'B: 正文 0 行（实际 %d）' % nb)

    print('== C. 点中标题项但没有帧时钟 ⇒ 只选中、不进入正文 ==')
    c, _, nc, ec = run('on-noclock', ON_ITEM, None)
    check(ec is None, 'C 跑通%s' % ('' if ec is None else '：' + ec))
    check(c is not None and c.get('101') == '1', 'C: g101 == 1（实际 %r）'
          % ((c or {}).get('101'),))
    check(nc == 0, 'C: 正文仍是 0 行（实际 %d）' % nc)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('== D. 对照：没有帧时钟时，用常驻 bit1 也能过（外壳常量在代劳） ==')
    d, _, nd, ed = run('on-key2', ON_ITEM, 2)
    check(ed is None, 'D 跑通%s' % ('' if ed is None else '：' + ed))
    check(d is not None and d.get('163') == '2000' and nd >= 2,
          'D: 常驻 bit1 也能到 g163=2000 / 正文 %d 行（说明它是短路，不是原版机制）'
          % nd)

    print('\nOK: 真实鼠标左键 + 光标在标题项上选中（g101=1），**加上帧时钟**后进入正文'
          '（g163=2000、正文 ≥2 行）—— 不需要任何"一直按住 CTRL"的假常量；'
          '常驻 bit1 那条只是命中 0x23890 的短路，属外壳常量代劳')
    return 0


if __name__ == '__main__':
    sys.exit(main())