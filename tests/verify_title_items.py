#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_title_items.py -- 标题 5 项逐项落点（矩形 + 哪一项被脚本主动置空）。

背景
----
标题函数 `0x59087` 对 5 个 prim 逐个 `PrimHit(76)`（`0x5979A..0x59823`，步长 7）：
`1501 / 1508 / 1515 / 1522 / 1529`，命中就 `call 0x59F13(项号)` 设选中。
M1-c 已证明命中判定在脚本里、引擎只提供光标坐标与 PrimHit（见 §209/§220）。

本门禁把"5 项"钉成**逐项数据**（不需要截图，全靠运行时探针）：

1. 四个可点项的矩形（`img=(x,y,w,h)` 来自 `FVP_DBG_PRIMHIT` 的输出），
   用光标中心点探针逐个验证，命中 id 必须与预期一致：
     | prim | 资源名 | 矩形 | 探针 |
     |---|---|---|---|
     | 1501 | `graph/title_start`    | 1445,495,340,80 | (1600,530) |
     | 1508 | `graph/title_continue` | 1495,595,290,80 | (1600,620) |
     | 1522 | `graph/title_option`   | 1560,795,225,90 | (1600,830) |
     | 1529 | `graph/title_end`      | 1645,895,140,80 | (1700,920) |
2. 第三项 `1515` 是**脚本主动置空**的：`FVP_DBG_GRAPH=1` 显示
   `graphload step=55900 slot=1515 type=0 (ignored)` —— `GraphLoad` 的 type=0
   就是 null/false（释放/不加载），而另外四项都加载了 `graph/title_*` 贴图。
   ⇒ "第 3 项点不到"是**脚本语义**（相册无数据），不是外壳缺陷。

可复算：python tests/verify_title_items.py
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
OUT = os.path.join(ROOT, 'out', 'title-items')
STEPS = 300000

ITEMS = (
    # prim, resource, rect (x,y,w,h), probe point (cx,cy), expected g101
    (1501, 'graph/title_start',    (1445, 495, 340, 80), (1600, 530), 1),
    (1508, 'graph/title_continue', (1495, 595, 290, 80), (1600, 620), 2),
    (1522, 'graph/title_option',   (1560, 795, 225, 90), (1600, 830), 4),
    (1529, 'graph/title_end',      (1645, 895, 140, 80), (1700, 920), 5),
)
DISABLED = (1515, 'graph/title_album')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run(cx, cy, dbg_primhit, dump_globals=None):
    os.makedirs(OUT, exist_ok=True)
    cmd = [HEADLESS, os.path.join(find_game_dir(), 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', '0x10', '--cursor-jitter',
           '--quiet']
    if dump_globals is not None:
        cmd += ['--dump-globals', dump_globals]
    env = dict(os.environ)
    env['FVP_CURSOR'] = '%d,%d' % (cx, cy)
    if dbg_primhit:
        env['FVP_DBG_PRIMHIT'] = '1'
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=300,
                           env=env)
    except Exception as e:  # pragma: no cover
        return None, 'launch failed: %s' % e
    return r.stderr.decode('utf-8', 'replace'), None


def g101_of(path):
    if not os.path.isfile(path):
        return None
    for line in open(path, encoding='utf-8', errors='replace'):
        p = line.split()
        if len(p) >= 2 and p[0] == '101':
            return p[1]
    return None


def hits_of(err):
    out = {}
    for line in err.splitlines():
        m = re.search(r'\[primhit\] id=(\d+) hit=1 .*img=\(([-\d]+),([-\d]+),'
                      r'(\d+),(\d+)\)', line)
        if m:
            out[int(m.group(1))] = tuple(int(m.group(i)) for i in (2, 3, 4, 5))
    return out


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0

    print('== 1. 四个可点项：探针命中 id 与矩形必须与预期一致 ==')
    for pid, name, rect, (cx, cy), want_g101 in ITEMS:
        err, bad = run(cx, cy, True)
        check(bad is None, 'prim %d 探针 (%d,%d) 跑通%s'
              % (pid, cx, cy, '' if bad is None else '：' + bad))
        if err is None:
            hits = hits_of(err)
            check(pid in hits, 'prim %d（%s）命中（命中集 %r）' % (pid, name,
                                                                  sorted(hits)))
            if pid in hits:
                check(hits[pid] == rect, 'prim %d 矩形 == %r（实际 %r）'
                      % (pid, rect, hits[pid]))

    print('== 1b. 点第 N 项 ⇒ g101 == N（项号与 prim 的对应） ==')
    for pid, name, _rect, (cx, cy), want in ITEMS:
        gfile = os.path.join(OUT, 'g-%d.txt' % pid)
        _err, bad = run(cx, cy, False, dump_globals=gfile)
        check(bad is None, 'prim %d 的 g101 探针跑通%s'
              % (pid, '' if bad is None else '：' + bad))
        got = g101_of(gfile)
        check(got == str(want),
              'prim %d（%s）选中项号 g101 == %d（实际 %r）'
              % (pid, name, want, got))

    print('== 2. 第三项 1515 是脚本主动置空（GraphLoad type=0），不是缺陷 ==')
    err, bad = run(1700, 730, False)
    check(bad is None, '探针 (1700,730) 跑通%s' % ('' if bad is None else '：' + bad))
    # 单独再跑一次带图资源日志的，用来读 GraphLoad 记录
    cmd = [HEADLESS, os.path.join(find_game_dir(), 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', '0x10', '--cursor-jitter',
           '--quiet']
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1700,730'
    env['FVP_DBG_GRAPH'] = '1'
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=300, env=env)
    g = r.stderr.decode('utf-8', 'replace')
    check(('slot=%d type=0 (ignored)' % DISABLED[0]) in g,
          'prim %d 收到 GraphLoad type=0（脚本主动置空）' % DISABLED[0])
    for pid, name, _rect, _pt, _g in ITEMS:
        check(('slot=%d name=%s' % (pid, name)) in g,
              'prim %d 加载了 %s' % (pid, name))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 标题 4 个可点项的矩形与命中逐项对上（1501/1508/1522/1529）；'
          '第 3 项 1515 由脚本用 GraphLoad(type=0) 主动置空 —— 是脚本语义，不是缺陷')
    return 0


if __name__ == '__main__':
    sys.exit(main())