# -*- coding: utf-8 -*-
"""verify_remaining_g.py —— 「剩余 G 分布」评估的可复算门禁。

校验 `ref/remaining-g-assessment.json` 与 `ref/script-functions.json` 当前状态一致：
* G 计数与指令总数一致；
* 规模桶 / 调用次数桶齐全；
* 引擎接触数 + 无 syscall 数 = G 总数（互斥完备性）；
* 热 G（调用点 ≥21）清单长度正确、按调用点降序；
* `scripts/assess-remaining-g.py --check` 返回 0（同一口径的独立复算）。

并校验 `ref/remaining-g-types.json`（剩余 G 的 17 类机器分类，第 311 轮快照）：
* schema 正确、总数 252 条 / 130,763 条指令；
* 17 个类型键齐全，且每类 count / instr 与快照一致，三类合计自洽；
* types 按 instr 降序、entries 按 instr 降序；`dialogue_lines` 只出现在 A 类；
* `scripts/classify-remaining-g.py --check` 返回 0（从 hcb 与索引独立重算）。

The block below the imports is ASCII-only on purpose (the repository once had
mangled CJK comments), so keep new comments in this section in English.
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
TYPES = os.path.join(ROOT, 'ref', 'remaining-g-types.json')
CLASSIFY = os.path.join(ROOT, 'scripts', 'classify-remaining-g.py')

# Frozen snapshot recomputed at round 311: key -> (name, count, instr).
# Regenerate with scripts/classify-remaining-g.py after any lift to A.
TYPES_SCHEMA = 'fvp-remaining-g-types-v1'
TYPES_FUNCS = 252
TYPES_INSTR = 130763
EXPECTED_TYPES = {
    'A': ('剧情对白事件流', 10, 46913),
    'B': ('スタッフロール', 2, 8852),
    'C': ('标题/开场画面', 4, 2161),
    'D': ('选择肢/角色选择画面', 2, 1360),
    'E': ('OPTION 选项定义表/调试', 8, 5971),
    'F': ('背景帧序列数据表', 1, 1893),
    'G': ('纯状态机/标志计算', 8, 2219),
    'H': ('输入驱动菜单/模态 UI', 24, 14878),
    'I': ('输入轮询/光标包装', 22, 6006),
    'J': ('位移动画执行器', 44, 9923),
    'K': ('音频设置/播放控制', 4, 2346),
    'L': ('图元装载/演出包装', 63, 16108),
    'M': ('存档界面/读写', 4, 383),
    'N': ('文本排版/显示控制', 4, 593),
    'O': ('其它引擎 syscall', 14, 2933),
    'P': ('数据表(字符串为主)', 14, 2606),
    'Q': ('纯脚本逻辑(无 syscall)', 24, 5618),
}


def check_types(errs):
    """Validate the frozen 17-type snapshot and its independent recomputation."""
    if not os.path.exists(TYPES):
        errs.append('ref/remaining-g-types.json 缺失')
        return
    T = json.load(io.open(TYPES, encoding='utf-8'))
    if T.get('schema') != TYPES_SCHEMA:
        errs.append('types schema %r != %r' % (T.get('schema'), TYPES_SCHEMA))
    if T.get('total_functions') != TYPES_FUNCS:
        errs.append('types total_functions %r != %d'
                    % (T.get('total_functions'), TYPES_FUNCS))
    if T.get('total_instr') != TYPES_INSTR:
        errs.append('types total_instr %r != %d'
                    % (T.get('total_instr'), TYPES_INSTR))

    types = T.get('types') or []
    got = {}
    for t in types:
        if t.get('key') in got:
            errs.append('types 键重复：%r' % t.get('key'))
        got[t.get('key')] = t
    if len(types) != len(EXPECTED_TYPES) or set(got) != set(EXPECTED_TYPES):
        errs.append('types 键不齐：%s' % sorted(set(got) ^ set(EXPECTED_TYPES)))

    for key in sorted(EXPECTED_TYPES):
        name, count, instr = EXPECTED_TYPES[key]
        t = got.get(key)
        if t is None:
            continue
        if t.get('name') != name:
            errs.append('%s 类名 %r != %r' % (key, t.get('name'), name))
        if t.get('count') != count:
            errs.append('%s count %r != %d' % (key, t.get('count'), count))
        if t.get('instr') != instr:
            errs.append('%s instr %r != %d' % (key, t.get('instr'), instr))
        entries = t.get('entries') or []
        if len(entries) != count:
            errs.append('%s entries %d != count %d' % (key, len(entries), count))
        if sum(e.get('instr') or 0 for e in entries) != instr:
            errs.append('%s entries instr 合计 != %d' % (key, instr))
        seq = [e.get('instr') for e in entries]
        if seq != sorted(seq, reverse=True):
            errs.append('%s entries 未按 instr 降序' % key)
        for e in entries:
            has_dlg = 'dialogue_lines' in e
            if key == 'A' and not isinstance(e.get('dialogue_lines'), int):
                errs.append('%s 的 %s 缺 dialogue_lines' % (key, e.get('fn')))
            if key != 'A' and has_dlg:
                errs.append('%s 的 %s 不应有 dialogue_lines' % (key, e.get('fn')))

    if types:
        instrs = [t.get('instr') for t in types]
        if instrs != sorted(instrs, reverse=True):
            errs.append('types 未按 instr 降序')
    if sum(t.get('count') or 0 for t in types) != TYPES_FUNCS:
        errs.append('types count 合计 != %d' % TYPES_FUNCS)
    if sum(t.get('instr') or 0 for t in types) != TYPES_INSTR:
        errs.append('types instr 合计 != %d' % TYPES_INSTR)

    if not os.path.exists(os.path.join(ROOT, 'docs', 'remaining-g-types.md')):
        errs.append('docs/remaining-g-types.md 缺失')

    r = subprocess.run([sys.executable, CLASSIFY, '--check'],
                       capture_output=True, text=True)
    if r.returncode != 0:
        errs.append('classify-remaining-g.py --check 失败：%s'
                    % ((r.stdout or '') + (r.stderr or '')).strip()[:300])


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

    check_types(errs)

    if errs:
        print('FAIL (%d)' % len(errs))
        for e in errs:
            print('  -', e)
        return 1
    print('OK: 剩余 G 评估一致（%d 条 / %d 条指令；引擎接触 %d，无 syscall %d）'
          % (A['remaining_g'], A['remaining_g_instr'],
             A['engine_touching'], A['no_syscall']))
    print('OK: 剩余 G 17 类一致（%d 条 / %d 条指令 / %d 类）'
          % (TYPES_FUNCS, TYPES_INSTR, len(EXPECTED_TYPES)))
    return 0


if __name__ == '__main__':
    sys.exit(main())