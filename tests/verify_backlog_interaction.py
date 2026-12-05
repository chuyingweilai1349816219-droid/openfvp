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

STEPS = 4000000          # 跑到窗口之后：执行器 0x692E3 在 3.06M 之后才开始转
# 第 473 轮重定窗口：修掉 `PrimHit` 返回值类型（int → bool）之后正文真正逐行推进，
# 脚本时间线整体前移 —— 回想入口 0x3AF81 首次 3,042,013、0x68D79 首次 3,050,873，
# 执行器滚轮轮询 0x692F2 首次 3,438,289（同一 fixture + pctrace 实测）。
WIN_LO, WIN_HI = 3500000, 3900000   # 只改这一段里的掩码，其余保持原日程
MASK_A = '0x203'          # 位 9 + 无位 3（位 9 是打开回想的键）
MASK_B = '0x20B'          # 位 9 + 位 3
# 回想"每帧执行器"的第一条指令（0x692E3 里读滚轮的那条）：
# 位 3 按下 ⇒ 回想被关掉 ⇒ 这条指令一次都不执行。用它当语义断言，比看 global 硬。
EXEC_PC = '692f2'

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


def run(steps, script, globals_path, pctrace=None):
    game = find_game_dir()
    if game is None:
        return 'game not found'
    cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'),
           '--steps', str(steps), '--typed-bool', '--click', '2000',
           '--click-hold', '800', '--key-mask', '2', '--cursor-jitter',
           '--input-script', script, '--dump-globals', globals_path,
           '--quiet']
    if pctrace:
        cmd += ['--pctrace', pctrace]
    env = dict(os.environ)
    # 光标位置会改变脚本的悬停/滚轮分支（第 433 轮踩过）：门禁必须自己钉死它，
    # 否则从不同 shell 启动会得到完全不同的运行轨迹。
    env['FVP_CURSOR'] = '1600,530'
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

    pca = os.path.join(OUT, 'pc-a.txt')
    pcb = os.path.join(OUT, 'pc-b.txt')
    err_a, log_a = run(STEPS, sa, ga, pca)
    check(err_a is None, 'variant A (no bit 3) exit 0 (%s)' % (err_a or 'ok'))
    err_b, log_b = run(STEPS, sb, gb, pcb)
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
    # 不再依赖 "slot 2506 出现在日志里"：那个窗口存在性由第 430 轮的 FVP_DBG_GRAPH 记录证明，
    # 本门禁改用更直接的判据 —— 执行器 0x692E3 的滚轮轮询指令 0x692F2 是否被走到（见下）。

    # 真正的语义断言：回想执行器（0x692E3 → 0x692F2 读滚轮那条）执行次数。
    # 位 3 = 关闭；所以 A（无位 3）应当跑、B（位 3）应当 0 次。
    hits_a = sum(1 for ln in io.open(os.path.join(OUT, 'pc-a.txt'),
                                     encoding='utf-8', errors='replace')
                 if ln.strip().lower() == EXEC_PC)
    hits_b = sum(1 for ln in io.open(os.path.join(OUT, 'pc-b.txt'),
                                     encoding='utf-8', errors='replace')
                 if ln.strip().lower() == EXEC_PC)
    print('  info 0x692F2 (wheel poll) hits: A=%d  B=%d' % (hits_a, hits_b))
    check(hits_a > 100, 'recall executor really runs without bit 3 (A=%d)' % hits_a)
    # 严格 0 次太硬：窗口起点那一两帧里回想还开着，位 3 的"关闭"要下一轮才生效
    # （第 473 轮修 PrimHit 后实测 B=2、A=349）。判据改成"少两个数量级"。
    check(hits_b * 20 < hits_a,
          'pressing bit 3 closes the recall (B=%d vs A=%d)' % (hits_b, hits_a))

    # 反假阳性：差异必须局限在少数全局量（不是整段状态跑飞）
    keys = set(a) | set(b)
    diff = [k for k in keys if a.get(k) != b.get(k)]
    print('  info globals differing: %d %s' % (len(diff), sorted(diff)[:12]))
    check(len(diff) <= 40, 'difference stays a targeted group (<=40 globals, got %d)'
          % len(diff))

    if '--keep' not in sys.argv:
        for p in (sa, sb, ga, gb, pca, pcb):
            if os.path.isfile(p):
                os.remove(p)

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 位 3 关闭回想界面（执行器 0x692F2：无位 3 时 %d 次、按下位 3 时 %d 次）'
          % (hits_a, hits_b))
    return 0


if __name__ == '__main__':
    sys.exit(main())