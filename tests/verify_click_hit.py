#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_click_hit.py -- 端到端点击命中：真实鼠标左键位 + 光标位置 → 脚本自己的 PrimHit。

背景
----
第 450 轮把 M1-c 读通了：标题菜单的命中判定**不在引擎里**，而在脚本
`0x59087` 里 —— 它先采 `InputGetCursX/Y`（syscall 29/30），再用
`PrimHit(76)` 逐个测 prim `1501/1508/1515/1522/1529`（`0x5979A..0x59823`），
命中就 `call 0x59F13(项号)` 设选中。引擎只需要两样东西：**正确的光标坐标**
（`0x43B654` 取 `app+0x450/0x44E`）与**正确的 PrimHit**。

本门禁把这条链端到端钉死，三条断言：
1. 只给**原始鼠标左键位** `0x10`（不喂派生位 bit2），光标停在标题项上
   （1600,530）⇒ 脚本的 PrimHit 命中 ⇒ `g101 == 1`（项被选中）；
2. 同样配置下与"**直接注入派生位** `0x004`"的脚本状态**逐 global 完全相同**
   —— 证明 `0x441680` 的归一化（bit4 → bit2）在脚本层等价；
3. 光标移开到没有菜单项的位置（960,540）⇒ `g101` 不被设置
   —— 证明"命中"真的取决于光标坐标，不是"点一下就选中"。

注意：本门禁**不**断言进入正文。实测这条路径只到"选中"（`g101=1`、
正文 0 行）；进入正文还需要特定的位保持窗口（`tests/verify_title_advance.py`
用 500k 步处注入 2000 步才出 2 行），这是另一件事，已在 CHANGELOG 记录。

可复算：python tests/verify_click_hit.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
OUT = os.path.join(ROOT, 'out', 'click')
STEPS = 900000
ON_ITEM = '1600,530'   # 标题项上（实测命中）
OFF_ITEM = '960,540'   # 画面中央，无菜单项

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run(tag, cursor, mask):
    os.makedirs(OUT, exist_ok=True)
    g = os.path.join(OUT, 'g-%s.txt' % tag)
    t = os.path.join(OUT, 't-%s.txt' % tag)
    cmd = [HEADLESS, os.path.join(find_game_dir(), 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', mask, '--cursor-jitter',
           '--dump-globals', g, '--text-out', t, '--quiet']
    env = dict(os.environ)
    env['FVP_CURSOR'] = cursor
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=400,
                           env=env)
    except Exception as e:  # pragma: no cover
        return None, 0, 'launch failed: %s' % e
    if r.returncode != 0:
        return None, 0, 'exit %d' % r.returncode
    gv = {}
    for line in open(g, encoding='utf-8', errors='replace'):
        p = line.split()
        if len(p) >= 2:
            gv[p[0]] = p[1]
    n = sum(1 for _ in open(t, encoding='utf-8', errors='replace'))
    return gv, n, None


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    print('== 1. 原始鼠标左键位（0x10）落在标题项上 ⇒ 脚本 PrimHit 命中 ==')
    hit, lines_hit, err = run('raw', ON_ITEM, '0x10')
    check(err is None, 'raw 跑通%s' % ('' if err is None else '：' + err))
    check(hit is not None and hit.get('101') == '1',
          'g101 == 1（实际 %r）' % ((hit or {}).get('101'),))
    print('       正文行数=%d（本门禁不断言正文）' % lines_hit)

    print('== 2. 与"直接注入派生位 0x004"逐 global 相同（归一化等价） ==')
    bit2, _, err2 = run('bit2', ON_ITEM, '0x004')
    check(err2 is None, 'bit2 跑通%s' % ('' if err2 is None else '：' + err2))
    if hit is not None and bit2 is not None:
        diff = [k for k in set(hit) | set(bit2) if hit.get(k) != bit2.get(k)]
        check(not diff, '两次运行的 global 完全一致（差异 %d 个：%r）'
              % (len(diff), sorted(diff)[:8]))

    print('== 3. 光标移开 ⇒ g101 不被设置（命中取决于坐标） ==')
    off, _, err3 = run('off', OFF_ITEM, '0x10')
    check(err3 is None, 'off 跑通%s' % ('' if err3 is None else '：' + err3))
    check(off is not None and off.get('101') != '1',
          '光标在 %s 时 g101 != 1（实际 %r）' % (OFF_ITEM,
                                               (off or {}).get('101')))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 只给原始鼠标左键位 + 光标位置，脚本自己的 PrimHit 就能选中标题项；'
          '与直接注入派生位 bit2 的脚本状态逐 global 相同；光标移开则不选中')
    return 0


if __name__ == '__main__':
    sys.exit(main())