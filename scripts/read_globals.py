#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""read-globals.py -- 统一读取两个壳的 --dump-globals 文件。

为什么需要它（2026-12-05，第 472 轮）
------------------------------------
两个壳写出来的 `--dump-globals` 格式**不一样**，这个差异已经害过一次判断：

| 壳 | 每行格式 | 例子 | 代码位置 |
|---|---|---|---|
| `fvp.exe`（桌面） | `index type value`（type 0=int 1=float 2=str 3=null 4=bool） | `163 0 2000` | `src/platform/win32/main_win32.c` |
| `fvp-headless.exe` | `index value` | `163 2000` | `src/platform/portable/main_headless.c` |

我此前用「第 2 列就是值」的方式去读桌面壳的 dump，于是把 `163 0 2000` 读成 `g163=0`，
得出了"桌面壳进不了正文"的错误结论 —— 实际 `g163=2000`（已在剧情态）。

用法
----
  python scripts/read-globals.py FILE                 # 全部，打印 `idx = value`
  python scripts/read-globals.py FILE --global 163    # 只取某个
  python scripts/read-globals.py FILE --global 163 --exit-on-missing

库里其它脚本**不要**再自己 split 这些文件，用本模块：

  from read_globals import parse_globals
  gv = parse_globals('out/x.txt')      # {int(idx): int(value)}
"""
import argparse
import io
import sys


def parse_globals(path):
    """返回 {index: value}，自动识别 2 列 / 3 列两种格式。

    只收 int/float 行；字符串行（3 列且 type==2）跳过（值不是整数，统计无意义）。
    """
    out = {}
    with io.open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                idx = int(parts[0])
            except ValueError:
                continue
            if len(parts) >= 3:
                # 桌面壳：index type value
                try:
                    typ = int(parts[1])
                except ValueError:
                    continue
                if typ == 2:  # string
                    continue
                try:
                    out[idx] = int(float(parts[2]))
                except ValueError:
                    continue
            else:
                # headless：index value
                try:
                    out[idx] = int(float(parts[1]))
                except ValueError:
                    continue
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('path')
    ap.add_argument('--global', dest='gidx', type=int, default=None)
    ap.add_argument('--exit-on-missing', action='store_true')
    opt = ap.parse_args(argv)

    gv = parse_globals(opt.path)
    if opt.gidx is not None:
        if opt.gidx in gv:
            print('%d = %d' % (opt.gidx, gv[opt.gidx]))
            return 0
        print('g%d = (unset)' % opt.gidx)
        return 1 if opt.exit_on_missing else 0

    for idx in sorted(gv):
        print('%d = %d' % (idx, gv[idx]))
    return 0


if __name__ == '__main__':
    sys.exit(main())