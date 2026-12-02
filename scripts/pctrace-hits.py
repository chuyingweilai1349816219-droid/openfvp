#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pctrace-hits.py —— 统计 `--pctrace` 里若干地址/区间的执行次数。

为什么需要它：`--pctrace` 写的是**每一条执行过的 pc**（一行一个十六进制数），
一次 30 万步的跑动就是 30 万行。诊断「某个分支到底有没有走到」「某条等待环
空转了多少次」时，反复现写脚本既慢又容易写错口径（例如把 `0x5948A` 写成
`0x5948A` 的相邻指令）。本脚本把这件事固定下来：

  python scripts/pctrace-hits.py <trace> 0x5948A 0x59492 0x59000..0x59100

输出每个目标的执行次数；`..` 形式的区间输出区间内**不同 pc 数 + 总次数**。
退出码恒 0（它是诊断工具，不是门禁），但 `--check` 模式下可要求给定地址
全部 > 0，否则退出码 1（方便放进回归脚本）。

用法：
  python scripts/pctrace-hits.py out/t.txt 0x5948A 0x42E9C
  python scripts/pctrace-hits.py out/t.txt 0x5947D..0x594A0 --top 5
  python scripts/pctrace-hits.py out/t.txt --require 0x5948A < out/t.txt
"""
import argparse
import io
import sys


def parse_target(text):
    """'0x5948A' -> 单点；'0x5947D..0x594A0' -> 区间。返回 (lo, hi)。"""
    text = text.strip()
    if '..' in text:
        lo, hi = text.split('..', 1)
        return int(lo, 16), int(hi, 16)
    v = int(text, 16)
    return v, v


def main(argv=None):
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument('trace', nargs='?', help='pctrace 文件；省略时读 stdin')
    ap.add_argument('targets', nargs='*', help='0xADDR 或 0xLO..0xHI')
    ap.add_argument('--top', type=int, default=0,
                    help='区间目标额外打印命中次数最多的前 N 个 pc')
    ap.add_argument('--require', action='append', default=[],
                    help='要求该地址执行次数 > 0，否则退出码 1')
    a = ap.parse_args(argv)

    if a.trace is None:
        data = sys.stdin.buffer
    else:
        data = io.open(a.trace, 'rb')

    ranges = [parse_target(t) for t in a.targets]
    req = [int(t, 16) for t in a.require]
    counts = {}
    per_range = [dict() for _ in ranges]
    req_counts = {r: 0 for r in req}
    total = 0
    for line in data:
        line = line.strip()
        if not line:
            continue
        try:
            pc = int(line, 16)
        except ValueError:
            continue
        total += 1
        if pc in counts:
            counts[pc] += 1
        else:
            counts[pc] = 1
        for i, (lo, hi) in enumerate(ranges):
            if lo <= pc <= hi:
                per_range[i][pc] = per_range[i].get(pc, 0) + 1
        if pc in req_counts:
            req_counts[pc] += 1
    if a.trace is not None:
        data.close()

    print('trace steps: %d' % total)
    for (lo, hi), d in zip(ranges, per_range):
        if lo == hi:
            n = d.get(lo, 0)
            print('0x%05X  %d' % (lo, n))
        else:
            print('0x%05X..0x%05X  distinct=%d  hits=%d'
                  % (lo, hi, len(d), sum(d.values())))
            if a.top > 0:
                for pc, n in sorted(d.items(), key=lambda kv: -kv[1])[:a.top]:
                    print('   0x%05X  %d' % (pc, n))

    bad = 0
    for r in req:
        n = req_counts[r]
        flag = 'ok' if n > 0 else 'MISSING'
        if n == 0:
            bad += 1
        print('require 0x%05X  %-7s %d' % (r, flag, n))
    if bad:
        print('FAIL: %d 个要求地址没有执行' % bad)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())