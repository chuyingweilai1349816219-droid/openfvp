#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_motion_pools.py -- 动作命令 → 每帧补间池 + 子系统 #1 语义（A2-1 收尾门禁）。

被测结论（证据 `ref/exe-motion-pools.json`）
------------------------------------------
**命令 → 池**（每个 handler 自己把池地址加进 `ecx`）：

| 命令族 | id | 池 |
|---|---|---|
| MotionAlpha / Stop / Test | 42/43/44 | alpha `0x651E04`（256×24，tick `0x422840`） |
| MotionAnim / Stop / Test | 45/46/47 | frame anim `0x65380C`（32×1040，tick `0x4229D0`） |
| MotionMove / Stop / Test | 48/49/50 | move `0x65BA54`（4096×28，tick `0x422BA0`） |
| MotionMoveR / Stop / Test | 51/52/53 | rotate `0x679A5C`（512×24，tick `0x4231E0`） |
| MotionMoveS2 / Stop / Test | 54/55/56 | scale `0x67CE64`（512×28，tick `0x4235D0`） |
| MotionMoveZ / Stop / Test | 57/58/59 | z `0x680A6C`（512×24，tick `0x423C10`） |
| LipAnim / LipSync | 38/39 | lip-sync `0x683E74`（4×32，tick `0x4283A0`） |

**子系统 #1**（`0x42D3B0` / tick `0x42D330`）= 8 槽「矩形裁剪的 alpha 贴图」：
`slot+0x01` 是 prim_alt 索引（engine+0x61D064，64×52），prim_alt+0x00 是 sprite id
（→ engine+0x101064，1308 字节），矩形裁剪后走 `0x4242E0` / `0x424340` 带 alpha blit，
再 `0x437330` 刷新；`slot+0x08`/`0x0C` = 经过/时长，进度 = `elapsed*255/duration`。
两个辅助函数：`0x429950`（每帧）、`0x429700`（收尾）。

本门禁钉三件事
--------------
1. `scripts/extract-exe-motion-pools.py --check` 把 20 条命令→池与子系统 #1 的 17 条指令重新对上；
2. 每条命令的池名与上表一致（Start/Stop/Test 同族同池）；
3. 池身份表（容器基址 / 项数 / 元素大小 / tick）与第 475 轮 `ref/exe-ui-subsystems.json` 一致。

可复算
------
python tests/verify_motion_pools.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-exe-motion-pools.py')
EVIDENCE = os.path.join(ROOT, 'ref', 'exe-motion-pools.json')

EXPECT = {
    38: 'lipsync', 39: 'lipsync',
    42: 'alpha', 43: 'alpha', 44: 'alpha',
    45: 'frame', 46: 'frame', 47: 'frame',
    48: 'move', 49: 'move', 50: 'move',
    51: 'rotate', 52: 'rotate', 53: 'rotate',
    54: 'scale', 55: 'scale', 56: 'scale',
    57: 'z', 58: 'z', 59: 'z',
}
POOL_ID = {
    'alpha': ('engine+0x651E08', 256, 24, '0x422840'),
    'frame': ('engine+0x653810', 32, 1040, '0x4229D0'),
    'move': ('engine+0x65BA58', 4096, 28, '0x422BA0'),
    'rotate': ('engine+0x679A60', 512, 24, '0x4231E0'),
    'scale': ('engine+0x67CE68', 512, 28, '0x4235D0'),
    'z': ('engine+0x680A70', 512, 24, '0x423C10'),
    'lipsync': ('engine+0x683E78', 4, 32, '0x4283A0'),
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def main():
    print('== 1. 静态：20 条命令→池 + 子系统 #1 指令 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-exe-motion-pools.py --check 通过\n' + txt)

    if not os.path.isfile(EVIDENCE):
        check(False, '%s 缺失' % EVIDENCE)
        return 1
    doc = json.load(io.open(EVIDENCE, encoding='utf-8'))
    cmds = {c['id']: c for c in doc.get('commands') or []}

    print('== 2. 命令 → 池（Start/Stop/Test 同族同池） ==')
    check(sorted(cmds) == sorted(EXPECT),
          '命令 id 集合 = %r（实际 %r）' % (sorted(EXPECT), sorted(cmds)))
    for cid, name in sorted(EXPECT.items()):
        c = cmds.get(cid) or {}
        got = c.get('pool_names') or []
        check(got == [name], 'cmd %-3d %-18s -> %s（实际 %r）'
              % (cid, c.get('name'), name, got))

    print('== 3. 池身份（容器 / 项数 / 元素大小 / tick） ==')
    pools = doc.get('pools') or {}
    for key, (base, count, size, tick) in POOL_ID.items():
        hits = [v for v in pools.values() if v.get('name') == key]
        check(len(hits) == 1, '池 %s 唯一存在' % key)
        if hits:
            v = hits[0]
            check((v.get('container'), v.get('count'), v.get('elemsize'),
                   v.get('tick')) == (base, count, size, tick),
                  '%s = %s %d×%d tick %s' % (key, base, count, size, tick))

    print('== 4. 子系统 #1：0x42D330 / 0x429950 / 0x429700 ==')
    s1 = doc.get('subsystem_1') or {}
    sites = ' '.join(x.get('instr') or '' for x in s1.get('sites') or [])
    check('call   0x429950' in sites, 'tick 调 0x429950')
    check('call   0x429700' in sites, 'tick 调 0x429700')
    check('imul   $0x51c' in sites, 'helper 用 prim_alt→sprite 的 0x51c 步长')
    check('call   0x4242e0' in sites or 'call   0x424340' in sites,
          'blit 走 0x4242E0 / 0x424340')
    check('0x437330' in sites, '最后 0x437330 刷新')
    check('prim_alt' in (s1.get('detail') or ''), 'detail 写清 prim_alt/sprite 链')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 20 条动作命令各自对应到补间池；子系统 #1 = 8 槽矩形裁剪 alpha 贴图（地址级可复算）')
    return 0


if __name__ == '__main__':
    sys.exit(main())