#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 exe 里抄出**精灵/文本上屏函数 `0x42AE40` 的落点事实**（A 类）。

为什么需要它：`docs/c-gfx.md` §3.1 的三种锚点（char / bg / ui）是从参考实现
render.py 抄来的版式，其中"超尺寸图先居中：`(W-w)/2 + x`"这条**从来没有 exe
依据**。而 2400×1350 的背景 `BG063_000` 在 `prim 12 (0,236)` 下正是靠这条规则
才盖住画布，代价是顶部留下 101 px 黑边（`(1080-1350)/2+236 = 101`，见
CHANGELOG 一百四十四续）。

本轮把派发 `0x438AB0` 最终调用的上屏函数 `0x42AE40` 读出来，确认它到底怎么定位：

  * 签名（stdcall 3 参 + ecx=this，另有 1 个由调用方清理的 surface 参数）：
    `0x42AE40(this, x, y, prim, surface)`；
  * `[ebp+0x10]` = prim、`[ebp+0x14]` = surface（`0x508(%ebx)` 读的是 surface
    的内容标志，`0x7(%edi)` 读的是 prim 的 alpha）；
  * dest 左上角直接用**调用方给的 (x, y)**：`0x42AF55..0x42AF71` 只做
    "x < 0 时裁掉左边、把源矩形右移"这类**裁剪**，没有任何
    `(1920-w)/2` / `(1080-h)/2` 的居中算术；
  * 源子矩形来自 prim `0x18/0x1a`（w/h）与 `0x20/0x22`（OP）以及 surface 的
    `0x510/0x512/0x514/0x516/0x518/0x51a`（`0x6` bit0 = WH 写过、
    bit1 = OP 写过）；
  * 函数体里**没有** 1920/1080 常量（全 exe 只有 `0x2D0`=720 出现在别处）。

结论：exe 不会替"超尺寸图"居中 —— 居中是我们为了让画面满屏加的拟合规则。
在找到真正的背景落点之前，这条规则要按"未验证"对待。

用法：
    python scripts/extract-exe-sprite-blit.py            # 打印 + 写 json
    python scripts/extract-exe-sprite-blit.py --check    # 只比对（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-sprite-blit.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')

EXPECT = [
    (0x42AE4D, 'mov    0x14(%ebp),%ebx'),
    (0x42AE50, 'cmpb   $0x0,0x508(%ebx)'),
    (0x42AE61, 'mov    0x10(%ebp),%edi'),
    (0x42AE64, 'cmpb   $0x0,0x7(%edi)'),
    (0x42AEC8, 'testb  $0x1,0x6(%edi)'),
    (0x42AECE, 'movswl 0x514(%ebx),%eax'),
    (0x42AEF6, 'movswl 0x510(%ebx),%eax'),
    (0x42AF08, 'testb  $0x2,0x6(%edi)'),
    (0x42AF30, 'movswl 0x518(%ebx),%edx'),
    (0x42AF55, 'mov    0xc(%esp),%edx'),
    (0x42AF59, 'cmp    %edx,%ecx'),
    (0x42AF61, 'mov    %edx,%ebx'),
    (0x42AF96, 'mov    0x10(%esp),%edx'),
    (0x42AF9E, 'cmp    %eax,%edx'),
    (0x42AFE6, 'test   %ebx,%ebx'),
    (0x42AFEE, 'test   %edx,%edx'),
    (0x42B72E, 'pop    %edi'),
    (0x42B734, 'ret    $0x10'),
]


def load_asm(path):
    if not os.path.isfile(path):
        raise SystemExit('missing %s（work/ 不入库，先反汇编原版程序）' % path)
    ins = {}
    with io.open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            m = LINE_RE.match(line.rstrip('\n'))
            if not m:
                continue
            ins[int(m.group(1), 16)] = m.group(3).strip()
    return ins


def build(ins):
    for addr, want in EXPECT:
        got = ins.get(addr)
        if got is None:
            raise SystemExit('缺少指令 0x%x（期望 %r）' % (addr, want))
        if want not in got:
            raise SystemExit('0x%x 指令不符：期望 %r，实际 %r'
                             % (addr, want, got))
    payload = {
        'func': '0x42ae40',
        'called_from': '0x438AB0 的 type-4/type-5 分支（0x438B85 / 0x438C79）',
        'args': {
            'this': 'ecx = renderer',
            'x': '[ebp+0x8]（调用方给的绝对 x；0x42AF55 起只做裁剪）',
            'y': '[ebp+0xc]',
            'prim': '[ebp+0x10]（0x42AE61 取；0x7 = alpha，0x6 = WH/OP 写过位）',
            'surface': '[ebp+0x14]（0x42AE4D 取；0x508 = 内容标志）',
        },
        'surface_fields': {
            '0x508': '内容标志（0 则整条返回）',
            '0x510/0x512': '未写 WH 时用的宽/高',
            '0x514/0x516': '源矩形右/下（与 prim 0x1c/0x1e 相减）',
            '0x518/0x51a': '未写 OP 时的源偏移',
        },
        'prim_fields': {
            '0x06': 'bit0 = WH 写过、bit1 = OP 写过',
            '0x07': 'alpha',
            '0x18/0x1a': 'w/h',
            '0x1c/0x1e': '右/下',
            '0x20/0x22': 'OP.x/OP.y',
        },
        'placement': ('dest = (调用方 x, y)；随后只做画布裁剪 '
                      '（x<0 裁左、y<0 裁上、越界收右/下），'
                      '**没有 (W-w)/2、(H-h)/2 的居中**'),
        'no_canvas_centring': True,
        'constants_absent': ['1920/0x780', '1080/0x438'],
        'consequence': ('exe 不替超尺寸图居中；docs/c-gfx.md 3.1 的 bg 锚点'
                        '（(W-w)//2 + x）是参考实现的版式，属未验证规则。'
                        'BG063_000 2400x1350 + prim 12 y=236 在它下面会留下'
                        '顶部 101 px 黑边，见 CHANGELOG 一百四十四续。'),
        'note': '从 exe 静态分析抄出的上屏/落点事实（A 类）；'
                '由 scripts/extract-exe-sprite-blit.py 生成',
    }
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='只比对基线，不写文件')
    args = ap.parse_args()

    ins = load_asm(ASM)
    payload = build(ins)
    text = json.dumps(payload, ensure_ascii=False, indent=1) + '\n'
    if args.check:
        if not os.path.isfile(OUT_JSON):
            print('FAIL: 缺基线 %s' % OUT_JSON)
            return 1
        old = io.open(OUT_JSON, encoding='utf-8').read()
        if old != text:
            print('FAIL: 重新提取的结果与 ref/exe-sprite-blit.json 不一致')
            return 1
        print('ok   %d 条关键指令、落点字段与基线一致' % len(EXPECT))
        return 0
    with io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote %s（%d 条关键指令）' % (OUT_JSON, len(EXPECT)))
    return 0


if __name__ == '__main__':
    sys.exit(main())