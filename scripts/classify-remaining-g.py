#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify-remaining-g.py -- classify the remaining G functions by opcode profile.

The 257 functions in ref/script-functions.json whose purpose_confidence is "G"
have not been read by a human yet. They are machine-level entries. This script
groups them into 17 families using only the decoded function body: opcode mix,
call targets, syscall names and pushstring literals. No game text is copied.

Data sources (both in the repository):
  * ref/script-functions.json -- function index (fn / instr / callers / confidence)
  * ref/cmd_table.json        -- syscall id -> name
  * ref/fvm_ref.py            -- Code() decoder for the .hcb bytecode

The .hcb path is discovered with glob under the user's Downloads folder; set
FVP_IROSEKA_HCB to override it. Chinese directory names are never hard-coded.

Usage:
  python scripts/classify-remaining-g.py           # rebuild ref/remaining-g-types.json
  python scripts/classify-remaining-g.py --check   # recompute and compare, exit 1 on drift
"""
import argparse
import glob
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
CMDS = os.path.join(ROOT, 'ref', 'cmd_table.json')
OUT = os.path.join(ROOT, 'ref', 'remaining-g-types.json')

SCHEMA = 'fvp-remaining-g-types-v1'
NOTE = ('由 scripts/classify-remaining-g.py 生成：对 purpose_confidence == "G" 的函数按 '
        'opcode 画像机器分类，口径见脚本 docstring，可用 --check 复算校验。')
CONFIDENCE = 'G'

# Type key -> Chinese display name. Order here is irrelevant: the output is
# sorted by instruction count, as required by the schema.
TYPE_NAMES = {
    'A': '剧情对白事件流',
    'B': 'スタッフロール',
    'C': '标题/开场画面',
    'D': '选择肢/角色选择画面',
    'E': 'OPTION 选项定义表/调试',
    'F': '背景帧序列数据表',
    'G': '纯状态机/标志计算',
    'H': '输入驱动菜单/模态 UI',
    'I': '输入轮询/光标包装',
    'J': '位移动画执行器',
    'K': '音频设置/播放控制',
    'L': '图元装载/演出包装',
    'M': '存档界面/读写',
    'N': '文本排版/显示控制',
    'O': '其它引擎 syscall',
    'P': '数据表(字符串为主)',
    'Q': '纯脚本逻辑(无 syscall)',
}

DIALOGUE_CALL = 0x3A2EE
STAFF_PREFIX = 'staff_'
TITLE_SUB = 'title'
SEL_PREFIX = 'sel_'
BUNNER_PREFIX = 'bunner'
OPT_PREFIX = 'opt_'
OPTION_DEF_CALL = 0x6DCD9
OPTION_TABLE_CALL = 0x24124
BG_FRAME_CALL = 0x6E1BA
MODAL_CALL_A = 0x23804
MODAL_CALL_B = 0x2383C


def find_hcb():
    """Locate iroseka.hcb without hard-coding any localized folder name."""
    env = os.environ.get('FVP_IROSEKA_HCB')
    if env:
        if os.path.isfile(env):
            return env
        raise SystemExit('FAIL: FVP_IROSEKA_HCB is set but not a file: %s' % env)
    home = os.path.expanduser('~')
    pattern = os.path.join(home, 'Downloads', '*', 'iroseka.hcb')
    hits = sorted(glob.glob(pattern))
    if not hits:
        raise SystemExit('FAIL: no iroseka.hcb under %s; set FVP_IROSEKA_HCB'
                         % os.path.join(home, 'Downloads', '*'))
    return hits[0]


def load_code():
    sys.path.insert(0, os.path.join(ROOT, 'ref'))
    from fvm_ref import Code
    with open(find_hcb(), 'rb') as f:
        data = f.read()
    return Code(data, 'cp932')


def build_bodies(code):
    """Map every initstack offset to its body: all instructions up to the next
    initstack (or the end of the code region for the last function)."""
    bodies = {}
    cur = None
    for pc in sorted(code.instr):
        if code.instr[pc][1] == 'initstack':
            cur = pc
            bodies[cur] = [pc]
        elif cur is not None:
            bodies[cur].append(pc)
    return bodies


def syscall_name(cid, names):
    return names.get(cid, '')


def has_prefix(names_, prefixes):
    return any(n.startswith(prefixes) for n in names_)


def classify(body, code, names):
    """Return (type_key, dialogue_lines) for one function body."""
    calls = []
    syscalls = []
    strings = []
    for pc in body:
        op, _name, args = code.instr[pc]
        if op == 0x02:
            calls.append(args[0])
        elif op == 0x03:
            syscalls.append(syscall_name(args[0], names))
        elif op == 0x0E:
            strings.append(args[0])

    n_call = len(calls)
    n_sys = len(syscalls)
    n_str = len(strings)
    call_a = calls.count(DIALOGUE_CALL)

    if call_a >= 10:
        return 'A', call_a
    if any(s.startswith(STAFF_PREFIX) for s in strings):
        return 'B', 0
    if any(TITLE_SUB in s for s in strings[:8]):
        return 'C', 0
    if any(s.startswith(SEL_PREFIX) or s.startswith(BUNNER_PREFIX)
           for s in strings[:12]):
        return 'D', 0
    if (OPTION_DEF_CALL in calls or calls.count(OPTION_TABLE_CALL) >= 20
            or any(s.startswith(OPT_PREFIX) for s in strings)):
        return 'E', 0
    if calls.count(BG_FRAME_CALL) >= 20:
        return 'F', 0
    if n_sys == 0 and n_call == 0 and n_str == 0:
        return 'G', 0
    if n_sys and has_prefix(syscalls, ('Input', 'Cursor')):
        if (has_prefix(syscalls, ('Prim', 'Graph'))
                or MODAL_CALL_A in calls or MODAL_CALL_B in calls):
            return 'H', 0
        return 'I', 0
    if has_prefix(syscalls, ('Motion',)):
        return 'J', 0
    if has_prefix(syscalls, ('Audio', 'Sound')):
        return 'K', 0
    if has_prefix(syscalls, ('Prim', 'Graph')):
        return 'L', 0
    if has_prefix(syscalls, ('Save', 'Load')):
        return 'M', 0
    if has_prefix(syscalls, ('Text',)):
        return 'N', 0
    if n_sys:
        return 'O', 0
    if n_str:
        return 'P', 0
    return 'Q', 0


def build():
    funcs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    g_funcs = [x for x in funcs if x.get('purpose_confidence') == CONFIDENCE]
    cmd_rows = json.load(io.open(CMDS, encoding='utf-8'))
    names = {int(c['id']): c['name'] for c in cmd_rows}

    code = load_code()
    bodies = build_bodies(code)

    missing = [x['fn'] for x in g_funcs if int(x['fn'], 16) not in bodies]
    if missing:
        raise SystemExit('FAIL: %d function(s) have no decoded body, e.g. %s'
                         % (len(missing), missing[:5]))

    groups = {}
    for x in g_funcs:
        pc = int(x['fn'], 16)
        body = bodies[pc]
        key, dialogue = classify(body, code, names)
        entry = {
            'fn': x['fn'],
            'instr': len(body),
            'callers': x.get('callers') or 0,
        }
        if key == 'A':
            entry['dialogue_lines'] = dialogue
        groups.setdefault(key, []).append(entry)

    types = []
    for key in sorted(groups, key=lambda k: (-sum(e['instr'] for e in groups[k]), k)):
        entries = sorted(groups[key], key=lambda e: (-e['instr'], e['fn']))
        types.append({
            'key': key,
            'name': TYPE_NAMES[key],
            'count': len(entries),
            'instr': sum(e['instr'] for e in entries),
            'entries': entries,
        })

    return {
        'schema': SCHEMA,
        'note': NOTE,
        'total_functions': len(g_funcs),
        'total_instr': sum(t['instr'] for t in types),
        'types': types,
    }


def diff_walk(path, want, got, out, limit=25):
    """Collect human-readable differences between want and got (recursive)."""
    if len(out) >= limit:
        return
    if type(want) is not type(got):
        out.append('%s: type %s != %s'
                   % (path, type(want).__name__, type(got).__name__))
        return
    if isinstance(want, dict):
        for k in sorted(set(want) | set(got)):
            if k not in got:
                out.append('%s.%s: missing from file' % (path, k))
            elif k not in want:
                out.append('%s.%s: extra in file' % (path, k))
            else:
                diff_walk('%s.%s' % (path, k), want[k], got[k], out, limit)
            if len(out) >= limit:
                return
    elif isinstance(want, list):
        if len(want) != len(got):
            out.append('%s: length %d != %d' % (path, len(want), len(got)))
        for i in range(min(len(want), len(got))):
            diff_walk('%s[%d]' % (path, i), want[i], got[i], out, limit)
            if len(out) >= limit:
                return
    elif want != got:
        out.append('%s: %r != %r' % (path, want, got))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true',
                    help='recompute and compare with the frozen JSON')
    args = ap.parse_args(argv)

    data = build()
    if args.check:
        if not os.path.exists(OUT):
            print('FAIL: %s is missing; run without --check first' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        out = []
        diff_walk('$', data, old, out)
        if out:
            print('FAIL: %s does not match the current data (%d difference(s))'
                  % (OUT, len(out)))
            for line in out:
                print('  -', line)
            return 1
        print('OK: %d functions / %d instructions across %d types (matches %s)'
              % (data['total_functions'], data['total_instr'],
                 len(data['types']), os.path.relpath(OUT, ROOT).replace('\\', '/')))
        return 0

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(data, ensure_ascii=False, indent=1) + '\n')
    print('%d functions / %d instructions across %d types'
          % (data['total_functions'], data['total_instr'], len(data['types'])))
    for t in data['types']:
        print('  %s %-16s %4d fns %8d instr'
              % (t['key'], t['name'], t['count'], t['instr']))
    print('wrote %s' % os.path.relpath(OUT, ROOT).replace('\\', '/'))
    return 0


if __name__ == '__main__':
    sys.exit(main())