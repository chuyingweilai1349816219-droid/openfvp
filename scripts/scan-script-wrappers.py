#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-wrappers.py —— 把「生成包装器」四族按**精确指令形状**机检定名。

第 144 轮。FVP 的脚本编译器给每个「立绘/音乐/置位」语句生成一个薄包装函数，
所以这四族的字节码形状是固定模板，`call` 目标与字面量就是全部信息：

  W1  立绘显示语句包装（674 个）：`initstack[9,0]` + 4 个字面量 + `pushstack 246..254`
      + `call 0x474AD`（立绘总入口）+ `ret`。4 个字面量的语义**未定**（见 ?）。
  W2  BGM 播放包装（42 个）：`global[1617+i]=true` + 曲目号 + `pushstack 254`
      + `call 0x41C24`（BGM 装载/播放）+ `ret`。
  W3  全局置常量 setter（9 个）：`initstack[0,0]` + 字面量 + `popglobal <id>` + `ret`。
  W4  空函数占位（9 个）：`initstack[0,0]` + `ret`。

输出 `ref/script-wrappers.json` 与 `ref/script-purposes-wrappers.json`（confidence=G）。

用法：python scripts/scan-script-wrappers.py [--json]
"""
import argparse
import bisect
import io
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')

DISPATCH = 0x474AD
BGM = 0x41C24

W1 = ('initstack', 'pushint8', 'pushint8', 'pushint8', 'pushint8',
      'pushstack', 'pushstack', 'pushstack', 'pushstack', 'pushstack',
      'pushstack', 'pushstack', 'pushstack', 'pushstack', 'call', 'ret')
W2 = ('initstack', 'pushtrue', 'popglobal', 'pushint8', 'pushfalse', 'pushfalse',
      'pushstack', 'pushfalse', 'call', 'ret')
W3 = ('initstack', 'pushint8', 'popglobal', 'ret')
W3B = ('initstack', 'pushint8', 'popglobal', 'ret', 'ret')
W4 = ('initstack', 'ret')
W4B = ('initstack', 'ret', 'ret')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}
    index = {r['fn']: r for r in json.load(io.open(
        os.path.join(ROOT, 'ref', 'script-functions.json'), encoding='utf-8'))['functions']}

    def body(f):
        return pcs[bisect.bisect_left(pcs, f):bisect.bisect_left(pcs, bounds[idx[f]])]

    def name(pc):
        return ins[pc][1]

    w1, w2, w3, w4 = [], [], [], []
    for k in index:
        f = int(k, 16)
        b = body(f)
        ops = tuple(name(p) for p in b)
        if ops == W1 and ins[b[14]][2][0] == DISPATCH:
            consts = [ins[b[i]][2][0] for i in (1, 2, 3, 4)]
            w1.append({'fn': k, 'consts': consts,
                       'slots': [ins[b[i]][2][0] for i in range(5, 14)],
                       'instr': len(b), 'callers': index[k]['callers']})
        elif ops == W2 and ins[b[8]][2][0] == BGM:
            w2.append({'fn': k, 'flag_global': ins[b[2]][2][0],
                       'track': ins[b[3]][2][0],
                       'instr': len(b), 'callers': index[k]['callers']})
        elif ops[0] == 'initstack' and set(ops[1:]) == {'ret'}:
            w4.append({'fn': k, 'instr': len(b), 'callers': index[k]['callers']})
        elif (ops[0] == 'initstack' and len(ops) in (4, 5) and ops[2] == 'popglobal'
              and ops[1] in ('pushint8', 'pushint16', 'pushint32', 'pushtrue', 'pushfalse')
              and set(ops[3:]) == {'ret'}):
            lit = ins[b[1]]
            if lit[1] == 'pushtrue':
                val = 1
            elif lit[1] == 'pushfalse':
                val = 0
            else:
                val = lit[2][0]
            w3.append({'fn': k, 'global': ins[b[2]][2][0], 'value': val,
                       'value_kind': lit[1], 'instr': len(b),
                       'callers': index[k]['callers']})

    w1.sort(key=lambda r: int(r['fn'], 16))
    w2.sort(key=lambda r: int(r['fn'], 16))
    w3.sort(key=lambda r: int(r['fn'], 16))
    w4.sort(key=lambda r: int(r['fn'], 16))
    print('W1 立绘显示语句包装: %d  (call 0x%05X, 9 实参槽位统一: %s)'
          % (len(w1), DISPATCH, len({tuple(r['slots']) for r in w1}) == 1))
    print('W2 BGM 播放包装: %d  (call 0x%05X)' % (len(w2), BGM))
    print('W3 全局置常量 setter: %d' % len(w3))
    print('W4 空函数占位: %d' % len(w4))
    stats = {i: Counter(r['consts'][i] for r in w1) for i in range(4)}
    for i in range(4):
        print('   W1 const[%d]: %s' % (i, dict(sorted(stats[i].items()))))

    gen = {}
    # 第 146 轮：0x474AD 的形参与 W1 常量已对齐（证据见 docs/script-map.md §5.1）
    #   const[0] = arg13 = 角色 id（switch 0x474E1/0x47810/…/0x49754 逐值 1,2,3,4,5,7,8,9,10,11,12,0）
    #   const[1] = arg12 = 表情 id（0x475B4 起 1→_基 2→_喜 3→_悲 …）
    #   const[2] = arg11 = 服装 id（0x4764B 起 2→_白衣制服 …；arg13==1 且 g838∈{1,2} 时 +10/+20）
    #   const[3] = arg10 = Parts 参数（非 false 时 0x474AD 收尾 call 0x4ED5D(false,false,arg10,1) ⇒ 写入 global[433]，0..37）
    CHAR = {1: '真紅', 2: '加奈', 3: '澪', 4: '鏡', 5: 'つかさ', 7: '蓮', 8: '白',
            9: '鈴', 10: 'あゆむ', 11: '時雨', 12: 'とおる', 0: '未指定(0)'}
    for r in w1:
        f = int(r['fn'], 16)
        b = body(f)
        c0, c1, c2, c3 = r['consts']
        gen[r['fn']] = {
            'purpose': '立绘显示语句包装：角色「%s」表情 %d、服装 %d、Parts 参数 %d（→global[433]） → 0x%05X（立绘总入口）'
                       % (CHAR.get(c0, '?'), c1, c2, c3, DISPATCH),
            'evidence': '0x%05X..0x%05X：initstack[9,0] + pushint8 %d/%d/%d/%d + pushstack 246..254 + call 0x%05X；'
                        '形参映射见 0x474AD（arg13=角色 switch、arg12=表情 0x475B4、arg11=服装 0x4764B、'
                        'arg10→0x4ED5D 0x4EDA8 写入 global[433]）'
                        % (f, b[-1], c0, c1, c2, c3, DISPATCH),
            'confidence': 'G',
            'next': None,
        }
    for r in w2:
        f = int(r['fn'], 16)
        b = body(f)
        gen[r['fn']] = {
            'purpose': 'BGM 播放包装：曲目 %d，先置 global[%d]=true → 0x%05X（BGM 装载/播放）'
                       % (r['track'], r['flag_global'], BGM),
            'evidence': '0x%05X..0x%05X：initstack[1,0] + pushtrue/popglobal %d + pushint8 %d + '
                        'pushstack 254 + call 0x%05X'
                        % (f, b[-1], r['flag_global'], r['track'], BGM),
            'confidence': 'G',
            'next': '0x41C24 的曲目号→资源映射与其 3 个全局（见 §6）',
        }
    for r in w3:
        f = int(r['fn'], 16)
        gen[r['fn']] = {
            'purpose': '全局置常量 setter：global[%d] = %s'
                       % (r['global'], ('true' if r['value'] == 1 else 'false')
                          if r['value_kind'] in ('pushtrue', 'pushfalse') else r['value']),
            'evidence': '0x%05X：initstack[0,0] + %s + popglobal %d + ret'
                        % (f, r['value_kind'], r['global']),
            'confidence': 'G', 'next': None,
        }
    for r in w4:
        f = int(r['fn'], 16)
        gen[r['fn']] = {
            'purpose': '空函数占位（no-op）：只有 initstack + ret',
            'evidence': '0x%05X：initstack[0,0] + ret' % f,
            'confidence': 'G', 'next': None,
        }
    print('generated purposes: %d' % len(gen))

    if a.json:
        base = os.path.join(ROOT, 'ref')
        io.open(os.path.join(base, 'script-wrappers.json'), 'w',
                encoding='utf-8', newline='\n').write(json.dumps(
                    {'schema': 'fvp-script-wrappers/1',
                     'families': {
                         'W1_display_statement': {'count': len(w1), 'target': '0x%05X' % DISPATCH,
                                                  'shape': list(W1), 'functions': w1},
                         'W2_bgm': {'count': len(w2), 'target': '0x%05X' % BGM,
                                    'shape': list(W2), 'functions': w2},
                         'W3_global_setter': {'count': len(w3), 'shape': list(W3),
                                              'functions': w3},
                         'W4_noop': {'count': len(w4), 'shape': list(W4), 'functions': w4}},
                     'const_stats': {str(i): dict(sorted(stats[i].items())) for i in range(4)}},
                    ensure_ascii=False, indent=1))
        io.open(os.path.join(base, 'script-purposes-wrappers.json'), 'w',
                encoding='utf-8', newline='\n').write(json.dumps(
                    {'schema': 'fvp-script-purposes-wrappers/1',
                     'note': '由 scripts/scan-script-wrappers.py 按精确指令形状机检生成；'
                             'confidence=G 表示用途由「模板 + call 目标 + 字面量」直接读出。',
                     'purposes': gen}, ensure_ascii=False, indent=1))
        print('wrote ref/script-wrappers.json + ref/script-purposes-wrappers.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())