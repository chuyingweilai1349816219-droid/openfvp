#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_g81.py -- `g81` 的语义与写点（A3-3 结项门禁）。

被测结论（证据 `ref/script-g81.json`）
--------------------------------------
`g81` = **系统菜单确认框打开中**的锁（防重入 + 封锁标题输入）：

- 写点只有 **2** 个：
  - `0x578D0 popglobal g81`（置真）—— 在 `0x577C8` 的 **arg1 == 3** 分支里
    （`0x578B5 pushstack 254 / 0x578B7 pushint8 3 / 0x578B9 eq / 0x578BA jmpcond 0x578E0`）；
    **前置防重入**：`0x578BF pushglobal g81 / 0x578C2 pushtrue / 0x578C3 eq /
    0x578C4 jmpcond 0x578CF`，g81 已真则 `0x578C9 ret`；否则置真 →
    `0x578D6 call 0x24093(1,false)`（暂停）→ `0x578DD syscall 17 ExitMode(3)` →
    公共体（`0x578E0 InputFlash`、`0x578E3/0x578E4 g156 = true`、
    `0x578E9 call 0x57383(3)` 装配、`0x578EE..0x57932` 五个 `MotionAlpha` 淡入
    prim 93/137/94/95/97）。
  - `0x57F54 popglobal g81`（清）—— 确认框关闭：`0x57F4F/0x57F50 g156 = false` 之后，
    随后 `0x57F57..` 恢复 prim 93/137/94/95/96…
- 读点 **3** 个：`0x578BF`（自身防重入）、`0x5974C`（标题循环 `0x59087` 里 g81 为真 →
  `0x59756 jmp 0x5973B` 跳过取输入）、`0x5C0E6`（第二循环线程 `0x5C079` 的退出判定）。
- 分发：`0x577C8(arg1 1..7)` 每个动作一个忙标志 `g1593..g1599`（arg1==3 用 `g1595`）；
  忙标志为真才进 body，否则 `ret2 1`（调用方拿到 1 才执行动作）。

本门禁钉三件事
--------------
1. `scripts/extract-script-g81.py --check` 把 44 条地址/指令重新对上；
2. 证据文件里写点=2、读点=3、忙标志 7 组、arg1==3 分支的指令全在；
3. 诚实负面（只打印）：我们的合成输入还没走通"环形菜单第 8 项 → 确认框"，
   运行期 `g81` 一直是未设置状态（`FVP_DBG_GWATCH=81` 无输出）。

可复算
------
python tests/verify_g81.py
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from fuzz_assets import find_game_dir  # noqa: E402

PY = sys.executable
EXTRACTOR = os.path.join(ROOT, 'scripts', 'extract-script-g81.py')
EVIDENCE = os.path.join(ROOT, 'ref', 'script-g81.json')
HEADLESS = os.path.join(ROOT, 'bin', 'fvp-headless.exe')
OUT = os.path.join(ROOT, 'out', 'g81')

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)


def main():
    print('== 1. 静态：g81 两写三读 + arg1==3 分支 + 忙标志 ==')
    if not os.path.isfile(os.path.join(ROOT, 'work', 'iroseka_HD.asm')):
        # 脚本侧证据不依赖 exe asm；但仍然要求游戏脚本在
        pass
    r = subprocess.run([PY, '-X', 'utf8', EXTRACTOR, '--check'], cwd=ROOT,
                       capture_output=True, timeout=300)
    txt = (r.stdout + r.stderr).decode('utf-8', 'replace')
    check(r.returncode == 0, 'extract-script-g81.py --check 通过\n' + txt)

    if os.path.isfile(EVIDENCE):
        doc = json.load(io.open(EVIDENCE, encoding='utf-8'))
        check(doc.get('writer_count') == 2, 'g81 写点 = 2（实际 %r）'
              % doc.get('writer_count'))
        check(doc.get('reader_count') == 3, 'g81 读点 = 3（实际 %r）'
              % doc.get('reader_count'))
        busy = (doc.get('dispatch') or {}).get('busy_flags') or []
        check(len(busy) == 7, '忙标志 g1593..g1599 共 7 组（实际 %d）' % len(busy))
        sem = doc.get('semantics') or {}
        check('确认框' in (sem.get('name') or ''), '语义名含"确认框"')
        check((sem.get('set') or {}).get('pc') == '0x578D0',
              '置真写点 = 0x578D0')
        check((sem.get('clear') or {}).get('pc') == '0x57F54',
              '清零写点 = 0x57F54')
        roles = [x.get('role', '') for x in (sem.get('readers') or [])]
        check(any('防重入' in x for x in roles), '读点含"防重入"')
        check(any('跳过取输入' in x for x in roles), '读点含"跳过取输入"')
        check(any('退出判定' in x for x in roles), '读点含"退出判定"')
    else:
        check(False, '%s 缺失' % EVIDENCE)

    print('== 2. 诚实负面（只打印，不判 FAIL） ==')
    if os.path.isfile(HEADLESS) and find_game_dir() is not None:
        if not os.path.isdir(OUT):
            os.makedirs(OUT)
        g = os.path.join(OUT, 'g.txt')
        env = dict(os.environ)
        env['FVP_CURSOR'] = '1600,530'
        env['FVP_DBG_GWATCH'] = '81'
        game = find_game_dir()
        cmd = [HEADLESS, os.path.join(game, 'iroseka.hcb'), '--steps', '1500000',
               '--typed-bool', '--click', '2000', '--click-hold', '800',
               '--click-mask', '0x04', '--key-mask', '2', '--pause-every', '10000',
               '--pause-len', '6000', '--quiet', '--dump-globals', g]
        r2 = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=600, env=env)
        err = r2.stderr.decode('utf-8', 'replace')
        rows = {}
        if os.path.isfile(g):
            for ln in io.open(g, encoding='utf-8', errors='replace'):
                p = ln.split()
                if len(p) == 2:
                    rows[p[0]] = p[1]
        wrote = ('gwatch: step=' in err and 'g81' in err) or rows.get('81') is not None
        print('       默认点击跑：g81=%r，GWATCH 命中=%s' % (rows.get('81'), wrote))
        if not wrote:
            print('       ! 我们的合成输入还没走通"环形菜单第 8 项 → 确认框"；'
                  '运行期 g81 一直是未设置（下一步：位 0 开菜单 + 光标到第 8 项）')
    else:
        print('       SKIP: headless 或游戏目录缺失')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: g81 = 系统菜单确认框打开锁（0x578D0 置真 / 0x57F54 清；三处读点；'
          'arg1==3 分支与忙标志 g1593..g1599 全部地址级可复算）')
    return 0


if __name__ == '__main__':
    sys.exit(main())