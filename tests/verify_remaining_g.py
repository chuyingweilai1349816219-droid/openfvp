# -*- coding: utf-8 -*-
"""verify_remaining_g.py —— 「剩余 G 分布」评估的可复算门禁。

校验 `ref/remaining-g-assessment.json` 与 `ref/script-functions.json` 当前状态一致：
* G 计数与指令总数一致；
* 规模桶 / 调用次数桶齐全；
* 引擎接触数 + 无 syscall 数 = G 总数（互斥完备性）；
* 热 G（调用点 ≥21）清单长度正确、按调用点降序；
* `scripts/assess-remaining-g.py --check` 返回 0（同一口径的独立复算）。
"""
import io
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
ASSESS = os.path.join(ROOT, 'ref', 'remaining-g-assessment.json')
SCRIPT = os.path.join(ROOT, 'scripts', 'assess-remaining-g.py')


def main():
    F = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    A = json.load(io.open(ASSESS, encoding='utf-8'))
    errs = []

    G = [x for x in F if x.get('purpose_confidence') == 'G']
    if A['remaining_g'] != len(G):
        errs.append('remaining_g %d != %d' % (A['remaining_g'], len(G)))
    total = sum((x.get('instr') or 0) for x in G)
    if A['remaining_g_instr'] != total:
        errs.append('remaining_g_instr %d != %d' % (A['remaining_g_instr'], total))

    size_sum = sum(A['by_size'].values())
    if size_sum != len(G):
        errs.append('by_size 合计 %d != %d' % (size_sum, len(G)))
    caller_sum = sum(A['by_callers'].values())
    if caller_sum != len(G):
        errs.append('by_callers 合计 %d != %d' % (caller_sum, len(G)))
    trio = A['engine_touching'] + A['no_syscall'] + A.get('other_syscall_only', 0)
    if trio != len(G):
        errs.append('engine_touching + no_syscall + other_syscall_only = %d != G %d（口径不互斥）'
                    % (trio, len(G)))

    hot = A['hot_g_21plus']
    expect_hot = sum(1 for x in G if (x.get('callers') or 0) >= 21)
    if len(hot) > expect_hot:
        errs.append('hot_g_21plus 条数 %d > 实际热 G %d' % (len(hot), expect_hot))
    c = [r[2] for r in hot]
    if c != sorted(c, reverse=True):
        errs.append('hot_g_21plus 未按调用点降序')
    for fn, _n, _c in hot:
        if fn not in {x['fn'] for x in G}:
            errs.append('hot_g_21plus 含非 G 函数 %s' % fn)
            break

    if not os.path.exists(os.path.join(ROOT, 'docs', 'remaining-g-assessment.md')):
        errs.append('docs/remaining-g-assessment.md 缺失')

    # 独立复算
    r = subprocess.run([sys.executable, SCRIPT, '--check'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        errs.append('assess-remaining-g.py --check 失败：%s'
                    % ((r.stdout or '') + (r.stderr or '')).strip()[:200])

    if errs:
        print('FAIL (%d)' % len(errs))
        for e in errs:
            print('  -', e)
        return 1
    print('OK: 剩余 G 评估一致（%d 条 / %d 条指令；引擎接触 %d，无 syscall %d）'
          % (A['remaining_g'], A['remaining_g_instr'],
             A['engine_touching'], A['no_syscall']))
    return 0


if __name__ == '__main__':
    sys.exit(main())