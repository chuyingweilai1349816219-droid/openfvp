# -*- coding: utf-8 -*-
"""assess-remaining-g.py —— 统计「仍然是 G（机器/家族证据）」的函数分布，
产出 `ref/remaining-g-assessment.json` 供 `tests/verify_remaining_g.py` 校验。

用法：
  python scripts/assess-remaining-g.py            # 统计并写 JSON
  python scripts/assess-remaining-g.py --check    # 只校验（不写），不一致则退出码 1

判定口径（全部可复算）：
* 数据源：`ref/script-functions.json`（函数索引，每条形如
  {fn, instr, callers, syscalls, callees, purpose_confidence, ...}）
* G 集合：`purpose_confidence == "G"`
* 规模桶：instr ≤20 / 21–40 / 41–80 / 81–200 / 201–600 / >600
* 调用次数桶：21+ / 6–20 / 2–5 / 1
* 引擎族判定：syscalls 里出现下列任一名字 → 归入「引擎接触」：
  Prim* / GraphLoad / Motion* / Audio* / Sound* / Save* / Load / Text* /
  Input* / Thread* / ControlPulse / Timer* / Dissolve* / V3D*
* 「纯剧情」：没有任何 syscall（`无 syscall` 桶）
"""
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
OUT = os.path.join(ROOT, 'ref', 'remaining-g-assessment.json')

ENGINE_PREFIXES = (
    'Prim', 'GraphLoad', 'Motion', 'Audio', 'Sound', 'Save', 'Load', 'Text',
    'Input', 'Thread', 'ControlPulse', 'Timer', 'Dissolve', 'V3D', 'Debmess',
    'Snow', 'History', 'ExitMode', 'Cursor',
)
SIZE_BUCKETS = [(0, 20, '<=20'), (21, 40, '21-40'), (41, 80, '41-80'),
                (81, 200, '81-200'), (201, 600, '201-600'), (601, 10**9, '>600')]
CALLER_BUCKETS = [(0, 1, '1'), (2, 5, '2-5'), (6, 20, '6-20'), (21, 10**9, '21+')]


def size_bucket(n):
    for lo, hi, name in SIZE_BUCKETS:
        if lo <= n <= hi:
            return name
    return '?'


def caller_bucket(n):
    for lo, hi, name in CALLER_BUCKETS:
        if lo <= n <= hi:
            return name
    return '?'


def is_engine(syscalls):
    return any(str(k).startswith(ENGINE_PREFIXES) for k in (syscalls or {}))


def build():
    F = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    G = [x for x in F if x.get('purpose_confidence') == 'G']
    by_size = {}
    by_callers = {}
    engine = 0
    pure_story = 0
    other_sys = 0
    total_instr = 0
    hot = []
    biggest = []
    for x in G:
        n = x.get('instr') or 0
        total_instr += n
        by_size[size_bucket(n)] = by_size.get(size_bucket(n), 0) + 1
        by_callers[caller_bucket(x.get('callers') or 0)] = \
            by_callers.get(caller_bucket(x.get('callers') or 0), 0) + 1
        if not (x.get('syscalls') or {}):
            pure_story += 1
        elif is_engine(x.get('syscalls')):
            engine += 1
        else:
            other_sys += 1
        if (x.get('callers') or 0) >= 21:
            hot.append([x['fn'], n, x.get('callers')])
        biggest.append([x['fn'], n, x.get('callers')])
    hot.sort(key=lambda r: (-r[2], r[1]))
    biggest.sort(key=lambda r: -r[1])
    return {
        'schema': 1,
        'note': '由 scripts/assess-remaining-g.py 生成；口径见脚本 docstring，可用 --check 复算校验。',
        'total_functions': len(F),
        'remaining_g': len(G),
        'remaining_g_instr': total_instr,
        'by_size': by_size,
        'by_callers': by_callers,
        'engine_touching': engine,
        'no_syscall': pure_story,
        'other_syscall_only': other_sys,
        'engine_fraction': round(100.0 * engine / len(G), 2) if G else 0.0,
        'hot_g_21plus': hot[:33],
        'biggest_g': biggest[:20],
    }


def main():
    data = build()
    if '--check' in sys.argv:
        if not os.path.exists(OUT):
            print('FAIL: %s 不存在' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        bad = [k for k in data if old.get(k) != data[k]]
        if bad:
            print('FAIL: 以下字段与当前索引不一致：%s' % bad)
            return 1
        print('OK: 剩余 G 统计一致（%d 条 / %d 条指令）'
              % (data['remaining_g'], data['remaining_g_instr']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(data, ensure_ascii=False, indent=1))
    print('remaining G: %d 条 / %d 条指令；引擎接触 %d（%.2f%%）；无 syscall %d；仅非引擎 syscall %d'
          % (data['remaining_g'], data['remaining_g_instr'],
             data['engine_touching'], data['engine_fraction'],
             data['no_syscall'], data['other_syscall_only']))
    print('by size:', data['by_size'])
    print('by callers:', data['by_callers'])
    print('wrote %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())