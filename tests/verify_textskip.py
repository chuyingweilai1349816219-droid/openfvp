#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_textskip.py -- TextSkip(127) 的输入语义全链（A1-2 结项门禁）。

被测结论（证据 `ref/exe-textskip.json`）
--------------------------------------
引擎侧：
  * handler `0x43CDD0`：arg0 = 文字窗口号 0..31（`0x43CDE0 cmp $0x1f`、`0x43CDEF`
    `mov 0x98(%edx,%ecx,4),%ecx`），arg1 = mode 0..3（`0x43CDFF`）→ `0x43CE06`
    `mov %al,0x5d7(%ecx)`（tw+0x5D7）。
  * 消费端（每窗口每帧，`0x431084..0x4310AC`）：`test $0x1,%cl` ⇒ mask |= **0x90**
    （鼠标左|RETURN）；`test $0x2,%cl` ⇒ mask |= **0x60**（鼠标右|ESC）；
    `0x4310A4 test %edx,0x43c(%ecx)`（按下边沿）命中 ⇒ `0x4310AC movb $1,0x5d8`（跳过闩锁）。
  * 闩锁消费：`0x4335BE cmpb $0,0x5d8`（打字机路径 → 整行直接全显）。

脚本侧（iroseka 共 4 个 `syscall 127`）：
  `0x39FE5 (0,3)`（文字窗初始化）、`0x5BB0F (0,0)`（主循环，g159 为真时一次性）、
  `0x7100C` / `0x710FF`（`garr1345[arg1]`, 0）。

g159（跳过请求）：`0x3AFE7` 置真（对话等待循环的滚轮向下分支）、`0x5BB13` 清零；
`0x3A764` 的 setter 无调用点（死代码）。

可复算
------
python tests/verify_textskip.py

门禁内容
--------
1. `scripts/extract-textskip.py --check` 把 13 条 exe 指令 + 4 个脚本调用点重新对上；
2. 运行期：headless 3M 步、只给位 2 的点击、密集注入负滚轮
   （`--wheel-burst 1500000:-120:2:150000`）⇒ `0x3AFE7`/`0x5BB0F`/`0x5BB13` 都 >0
   （滚轮向下 → g159 → TextSkip(0,0) → 清标志 这条链真的走通）；
3. 对照：不注入滚轮时 `0x3AFE7`/`0x5BB0F` 都是 0（g159 永远不为真）。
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
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-textskip.py')
HITS = os.path.join(ROOT, 'scripts', 'pctrace-hits.py')
OUT = os.path.join(ROOT, 'out', 'textskip')
STEPS = 3000000

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def run(tag, wheel):
    game = find_game_dir()
    env = dict(os.environ)
    env['FVP_CURSOR'] = '1600,530'
    trace = os.path.join(OUT, 'pc-%s.txt' % tag)
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'),
           '--steps', str(STEPS), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--click-mask', '0x04', '--key-mask', '2',
           '--pause-every', '10000', '--pause-len', '6000', '--quiet',
           '--pctrace', trace]
    if wheel:
        cmd += ['--wheel-burst', wheel]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=900, env=env)
    return r, trace


def counts(trace, pcs):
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
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0
    if not os.path.isdir(OUT):
        os.makedirs(OUT)

    print('== 1. 静态：handler / consumer / 4 个脚本调用点可复算 ==')
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-textskip.py --check 通过\n' + txt)

    print('== 2. 运行期：滚轮向下 → g159 → TextSkip(0,0) → 清标志 ==')
    r1, t1 = run('wheel', '1500000:-120:2:150000')
    check(r1.returncode == 0, '负滚轮跑 exit 0（实际 %d）' % r1.returncode)
    c1 = counts(t1, ['0x39fe5', '0x5bb02', '0x3afe7', '0x5bb0f', '0x5bb13'])
    print('       ' + ' '.join('%s=%d' % (k, v) for k, v in sorted(c1.items())))
    check(c1['0x39fe5'] > 0,
          'TextSkip(0,3) 在文字窗初始化里被执行（0x39FE5=%d）' % c1['0x39fe5'])
    check(c1['0x3afe7'] > 0,
          '滚轮向下把 g159 置真（0x3AFE7=%d）' % c1['0x3afe7'])
    check(c1['0x5bb0f'] > 0,
          '主循环发出 TextSkip(0,0)（0x5BB0F=%d）' % c1['0x5bb0f'])
    check(c1['0x5bb13'] > 0,
          '随后清 g159（0x5BB13=%d）' % c1['0x5bb13'])
    check(c1['0x3afe7'] == c1['0x5bb0f'] == c1['0x5bb13'],
          '置真/发跳过/清标志 三者次数相同（%d/%d/%d）'
          % (c1['0x3afe7'], c1['0x5bb0f'], c1['0x5bb13']))

    print('== 3. 对照：不注入滚轮时 g159 永远不为真 ==')
    r2, t2 = run('nowheel', None)
    c2 = counts(t2, ['0x3afe7', '0x5bb0f', '0x5bb13'])
    print('       ' + ' '.join('%s=%d' % (k, v) for k, v in sorted(c2.items())))
    check(c2['0x3afe7'] == 0 and c2['0x5bb0f'] == 0 and c2['0x5bb13'] == 0,
          '无滚轮时三条都是 0（实际 %r）' % (c2,))

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: TextSkip(127) 全链可复算：mode→掩码(0x90/0x60)→按下边沿→tw+0x5D8；'
          '脚本 4 个调用点；运行期"滚轮向下 → g159 → TextSkip(0,0)"走通')
    return 0


if __name__ == '__main__':
    sys.exit(main())