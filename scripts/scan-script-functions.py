#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-functions.py —— 为「被调用函数」建机器索引（ref/script-functions.json）。

目标（用户 2026-12-02 指令）：先逆 2,227 个被调用函数 + 19 个线程入口（第 219 轮 ThreadStart
口径订正，旧记 22），共 2,246 个；零调用桶里已有的 3 条结论作为 preseen 一起留在索引里。
本脚本只做**可自动化的部分**：抽取每个函数的特征（调用者/被调者/syscall/全局/prim/
字符串/garr），并按特征签名分簇；**「用途一句话」由人工逐簇补**，本脚本不猜。

用法：
  python scripts/scan-script-functions.py                # 打印簇摘要
  python scripts/scan-script-functions.py --json ref/script-functions.json
"""
import argparse
import bisect
import io
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')

# 这些 syscall 的第一/第二参数常是 prim / window / thread id
PRIM_CMDS = {'PrimSetDraw', 'PrimSetAlpha', 'PrimSetXY', 'PrimSetWH', 'PrimSetUV',
             'PrimSetZ', 'PrimSetOP', 'PrimSetRS', 'PrimSetRS2', 'PrimSetBlend',
             'PrimSetSprt', 'PrimSetText', 'PrimGroupIn', 'PrimGroupOut', 'PrimHit',
             'PrimSetGraph', 'PrimSetTile', 'PrimSetColor', 'PrimSetClip'}
TEXT_CMDS = {'TextPrint', 'TextClear', 'TextColor', 'TextSize', 'TextSpeed', 'TextFont',
             'TextPos', 'TextAttr', 'TextShadowDist', 'TextFormat', 'TextFunction',
             'TextSpace', 'TextSkip'}
MOTION_CMDS = {'MotionAlpha', 'MotionMove', 'MotionMoveS2', 'MotionRot', 'MotionZoom',
               'MotionAlphaTest', 'MotionMoveTest', 'MotionAnim', 'MotionStop', 'MotionPause'}
INPUT_CMDS = {'InputGetState', 'InputGetDown', 'InputGetUp', 'InputGetCursX',
              'InputGetCursY', 'InputGetRepeat', 'InputFlash', 'InputSetClick'}
SAVE_CMDS = {'Load', 'SaveWrite', 'SaveData', 'SaveCreate', 'SaveThumbSize', 'LoadList'}
AUDIO_CMDS = {'AudioLoad', 'AudioPlay', 'AudioStop', 'AudioVol', 'AudioType',
              'SoundLoad', 'SoundPlay', 'SoundStop', 'SoundTypeVol', 'SoundMasterVol',
              'SoundType', 'SoundSilentOn'}
THREAD_CMDS = {'ThreadExit', 'ThreadNext', 'ThreadRaise', 'ThreadSleep', 'ThreadSuspend'}
TABLE_CMDS = {'GarrClear', 'GarrCopy', 'GarrSort'}


def kind_of(names):
    tags = []
    for tag, group in (('input', INPUT_CMDS), ('prim', PRIM_CMDS), ('text', TEXT_CMDS),
                       ('motion', MOTION_CMDS), ('audio', AUDIO_CMDS), ('save', SAVE_CMDS),
                       ('thread', THREAD_CMDS), ('table', TABLE_CMDS)):
        if names & group:
            tags.append(tag)
    return tags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=None)
    ap.add_argument('--top', type=int, default=25)
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0

    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    tab = {e['id']: e['name'] for e in
           json.load(io.open(os.path.join(ROOT, 'ref', 'cmd_table.json'), encoding='utf-8'))}
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    funcset = set(inits)
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}

    calls = [(pc, ins[pc][2][0]) for pc in pcs if ins[pc][1] == 'call']
    targets = Counter(t for _, t in calls)
    # 线程入口口径（第 219 轮订正，与 scan-script-callgraph.py 一致）：
    # 只认 `ThreadStart`（syscall 136）前一条 pushint16/32 的立即数。
    # 旧口径「任意 pushint 立即数 == 某入口」会把数值巧合算成入口：
    #   0x00308（pushint16 776）、0x01C52（pushint16 7250）、
    #   0x1A214（pushint32 107028）三例都是 prim id / 参数值。
    pos = {pc: i for i, pc in enumerate(pcs)}
    pushed = set()
    for pc in pcs:
        e = ins[pc]
        if e[1] != 'syscall' or not e[2] or e[2][0] != 136:
            continue
        j = pos[pc] - 1
        if j < 0:
            continue
        prev = ins[pcs[j]]
        if prev[1] in ('pushint16', 'pushint32') and prev[2]:
            pushed.add(prev[2][0])

    called = [f for f in inits if targets.get(f, 0) > 0]
    threads = [f for f in inits if targets.get(f, 0) == 0 and f in pushed]

    # 「预覆盖的零调用函数」（第 219 轮新增）：有些零调用函数已经有人类结论
    # （多半是早期被误判成线程入口的三例：0x00308 = pushint16 776、
    # 0x01C52 = pushint16 7250、0x1A214 = pushint32 107028）。它们按口径
    # 属于零调用收尾桶，但结论已经写好，所以仍留在索引里（kind=never_called），
    # 以免丢证据；数量数据驱动，随收尾进度自然增长。
    never = [f for f in inits if targets.get(f, 0) == 0]
    known_purposes = set()
    for name in ('script-purposes.json', 'script-purposes-generated.json',
                 'script-purposes-wrappers.json'):
        p = os.path.join(ROOT, 'ref', name)
        if os.path.isfile(p):
            known_purposes |= set(json.load(io.open(p, encoding='utf-8'))['purposes'])
    known_addr = {int(k, 16) for k in known_purposes}
    preseen = [f for f in never if f in known_addr and f not in pushed]
    todo = sorted(called + threads + preseen)

    def owner_of(pc):
        i = bisect.bisect_right(inits, pc) - 1
        return inits[i] if i >= 0 else None

    callees = defaultdict(set)
    for pc, t in calls:
        o = owner_of(pc)
        if o is not None and t in funcset:
            callees[o].add(t)

    records = []
    for f in todo:
        lo, hi = f, bounds[idx[f]]
        body = [pc for pc in pcs if lo <= pc < hi]
        sys_ids, prims, strs, greads, gwrites, garrids = Counter(), set(), [], set(), set(), set()
        for pc in body:
            e = ins[pc]
            n, argv = e[1], e[2]
            if n == 'syscall':
                sys_ids[argv[0]] += 1
            elif n in ('pushstring',) and argv:
                if len(strs) < 4:
                    strs.append(argv[0])
            elif n in ('pushglobal',) and argv:
                greads.add(argv[0])
            elif n in ('popglobal',) and argv:
                gwrites.add(argv[0])
            elif n in ('garr_read', 'garr_write') and argv:
                garrids.add(argv[0])
            elif n in ('pushint8', 'pushint16', 'pushint32') and argv:
                v = argv[0]
                if 0 <= v <= 0xFFF and len(prims) < 400:
                    prims.add(v)
        names = Counter({tab.get(i, 'cmd%d' % i): c for i, c in sys_ids.items()})
        sig = tuple(sorted(names))
        records.append({
            'fn': '0x%05X' % f,
            'instr': len(body),
            'callers': targets.get(f, 0),
            'kind': ('thread' if f in threads else
                     'never_called' if f in preseen else 'called'),
            'preseen': f in preseen,
            'callees': ['0x%05X' % x for x in sorted(callees.get(f, ()))][:12],
            'syscalls': dict(names),
            'tags': kind_of(set(names)),
            'globals_written': ['g%d' % g for g in sorted(gwrites)][:12],
            'globals_read_n': len(greads),
            'garr': sorted(garrids),
            'immediates_n': len(prims),
            'strings': strs,
            'sig': '|'.join(sig) if sig else '(none)',
            'purpose': None,          # 人工补；本脚本不猜
        })

    buckets = defaultdict(list)
    for r in records:
        buckets[r['sig']].append(r)
    summary = sorted(((sig, len(v)) for sig, v in buckets.items()), key=lambda x: -x[1])
    print('todo functions: %d (called %d + thread %d + preseen %d)' % (
        len(records), len(called), len(threads), len(preseen)))
    print('distinct syscall signatures: %d' % len(summary))
    for sig, n in summary[:a.top]:
        instr = sum(r['instr'] for r in buckets[sig])
        print('  %4d fn  %7d instr  %s' % (n, instr, sig[:96]))
    tagc = Counter(t for r in records for t in r['tags'])
    print('tag counts:', dict(tagc))
    if a.json:
        io.open(a.json, 'w', encoding='utf-8', newline='\n').write(
            json.dumps({'schema': 'fvp-script-functions/1',
                        'todo': len(records),
                        'called': len(called), 'thread': len(threads),
                        'preseen': len(preseen),
                        'clusters': [{'sig': s, 'n': n} for s, n in summary],
                        'functions': records},
                       ensure_ascii=False, indent=1))
        print('wrote', a.json)
    return 0


if __name__ == '__main__':
    sys.exit(main())