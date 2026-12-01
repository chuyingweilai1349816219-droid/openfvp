#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""门禁：脚本输入面基线 `ref/script-input-surface.json` 与扫描结果一致。

这张表回答"正文里到底能点什么"（2026-12-01，第 49 轮）：

- 五彩 `PrimHit` 共 211 处，覆盖的图元号里**有**系统菜单 8 项
  （`141/144/147/150/153/156/159/162`）—— 它们是菜单**打开后**的点击处理；
- 但正文对话循环 `0x36000..0x3A000` 里只有 **11 处** `PrimHit`，图元号正好是
  `52/55/58/61/64/67/70/73/76/79/82`（`fc_*` 快捷条，步长 3），**没有** 141..164；
- 所以正文里脚本只认这 11 个快捷条图标；系统菜单入口在别处（主循环
  `0x3BBC2`，正文不回主循环——见 `tests/verify_system_menu_probe.py`）。

断言：
  1. `scripts/scan-script-input.py --check` 退出码 0（基线没漂）；
  2. iroseka 的 primhit 图元集合包含 141..162 那 8 项；
  3. `0x36000..0x3A000` 区间的 PrimHit 恰好 11 处，id 集合 = fc_ 那 11 个；
  4. 该区间内没有 141..164。

缺游戏数据时 SKIP 并返回 0。

用法：python tests/verify_script_input_surface.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
ROOT = FVP
REF = os.path.join(FVP, 'ref', 'script-input-surface.json')
TOOL = os.path.join(FVP, 'scripts', 'scan-script-input.py')
PY = sys.executable
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD')
FC_IDS = {52, 55, 58, 61, 64, 67, 70, 73, 76, 79, 82}
SYS_IDS = {141, 144, 147, 150, 153, 156, 159, 162}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    script = os.path.join(GAME, 'iroseka.hcb')
    if not os.path.isfile(script):
        print('SKIP: 缺游戏数据 %s' % script)
        return 0
    if not os.path.isfile(TOOL) or not os.path.isfile(REF):
        print('SKIP: 缺 scripts/scan-script-input.py 或 ref/script-input-surface.json')
        return 0

    proc = subprocess.run([PY, '-X', 'utf8', TOOL, '--check'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=180)
    out = proc.stdout.decode('utf-8', 'replace')
    check(proc.returncode == 0, '--check 退出码 0（实际 %d）' % proc.returncode)
    print('     ' + out.strip().splitlines()[-1] if out.strip() else '     (no output)')

    data = json.load(open(REF, encoding='utf-8'))
    game = data['games'].get('iroseka')
    check(game is not None, '基线里有 iroseka')
    if game is None:
        return 1

    ids = {r['id'] for r in game['primhit']}
    check(SYS_IDS <= ids, '系统菜单 8 项（141..162）在 PrimHit 图元集合里')
    check(FC_IDS <= ids, 'fc_* 11 个快捷条图标在 PrimHit 图元集合里')

    loop = [r for r in game['primhit'] if 0x36000 <= r['pc'] < 0x3A000]
    loop_ids = {r['id'] for r in loop}
    check(len(loop) == 11, '正文对话循环里 PrimHit 恰好 11 处（实际 %d）'
          % len(loop))
    check(loop_ids == FC_IDS,
          '对话循环的 PrimHit 恰好是那 11 个 fc_ 图标（实际 %s）'
          % sorted(loop_ids))
    check(not (loop_ids & set(range(141, 165))),
          '对话循环里没有任何 141..164 的命中检查')

    # ---- fc_* 的 11 个图标在全脚本被检查 91 次，分成 7 个区段（第 56 轮）----
    fc_all = sorted([r for r in game['primhit'] if r['id'] in FC_IDS],
                    key=lambda r: r['pc'])
    check(len(fc_all) == 91, 'fc_ 图标全脚本 PrimHit 91 处（实际 %d）'
          % len(fc_all))
    groups = []
    if fc_all:
        cur = [fc_all[0]]
        for r in fc_all[1:]:
            if r['pc'] - cur[-1]['pc'] > 0x400:
                groups.append(cur)
                cur = [r]
            else:
                cur.append(r)
        groups.append(cur)
    check(len(groups) == 7, 'fc_ 的检查分成 7 个区段（实际 %d）' % len(groups))
    spans = ['0x%06x..0x%06x' % (g[0]['pc'], g[-1]['pc']) for g in groups]
    print('     ' + ' | '.join(spans))
    check(any(0x520AB <= g[0]['pc'] <= 0x52484 for g in groups),
          '存在 0x520AB..0x52484 的"等待输入"区段（fc_ 点击分发候选）')
    check(any(0x5BF32 <= g[0]['pc'] <= 0x5BF95 for g in groups),
          '存在 0x5BF32..0x5BF95 的主循环区段')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 正文对话循环只检查 11 个 fc_ 快捷条；系统菜单项（141..162）'
          '只在菜单打开后的路径里被命中检查')
    return 0


if __name__ == '__main__':
    sys.exit(main())