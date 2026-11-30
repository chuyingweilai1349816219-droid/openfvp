#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 `--pctrace` 的输出读成"脚本这次点击之后跑到哪了"。

为什么需要：快捷命令条（`fc_*`）点不动的问题，光看 syscall 日志只能知道
"点击被 InputGetDown 看到了"，不知道脚本随后执行了哪条路径。`--pctrace`
每条执行过的字节码写一行十六进制 pc，这份报告把区间内的执行**按 4 KB 页
聚合**并列出被调用最多的函数入口 —— 一眼能看出"点击后多出了哪个函数"。

用法：

    bin/fvp.exe --game <dir> --script iroseka.hcb --opening --title-menu \
        --pick 0 --auto-click 15000 --click-xy 1605,1030 \
        --run-seconds 18 --no-audio --pctrace out/qm.pctrace --log out/qm.log

    python scripts/pctrace-report.py out/qm.pctrace \
        --script "<dir>/iroseka.hcb" --from 731500 --to 760000

输出（2026-12-01 实测，五彩正文点击右下角 fc_qload 之后）：

    trace lines 731500..760000 -> 28501 executed instructions
    page histogram ...
      0x03f000   19980
      0x023000    5033
      0x04e000    2612      <- 点击后新出现：0x4EC2C 是"等 Motion 动画结束"
    top call targets ...
      0x023827    1655

`--json` 输出机器可读版本，门禁 `tests/verify_pctrace_report.py` 用它。
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))


def load_code(script):
    import fvm_ref

    data = open(script, 'rb').read()
    for enc in ('cp932', 'utf-8'):
        try:
            return fvm_ref.Code(data, enc)
        except Exception:
            continue
    return fvm_ref.Code(data, 'cp932')


def analyze(trace, code, lo, hi):
    rows = []
    with open(trace, 'r', encoding='ascii', errors='replace') as f:
        for i, line in enumerate(f, 1):
            if i < lo:
                continue
            if i > hi:
                break
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(int(line, 16))
            except ValueError:
                continue
    page = collections.Counter(pc >> 12 for pc in rows)
    calls = collections.Counter()
    for pc in rows:
        ins = code.instr.get(pc)
        if ins is not None and ins[1] == 'call':
            calls[ins[2][0]] += 1
    return {
        'lines': [lo, hi],
        'instructions': len(rows),
        'pages': [{'page': '0x%03x000' % (pg), 'count': n}
                  for pg, n in sorted(page.items(), key=lambda kv: -kv[1])],
        'calls': [{'target': '0x%06x' % (t,), 'count': n}
                  for t, n in sorted(calls.items(), key=lambda kv: -kv[1])],
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('trace')
    ap.add_argument('--script', default=None,
                    help='HCB（用来把 pc 解成指令；省略则只做页直方图）')
    ap.add_argument('--from', dest='lo', type=lambda s: int(s, 0), default=1)
    ap.add_argument('--to', dest='hi', type=lambda s: int(s, 0),
                    default=1 << 62)
    ap.add_argument('--top', type=int, default=12)
    ap.add_argument('--json', action='store_true')
    opt = ap.parse_args(argv)

    if not os.path.isfile(opt.trace):
        print('FAIL: 找不到 trace %s' % opt.trace)
        return 1
    code = None
    if opt.script:
        if not os.path.isfile(opt.script):
            print('FAIL: 找不到脚本 %s' % opt.script)
            return 1
        code = load_code(opt.script)

    if code is None:
        # 没有脚本就只能数行：仍然有用（确认 trace 长度）
        n = 0
        with open(opt.trace, 'r', encoding='ascii', errors='replace') as f:
            for i, _ in enumerate(f, 1):
                if opt.lo <= i <= opt.hi:
                    n += 1
        res = {'lines': [opt.lo, opt.hi], 'instructions': n, 'pages': [],
               'calls': []}
    else:
        res = analyze(opt.trace, code, opt.lo, opt.hi)

    if opt.json:
        print(json.dumps(res, ensure_ascii=False, indent=1, sort_keys=True))
        return 0

    print('trace lines %d..%d -> %d executed instructions'
          % (res['lines'][0], res['lines'][1], res['instructions']))
    print('\npage histogram (pc>>12):')
    for row in res['pages'][:opt.top]:
        print('  %-10s %6d' % (row['page'], row['count']))
    print('\ntop call targets:')
    for row in res['calls'][:opt.top]:
        print('  %-10s %6d' % (row['target'], row['count']))
    return 0


if __name__ == '__main__':
    sys.exit(main())