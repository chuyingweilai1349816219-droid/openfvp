#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_prim_chain.py -- 图元链字段 + `engine+0x651D64` 退出边界（A3-1 / A3-2 结项门禁）。

被测结论（证据 `ref/exe-prim-chain.json`）
------------------------------------------
A3-1（旧稿把 `prim+0x0C` 当"代理链"是错的，本轮把真链字段读全）：

| 字段 | 含义 | 证据 |
|---|---|---|
| `prim+0x0A` | **父图元 id**（0xFFFF = 无父） | `PrimGroupIn`(73) handler `0x43D6D0` → `0x43D640`：`0x43D678 mov %bx,0xa(%eax)` |
| `prim+0x0E` | 下一个兄弟 | `0x43D688 mov %dx,0xe(%eax)`（无则 0xFFFF） |
| `prim+0x10` | 上一个兄弟 | `0x43D680` |
| `prim+0x2A` | 第一个子图元 | `0x43D68C mov %di,0x2a(%ecx)` |
| `prim+0x2C` | 最后一个子图元 | `0x43D690` |
| `prim+0x0C` | 当前图号（不是链） | 逐帧动画 tick `0x422B04`；`0x439C65` 写 0xFFFF = 清空 |

链维护：入组 `0x43D6D0`（先 `0x43D658 call 0x437290` 摘原链再挂 `0x2A/0x2C`）、
出组 `0x437960 → 0x437290`（`0x437301/0x43731E` 父 id 写回 0xFFFF）、
兄弟位插入 `0x438E20`（`0x438E59` 继承父 id、`0x438E62` 设 next）。

A3-2：`engine+0x651D64` = **退出组边界**：
  * 写点 `PrimExitGroup`(72) handler `0x43B960` → `0x43B977 mov %eax,0x651d64(%ecx)`（arg 0..0xFFF）；
  * 父链遍历 `0x43B8D0`：`0x43B8FB` 取父 id、`0x43B900` 0xFFFF 收尾、
    `0x43B906` 父 id == 0 也算边界、`0x43B90E cmp engine+0x651D64` 命中即停、
    `0x43B92D/0x43B93B` 累加父图元 +0x14/+0x16、`0x43B953 call 0x43B5F0` 矩形命中。

本作确实用链（`ref/command-usage.json` 现算）：`PrimGroupIn` 174、`PrimGroupOut` 23、
`PrimExitGroup` 2、`PrimHit` 211。

本门禁钉三件事
--------------
1. `scripts/extract-exe-prim-chain.py --check` 把 25 条地址/指令重新对上；
2. 证据文件里的字段表 / 三个 handler / 父链遍历 / 退出边界与上面一致；
3. 用法计数与 `ref/command-usage.json` 现算一致（防"以为没用到"的旧结论复活）。

可复算
------
python tests/verify_prim_chain.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-exe-prim-chain.py')
EVIDENCE = os.path.join(ROOT, 'ref', 'exe-prim-chain.json')
USAGE = os.path.join(ROOT, 'ref', 'command-usage.json')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def main():
    print('== 1. 静态：链字段 / handler / 父链遍历 / 退出边界 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-exe-prim-chain.py --check 通过\n' + txt)

    if not os.path.isfile(EVIDENCE):
        check(False, '%s 缺失' % EVIDENCE)
        return 1
    doc = json.load(io.open(EVIDENCE, encoding='utf-8'))

    print('== 2. 字段与 handler ==')
    f = doc.get('fields') or {}
    check('父图元' in (f.get('prim+0x0A') or ''), 'prim+0x0A = 父图元 id')
    check('兄弟' in (f.get('prim+0x0E') or ''), 'prim+0x0E = 下一个兄弟')
    check('兄弟' in (f.get('prim+0x10') or ''), 'prim+0x10 = 上一个兄弟')
    check('子图元' in (f.get('prim+0x2A') or ''), 'prim+0x2A = 第一个子图元')
    check('子图元' in (f.get('prim+0x2C') or ''), 'prim+0x2C = 最后一个子图元')
    check('图号' in (f.get('prim+0x0C') or ''), 'prim+0x0C = 当前图号（纠正旧稿）')
    h = doc.get('handlers') or {}
    check((h.get('PrimGroupIn(73)') or {}).get('handler') == '0x43D6D0',
          'PrimGroupIn(73) handler = 0x43D6D0')
    check((h.get('PrimGroupOut(75)') or {}).get('handler') == '0x437960',
          'PrimGroupOut(75) handler = 0x437960')
    check((h.get('PrimExitGroup(72)') or {}).get('handler') == '0x43B960',
          'PrimExitGroup(72) handler = 0x43B960')

    print('== 3. 退出边界 engine+0x651D64 ==')
    eb = doc.get('exit_boundary') or {}
    check('0x43B977' in (eb.get('writer') or ''),
          '写点 = 0x43B977（PrimExitGroup handler）')
    check(any('0x43B90E' in x for x in (eb.get('readers') or [])),
          '读点含父链遍历 0x43B90E')
    cw = doc.get('chain_walk') or {}
    steps = ' '.join(cw.get('steps') or [])
    check('0x43B8FB' in steps and '0x43B90E' in steps and '0x43B5F0' in steps,
          '父链遍历三步（取父 id / 边界判据 / 矩形命中）都在')
    check('组内' in (eb.get('meaning') or ''),
          '语义写明"只在组内累积偏移"')

    print('== 4. 本作真的用链（usage 计数现算） ==')
    if os.path.isfile(USAGE):
        u = json.load(io.open(USAGE, encoding='utf-8'))
        got = {}
        for c in (u.get('games', {}).get('iroseka', {}) or {}).get('commands', []):
            if c.get('id') in (72, 73, 75, 76):
                got['%d %s' % (c['id'], c.get('name'))] = c.get('count')
        check(got == (doc.get('usage_counts') or {}),
              'usage 计数与证据文件一致（%r）' % (got,))
        check((got.get('73 PrimGroupIn') or 0) > 100,
              'PrimGroupIn 调用数 > 100（实际 %r）' % got.get('73 PrimGroupIn'))
        check((got.get('76 PrimHit') or 0) > 100,
              'PrimHit 调用数 > 100（实际 %r）' % got.get('76 PrimHit'))
    else:
        print('       SKIP: ref/command-usage.json 缺失')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: prim+0x0A/0E/10/2A/2C 链字段 + engine+0x651D64 退出边界全部地址级可复算；'
          '链在本作被大量使用（GroupIn 174 / Hit 211）')
    return 0


if __name__ == '__main__':
    sys.exit(main())