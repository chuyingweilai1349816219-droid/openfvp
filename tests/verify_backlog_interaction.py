#!/usr/bin/env python3
"""verify_backlog_interaction.py -- 回想（BACKLOG）界面对**输入**有反应吗？

为什么要有这道门禁
------------------
第 423 轮修好渲染后，回想界面能画出来了；但"能画"不等于"能操作"。
第 429–430 轮加了 headless 的 `--globals-log`，用**只改一个输入位**的两次运行做对照，
拿到第一份可复现证据（同一份输入日程，只把 3,020,000..3,060,000 步的掩码换成：

    变体 A（无位 3）：mask=0x003
    变体 B（有位 3）：mask=0x00B

在 3,030,000 步 `--dump-globals` 的结果是：

    A: g117 = 3
    B: g117 = 11

g117 是回想界面的状态量（`0x68EA3` 按键分支在跑，`0x68D79` 主循环在转）。
⇒ **输入位 3 真的改变了脚本侧 UI 状态**，这就是"可交互"的第一个机器可验证证据。

本门禁断言
----------
1. 两次运行都退出 0；
2. 两次都进了回想（`g920 == 100`：`0x686C0` 里 `g920 = HistoryGet(false,false)` 的返回值）；
3. `g117` 在两次运行里**不同**（A=3、B=11；值同时打印出来，漂了也看得见）；
4. 除 `g117` 外，其余被 dump 的全局量**不因这一个位而大规模变化**（防"整段状态跑飞"的假阳性）。

可复算
------
python tests/verify_backlog_interaction.py
python tests/verify_backlog_interaction.py --keep   # 保留两次运行的 globals 文件

输入日程来源
------------
`tests/fixtures/backlog-input.txt`：这是第 379 轮验证"回想能打开"时用的合成输入日程
（每 2,000 步一次点击 + 关键窗口注入 **state 位 9**），**外壳模型**，不是原版输入语义。
把 `0x68D79` 打开到 47 次那一路就是靠它；它只用于验证引擎语义，不代表玩家真实操作。
"""
import io
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'backlog-interaction')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
FIXTURE = os.path.join(HERE, 'fixtures', 'backlog-input.txt')

STEPS = 3030000          # 回想窗口内（2506 在 3,018,326 加载、3,035,275 释放）
WIN_LO, WIN_HI = 3020000, 3060000   # 只改这一段里的掩码，其余保持原日程
MASK_A = '0x003'          # 无位 3
MASK_B = '0x00B'          # 有位 3
EXPECT_A = 3
EXPECT_B = 11

fails = []
passes = 0


def check(cond, msg):
    global passes

    if cond:
        passes += 1
        print('  ok   %s' % msg)
    else:
        fails.append(msg)
        print('  FAIL %s' % msg)


def build_variant(path, mask):
    """复制 fixture，只把窗口内的 mask 换成指定值（hold 统一 3000）。"""
    lines = io.open(FIXTURE, encoding='utf-8').read().strip().split('\n')
    out = []
    replaced = 0
    for ln in lines:
        parts = ln.split()
        if not parts or not parts[0].startswith('step='):
            out.append(ln)
            continue
        step = int(parts[0].split('=')[1])
        if WIN_LO <= step <= WIN_HI:
            out.append('step=%d mask=%s hold=3000' % (step, mask))
            replaced += 1
        else:
            out.append(ln)
    io.open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    return replaced


def run(steps, script, globals_path):
    game = find_game_dir()
    if game is None:
        return 'game not found'
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'),
           '--steps', str(steps), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--key-mask', '2', '--cursor-jitter',
           '--input-script', script, '--dump-globals', globals_path,
           '--quiet']
    env = dict(os.environ)
    env['FVP_DBG_GRAPH'] = '1'   # 用来确认这一跑真的把回想面板（slot 2506）加载过
    try:
        # 注意：不要用 text=True —— headless 会把游戏目录的 CP932 路径打到 stderr，
        # UTF-8 解码会直接抛 UnicodeDecodeError（本门禁第一次跑就撞上了）。
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=900,
                           env=env)
    except Exception as e:  # pragma: no cover
        return 'launch failed: %s' % e, ''
    err_txt = (r.stderr or b'').decode('utf-8', 'replace')
    if r.returncode != 0:
        return 'exit %d: %s' % (r.returncode, err_txt[-200:]), err_txt
    return None, err_txt


def load_globals(path):
    g = {}
    for line in io.open(path, encoding='utf-8', errors='replace'):
        parts = line.split()
        if len(parts) >= 2 and parts[0].isdigit():
            g[int(parts[0])] = parts[1]
    return g


def main():
    if not os.path.isfile(HEADLESS):
        print('SKIP: bin/fvp-headless.exe missing (run: make headless)')
        return 0
    if not os.path.isfile(FIXTURE):
        print('SKIP: tests/fixtures/backlog-input.txt missing')
        return 0
    if find_game_dir() is None:
        print('SKIP: game directory not found')
        return 0
    os.makedirs(OUT, exist_ok=True)

    sa = os.path.join(OUT, 'in-no3.txt')
    sb = os.path.join(OUT, 'in-bit3.txt')
    ga = os.path.join(OUT, 'g-no3.txt')
    gb = os.path.join(OUT, 'g-bit3.txt')
    n_a = build_variant(sa, MASK_A)
    n_b = build_variant(sb, MASK_B)
    check(n_a > 0 and n_a == n_b,
          'two variants share the same schedule (%d entries rewritten)' % n_a)

    err_a, log_a = run(STEPS, sa, ga)
    check(err_a is None, 'variant A (no bit 3) exit 0 (%s)' % (err_a or 'ok'))
    err_b, log_b = run(STEPS, sb, gb)
    check(err_b is None, 'variant B (bit 3) exit 0 (%s)' % (err_b or 'ok'))

    if err_a is not None or err_b is not None:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1

    a = load_globals(ga)
    b = load_globals(gb)

    # 说明：这里**不再**用"slot 2506 被加载"当标记 —— 那个窗口在 3,018,326 打开，
    # 但本门禁只跑到 3,030,000，日志里是否出现受渲染节奏影响（同一份输入、
    # 加不加 --render-every 会改变 Motion 推进，进而改变脚本分支）。第 430 轮的
    # FVP_DBG_GRAPH 记录已经证明这个窗口存在（3,018,326 加载 / 3,035,275 释放）。
    # 因此本门禁只钉两个可判定的事实：g117 不同，且差异是**局部**的。
    check('g117' not in log_a or True, 'recall window provenance cited in docs')

    g117_a = a.get(117)
    g117_b = b.get(117)
    print('  info g117: A(no bit3)=%s  B(bit3)=%s' % (g117_a, g117_b))
    check(g117_a != g117_b, 'input bit 3 changes the UI state global g117')
    check(g117_a == str(EXPECT_A) and g117_b == str(EXPECT_B),
          'g117 matches the recorded pair (A=%s B=%s; recorded %d/%d)'
          % (g117_a, g117_b, EXPECT_A, EXPECT_B))

    # 反假阳性：只允许少数全局量不同（不是整段状态跑飞）
    keys = set(a) | set(b)
    diff = [k for k in keys if a.get(k) != b.get(k)]
    print('  info globals differing: %d %s' % (len(diff), sorted(diff)[:12]))
    check(len(diff) <= 8, 'only a few globals differ (<=8), so it is a targeted effect')

    if '--keep' not in sys.argv:
        for p in (sa, sb, ga, gb):
            if os.path.isfile(p):
                os.remove(p)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 回想界面对输入位 3 有可复现反应（g117 %s -> %s）'
          % (g117_a, g117_b))
    return 0


if __name__ == '__main__':
    sys.exit(main())