#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`TextSize(126)` 字段落点与笔位前进的门禁（A 类）。

`scripts/extract-exe-text-size.py` 把 handler `0x43CD60`、setter
`0x424820/0x424870`、TextBuff 默认值 `0x430F6E/0x430F75` 与笔位前进
`0x433029..0x433048` 抄成 `ref/exe-text-size.json`。本门禁断言：

  1. 重新提取 == 基线（逐字节）；
  2. 参数与字段：arg2（12..64）→ `0x424820` → `tw+0x592`（宽）；
     arg3（8..32）→ `0x424870` → `tw+0x594`（高）；
  3. 默认值 16 / 12（TextBuff 初始化）；
  4. **笔位按字形度量前进**（`pen += (edi - 项)/2`），不用 0x592 当固定步进；
  5. C 侧交叉核对：`size[0]=w`、`size[1]=h` 的映射与"自然 advance"实现。

缺 `work/iroseka_HD.asm` 时 SKIP 并返回 0。

用法：python tests/verify_exe_text_size.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
PY = sys.executable
EXTRACT = os.path.join(FVP, 'scripts', 'extract-exe-text-size.py')
REF = os.path.join(FVP, 'ref', 'exe-text-size.json')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def read(path):
    return io.open(path, encoding='utf-8').read()


def main():
    asm = os.path.join(FVP, 'work', 'iroseka_HD.asm')
    if not os.path.isfile(asm):
        print('SKIP: 缺原版程序清单 %s（work/ 不入库）' % asm)
        return 0
    if not os.path.isfile(REF):
        print('FAIL: 缺基线 %s' % REF)
        return 1

    print('== 1. 重新提取并与基线逐字节比对 ==')
    proc = subprocess.run([PY, '-X', 'utf8', EXTRACT, '--check'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=600)
    print(proc.stdout.decode('utf-8', 'replace').rstrip())
    check(proc.returncode == 0,
          'extract-exe-text-size.py --check 退出码 0（实际 %d）'
          % proc.returncode)

    ref = json.loads(read(REF))
    print('== 2. 参数与字段 ==')
    check(ref.get('func') == '0x43cd60', 'handler 0x43cd60')
    args = ref.get('args') or {}
    check('0x592' in (args.get('w') or ''), 'arg2（宽）→ tw+0x592')
    check('0x594' in (args.get('h') or ''), 'arg3（高）→ tw+0x594')
    check('12..64' in (args.get('w') or ''), '宽的合法区间 12..64')
    check('8..32' in (args.get('h') or ''), '高的合法区间 8..32')
    setters = ref.get('setters') or {}
    check('0x424820' in setters and '0x592' in setters['0x424820'],
          'setter 0x424820 写 0x592')
    check('0x424870' in setters and '0x594' in setters['0x424870'],
          'setter 0x424870 写 0x594')

    print('== 3. 默认值与笔位前进 ==')
    d = ref.get('defaults') or {}
    check(d.get('0x592') == 16 and d.get('0x594') == 12,
          'TextBuff 默认 16x12')
    pa = ref.get('pen_advance') or {}
    check(pa.get('site') == '0x433029..0x433048', '笔位前进 0x433029..0x433048')
    check('edi' in (pa.get('formula') or ''), '公式用字形度量 edi')
    check('没有' in (pa.get('note') or '') and '0x592' in (pa.get('note') or ''),
          '明确写明"没有用 0x592 当固定步进"')
    check('自然 advance' in (ref.get('conclusion') or '')
          or '没有 exe 依据' in (ref.get('conclusion') or ''),
          '结论写明自然 advance 才对')

    print('== 4. C 侧交叉核对 ==')
    gfx = read(os.path.join(FVP, 'src', 'gfx.c'))
    check('g->tw[layer].size[0] = w;' in gfx, 'C 侧 size[0] = w')
    check('g->tw[layer].size[1] = h;' in gfx, 'C 侧 size[1] = h')
    check('FVP_TEXT_ADV' not in gfx,
          'C 侧没有"固定格宽步进"的实验代码（上一轮已撤回）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: TextSize 的宽/高落点与"笔位按字形度量前进"和 exe 一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())