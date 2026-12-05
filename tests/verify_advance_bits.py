#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_advance_bits.py -- 正文推进到底读哪些输入位（A1 结项门禁）。

被测结论（证据文件 `ref/script-advance-bits.json`）
--------------------------------------------------
每行台词之后脚本都会调 `0x3B216`（4 条 thunk）→ `0x3AB0D`（677 条，20 局部）等一次输入。
`0x3AB0D` 里能让它 `ret` 的输入只有：

  * 推进：`0x3AFAC..0x3AFD5` —— `InputGetDown` 的**位 2（CONFIRM）| 位 8（SPACE）|
    位 10（DOWN）**按下沿，或 `InputGetWheel() < 0`；并且 `g34 != true`、光标不在
    prim 52 上（`PrimHit(52)`）；光标在 prim 64 上时不走这条判定。
    落地：`0x3AFFB g120` 为真 → `0x3B011 g123==false` → `0x3B01B jmp 0x3B16D` 返回。
  * 提前返回：`0x3ADEE` `InputGetDown & 位 1`（CTRL）按下沿，且 `g120 != false` →
    `0x3AE15 call 0x3D55C`（快捷栏高亮切换）→ `0x3B16D` 返回。
  * 打开脚本菜单：`0x3AF6B` 位 9（UP）按下沿或滚轮向上 → `0x3AF81 call 0x3CD9C`。

`test(a,b)` = `(a & (1 << b)) != 0`（exe handler `0x444e40`）⇒ `pushint8 N` 的 N 是位号。

本门禁钉四件事
--------------
1. 静态：`scripts/extract-advance-bits.py --check` 能把上面每条地址/指令重新对上；
2. 运行期正例：轮播 `0x0D,0x0B,0x0F,0x104` + `--key-mask 2` 的同一时序下正文 ≥ 20 行，
   且 `--text-out-steps` **单独使用**也带步号（第 473 轮修掉的 sink bug）；
3. 运行期反例：把位 2 从整串掩码里去掉 ⇒ **0 行**（进不了正文）；
4. 主路径证明：只给位 2（`0x04`）单键也能推进全书，pctrace 里 `0x3AFAC`/`0x3B01B`
   有执行、CTRL 旁路 `0x3AE15` 执行 0 次。
   （修 `PrimHit` 返回值类型之前，`0x3AFAC` 执行 0 次、单键只到首行 —— 这条 bug 已修。）

可复算
------
python tests/verify_advance_bits.py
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
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-advance-bits.py')
HITS = os.path.join(ROOT, 'scripts', 'pctrace-hits.py')
OUTDIR = os.path.join(ROOT, 'out', 'adv')
STEPS = 3000000

# 第 473 轮实测（PrimHit 返回值类型修好之后）：基线 117 行；去掉位 2 之后 0 行；
# 只给位 2（CONFIRM）单键就能推进全书 118 行。
ROT_BASE = '0x0D,0x0B,0x0F,0x104'
ROT_NO_BIT2 = '0x09,0x0B,0x0B,0x100'
SINGLE_BIT2 = '0x04'

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def run_headless(masks, out_name, trace_name=None):
    game = find_game_dir()
    out = os.path.join(OUTDIR, out_name)
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool',
           '--click', '2000', '--click-hold', '800',
           '--click-masks', masks, '--key-mask', '2',
           '--pause-every', '10000', '--pause-len', '6000',
           '--quiet', '--text-out-steps', out]
    if trace_name is not None:
        cmd += ['--pctrace', os.path.join(OUTDIR, trace_name)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=900, env=env)
    lines = []
    if os.path.isfile(out):
        with io.open(out, encoding='utf-8', errors='replace') as f:
            lines = [ln.rstrip('\n') for ln in f]
    return r, lines


def pctrace_counts(trace_name, pcs):
    trace = os.path.join(OUTDIR, trace_name)
    if not os.path.isfile(trace):
        return None
    r = subprocess.run([PY, '-X', 'utf8', HITS, trace] + pcs,
                       cwd=ROOT, capture_output=True, timeout=600)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    counts = {}
    for pc in pcs:
        m = re.search(r'^%s\s+(\d+)\r?$' % re.escape(pc), txt, re.M)
        counts[pc] = int(m.group(1)) if m else -1
    return counts


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0
    if not os.path.isdir(OUTDIR):
        os.makedirs(OUTDIR)

    print('== 1. 静态：0x3AB0D 推进门控的每条地址/指令可复算 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'],
                       cwd=ROOT, capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-advance-bits.py --check 通过\n' + txt)
    check('位 2/8/10' in txt or 'ok:' in txt, '输出里确认了推进位集合')

    print('== 2. 运行期正例：轮播输入把正文推起来（≥20 行，且每行带步号） ==')
    r, lines = run_headless(ROT_BASE, 'gate_base.txt')
    check(r.returncode == 0, 'headless 退出码 0（实际 %d）' % r.returncode)
    check(len(lines) >= 20, '正文行数 ≥ 20（实际 %d）' % len(lines))
    stamped = [ln for ln in lines if re.match(r'^\d+\t\[\d+\] ', ln)]
    check(len(stamped) == len(lines) and len(lines) > 0,
          '--text-out-steps 单独使用也带步号（%d/%d）'
          % (len(stamped), len(lines)))
    if stamped:
        print('       首行: %s' % stamped[0][:80])
        # 首行之后必须有更晚的步号 ⇒ 确实一行一行往后走
        steps = [int(ln.split('\t', 1)[0]) for ln in stamped]
        check(max(steps) > min(steps),
              '行步号递增（%d -> %d）' % (min(steps), max(steps)))

    print('== 3. 运行期反例：去掉位 2（CONFIRM）⇒ 一行都进不去 ==')
    r2, lines2 = run_headless(ROT_NO_BIT2, 'gate_nobit2.txt')
    check(r2.returncode == 0, 'headless 退出码 0（实际 %d）' % r2.returncode)
    check(len(lines2) == 0, '去掉位 2 之后 0 行（实际 %d）' % len(lines2))

    print('== 4. 单键就是主路径：只给位 2（CONFIRM）也能推进全书，且走 0x3AFAC 门控 ==')
    r3, lines3 = run_headless(SINGLE_BIT2, 'gate_single.txt', 'gate_single_trace.txt')
    check(r3.returncode == 0, 'headless 退出码 0（实际 %d）' % r3.returncode)
    check(len(lines3) >= 20,
          '只给位 2 也能推进 ≥20 行（实际 %d，基线 %d）' % (len(lines3), len(lines)))
    counts = pctrace_counts('gate_single_trace.txt',
                            ['0x3AFAC', '0x3B01B', '0x3B16D', '0x3AE15'])
    if counts is None:
        check(False, 'pctrace 文件存在')
    else:
        print('       pctrace: ' + ' '.join('%s=%d' % (k, v)
                                            for k, v in sorted(counts.items())))
        check(counts['0x3AFAC'] > 0,
              '推进判定 0x3AFAC 被执行（%d 次）—— PrimHit 返回布尔后才可达'
              % counts['0x3AFAC'])
        check(counts['0x3B01B'] > 0,
              '返回落地 0x3B01B 被执行（%d 次）' % counts['0x3B01B'])
        check(counts['0x3AE15'] == 0,
              'CTRL 旁路 0x3AE15 执行 0 次 ⇒ 真实点击走的是 CONFIRM 门控'
              '（实际 %d）' % counts['0x3AE15'])

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 0x3AB0D 的推进门控（位 2/8/10 + 滚轮向下）地址级可复算；'
          '位 2（CONFIRM）单键即主路径（pctrace 走 0x3AFAC → 0x3B01B），'
          'CTRL 旁路未被使用；去掉位 2 则进不了正文')
    return 0


if __name__ == '__main__':
    sys.exit(main())