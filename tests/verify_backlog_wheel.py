#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_backlog_wheel.py -- 回想（BACKLOG）滚轮差分（A2-2 结项门禁）。

被测结论（证据 `ref/script-backlog-wheel.json`）
------------------------------------------------
回想主循环 `0x68D79` 每帧调执行器 `0x692E3` 两次：

  * `0x68DF2 pushfalse / 0x68DF3 call 0x692E3` —— 按键处理（返回 9999 = 关界面）
  * `0x68E71 pushtrue / 0x68E72 call 0x692E3` —— **滚轮累加**：
    `0x692EF pushglobal g930` / `0x692F2 syscall 36`（InputGetWheel）/
    `0x692F6 add` / `0x692F7 popglobal g930`

滚轮差分：**每格 120**（`0x6934C sub 120` 向上、`0x693AC add 120` 向下），
`g930 > 0` ⇒ `g921 += 1`（更早的台词，`0x6933A`）；`g930 < 0` ⇒ `g921 -= 1`（`0x6939A`）；
两次都 `call 0x6977B`（重排 5 行）+ `call 0x69CDC(2)`；g921 是 5 行窗口的首行索引，
`g920` 是历史条数 ⇒ `g921 ∈ [0, g920-5]`。向下到底两次（`g931`/`g932`）→ 关界面（9999）。

运行期实测（headless + `--wheel-at`）：
| 注入 | g921 |
|---|---:|
| 无 | 95 |
| -120 | 94 |
| -240 | 93 |
| -480 | 91 |
| -120 再 +120 | 95 |
| -120 再 +240 | 95（上界 100-5） |

本门禁钉三件事
--------------
1. 静态：`scripts/extract-backlog-wheel.py --check` 把每条地址/指令重新对上；
2. 运行期量级：无注入 95、-240 93、-120 再 +120 回到 95；
3. 运行期路径：pctrace 里 `0x692F2`（读滚轮）> 0、`0x6939A`（g921-=1）== 2、
   `0x6933A`（g921+=1）== 0、主循环 `0x68E14` > 100 圈、没有 `0x68E43`（关界面）。

可复算
------
python tests/verify_backlog_wheel.py
"""
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

PY = sys.executable
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-backlog-wheel.py')
HITS = os.path.join(ROOT, 'scripts', 'pctrace-hits.py')
FIXTURE = os.path.join(HERE, 'fixtures', 'backlog-input.txt')
OUT = os.path.join(ROOT, 'out', 'backlog-wheel')
STEPS = 3600000
# 回想入口（第 476 轮 pctrace 实测）：0x3AF81 3,042,013 → 0x68D79 3,050,873
SCRATCH = os.path.join(OUT, 'in9pure.txt')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def build_script():
    """把 fixture 里 3.0M 之后的掩码换成"只有位 9"，避免同一帧的 CONFIRM 把行点掉。"""
    lines = []
    with io.open(FIXTURE, encoding='utf-8') as f:
        for ln in f:
            ln = ln.rstrip('\n')
            if not ln.startswith('step='):
                continue
            parts = dict(p.split('=') for p in ln.split())
            step = int(parts['step'])
            if step >= 3000000:
                lines.append('step=%d mask=0x200 hold=1000' % step)
            else:
                lines.append(ln)
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    with io.open(SCRATCH, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    return len(lines)


def run(tag, wheel):
    game = find_game_dir()
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    globals_path = os.path.join(OUT, 'g-%s.txt' % tag)
    trace = os.path.join(OUT, 'pc-%s.txt' % tag)
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--key-mask', '2', '--quiet',
           '--input-script', SCRATCH, '--dump-globals', globals_path]
    if trace is not None:
        cmd += ['--pctrace', trace]
    for item in wheel:
        cmd += ['--wheel-at', item]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=900, env=env)
    g = {}
    if os.path.isfile(globals_path):
        with io.open(globals_path, encoding='utf-8', errors='replace') as f:
            for ln in f:
                p = ln.split()
                if len(p) == 2:
                    g[p[0]] = p[1]
    return r, g, trace


def trace_counts(trace, pcs):
    r = subprocess.run([PY, '-X', 'utf8', HITS, trace] + pcs,
                       cwd=ROOT, capture_output=True, timeout=600)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    out = {}
    for pc in pcs:
        m = re.search(r'^%s\s+(\d+)\r?$' % re.escape(pc), txt, re.M | re.IGNORECASE)
        out[pc] = int(m.group(1)) if m else -1
    return out


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None or not os.path.isfile(FIXTURE):
        print('SKIP: game or fixture missing')
        return 0

    print('== 1. 静态：回想滚轮差分的每条地址/指令可复算 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-backlog-wheel.py --check 通过\n' + txt)

    n = build_script()
    check(n > 2000, '输入脚本重写（%d 条，3.0M 起只给位 9）' % n)

    print('== 2. 运行期量级：g921 随滚轮格数走（每格 120） ==')
    r0, g0, _ = run('none', [])
    check(r0.returncode == 0, '无注入跑 exit 0（实际 %d）' % r0.returncode)
    check(g0.get('921') == '95',
          '无注入 g921=95（实际 %r；g920=100、5 行窗口 ⇒ 上界 95）' % g0.get('921'))
    r1, g1, t1 = run('down240', ['3200000:-240'])
    check(g1.get('921') == '93',
          '-240（两格）⇒ g921=93（实际 %r）' % g1.get('921'))
    r2, g2, _ = run('down120up120', ['3200000:-120', '3250000:120'])
    check(g2.get('921') == '95',
          '-120 再 +120 ⇒ 回到 95（实际 %r）' % g2.get('921'))

    print('== 3. 运行期路径：pctrace 里真的走滚轮分支 ==')
    pcs = ['0x68e14', '0x692f2', '0x692f7', '0x6933a', '0x6939a', '0x68e43']
    c = trace_counts(t1, pcs)
    print('       ' + ' '.join('%s=%d' % (k, v) for k, v in sorted(c.items())))
    check(c['0x692f2'] > 100,
          'InputGetWheel 每帧被读（0x692F2=%d）' % c['0x692f2'])
    check(c['0x692f7'] > 100,
          'g930 真的在累加（0x692F7=%d）' % c['0x692f7'])
    check(c['0x68e14'] > 100,
          '回想主循环转了 >100 圈（实际 %d）' % c['0x68e14'])
    check(c['0x6939a'] == 2,
          '-240 让 g921-=1 恰好走 2 次（实际 %d）' % c['0x6939a'])
    check(c['0x6933a'] == 0,
          '没有向上翻（g921+=1 走 0 次，实际 %d）' % c['0x6933a'])
    check(c['0x68e43'] == 0,
          '界面没被关掉（0x68E43 关界面路径 0 次）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 回想滚轮 = g930 累加 InputGetWheel、每格 120、g921 首行索引 ±1；'
          '运行期 95/93/95 与 pctrace 分支全部对上')
    return 0


if __name__ == '__main__':
    sys.exit(main())