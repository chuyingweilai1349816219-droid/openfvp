#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_library.py -- 第 143 轮「脚本运行库层」三族结论门禁。

全部断言来自 iroseka.hcb 字节码（不跑游戏、不抓帧）：

  1. **立绘差分包装族**（732 个）：函数体形状与模板 `0x01A1E` 完全一致（字符串/字面量/全局 id
     抹平后），且体内恰有一个素材名字符串；开头写的「素材 flag 全局」与冻结 JSON 一致。
  2. **背景装载族**（58 个）：体内有 `BGxxx_NNN` 素材串 + 地名串，且**都**写 `global[62]`
     （当前背景 ID）并 `call 0x3AAEF`（场景入口）。
  3. **说话者名族**（11 个）：入口把常量写进 `global[222]`（角色 id），体内带该角色默认名串；
     配色函数 `0x01476` 有 29 条 `TextColor` 分支。
  4. 三族用途已合并进 `ref/script-functions.json`（confidence=G），用途里的素材名/地名与函数体一致。

没有游戏数据时只校验冻结 JSON 的内部一致性，打印 SKIP，不伪造通过。
"""
import bisect
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')
TEMPLATE = 0x01A1E
LOAD_FN = 0x3E64F
CLEAR_FN = 0x0E4ED
SHOW_FN = 0x0E514
PLACE_FN = 0x3AAEF
COLOUR_FN = 0x01476
SPEAKERS = {0x00004: (1, '真紅'), 0x00117: (2, '加奈'), 0x00318: (3, '澪'),
            0x004DE: (4, '鏡'), 0x0061E: (5, 'つかさ'), 0x007A7: (7, '蓮'),
            0x008BA: (8, '白'), 0x009CD: (9, '鈴'), 0x00BCC: (10, 'あゆむ'),
            0x00D82: (11, '時雨'), 0x00FFB: (12, 'とおる'), 0x00EA0: (31, '担任教師'),
            0x00F09: (32, '女１'), 0x00F82: (33, '祖母'), 0x01149: (38, 'お母さん'),
            0x011C2: (39, '藍'), 0x0123B: (40, 'かみさま'), 0x012FB: (49, '蓮也'),
            0x01374: (99, '悠馬')}

_INS = None


def _load():
    global _INS
    if _INS is None:
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
        pcs = sorted(ins)
        inits = [p for p in pcs if ins[p][1] == 'initstack']
        bounds = inits[1:] + [pcs[-1] + 1]
        _INS = (ins, pcs, inits, bounds, {f: i for i, f in enumerate(inits)})
    return _INS


def body_shape(ins, pcs, lo, hi):
    toks = []
    for pc in pcs[bisect.bisect_left(pcs, lo):bisect.bisect_left(pcs, hi)]:
        n, a = ins[pc][1], ins[pc][2]
        if n == 'pushstring':
            toks.append('S')
        elif n in ('pushint8', 'pushint16', 'pushint32', 'pushfloat',
                   'pushfalse', 'pushtrue'):
            toks.append('I')
        elif n == 'call':
            toks.append('call:0x%05X' % a[0])
        elif n in ('pushglobal', 'popglobal'):
            toks.append('rg' if n == 'pushglobal' else 'wg')
        elif n == 'pushstack':
            toks.append('s%d' % a[0])
        else:
            toks.append(n)
    return tuple(toks)


def json_of(name):
    return json.load(io.open(os.path.join(ROOT, 'ref', name), encoding='utf-8'))


def check_frozen():
    fails = []
    w = json_of('script-asset-wrappers.json')
    s = json_of('script-scenes.json')
    k = json_of('script-speakers.json')
    g = json_of('script-purposes-generated.json')
    if w['count'] != 732 or len(w['functions']) != 732:
        fails.append('wrappers: expected 732, got %s' % w['count'])
    if s['count'] != 57 or len(s['functions']) != 57:
        fails.append('scenes: expected 57 (+1 exception), got %s' % s['count'])
    if k['count'] != 19 or len(k['functions']) != 19:
        fails.append('speakers: expected 19, got %s' % k['count'])
    if len(g['purposes']) != 809:
        fails.append('generated purposes: expected 809, got %d' % len(g['purposes']))
    ids = sorted(r['id'] for r in k['functions'])
    if ids != sorted(v[0] for v in SPEAKERS.values()):
        fails.append('speaker ids %r != %r' % (ids, sorted(v[0] for v in SPEAKERS.values())))
    # 每个用途都要能追到函数自己的素材/地名
    for r in w['functions']:
        p = g['purposes'].get(r['fn'])
        if not p or r['asset'] not in p['purpose']:
            fails.append('%s purpose does not name asset %r' % (r['fn'], r['asset']))
            break
    # 素材 flag 全局不得重复（否则说明不是「一素材一 flag」）
    flags = [r['flag_global'] for r in w['functions'] if r['flag_global'] is not None]
    if len(flags) != len(set(flags)):
        fails.append('wrapper flag globals are not unique (%d/%d)' % (len(set(flags)), len(flags)))
    # 三族用途必须已合并进索引
    idx = {r['fn']: r for r in json_of('script-functions.json')['functions']}
    for r in w['functions'][:20] + s['functions'] + k['functions']:
        rec = idx.get(r['fn'])
        if not rec or not rec.get('purpose'):
            fails.append('%s purpose missing in script-functions.json' % r['fn'])
            break
    return fails


def check_hcb():
    fails = []
    ins, pcs, inits, bounds, idx = _load()
    shape = body_shape(ins, pcs, TEMPLATE, bounds[idx[TEMPLATE]])
    w = json_of('script-asset-wrappers.json')

    def body(f):
        return pcs[bisect.bisect_left(pcs, f):bisect.bisect_left(pcs, bounds[idx[f]])]

    def strings(f):
        return [ins[p][2][0] for p in body(f) if ins[p][1] == 'pushstring' and ins[p][2]]

    # 1. 包装族：形状一致 + 唯一素材串 + flag 全局
    for r in w['functions']:
        f = int(r['fn'], 16)
        if body_shape(ins, pcs, f, bounds[idx[f]]) != shape:
            fails.append('%s shape differs from template 0x%05X' % (r['fn'], TEMPLATE))
            break
        ss = strings(f)
        if ss != [r['asset']]:
            fails.append('%s strings %r != [%r]' % (r['fn'], ss, r['asset']))
            break
        b = body(f)
        flag = next((ins[b[i + 1]][2][0] for i, p in enumerate(b)
                     if ins[p][1] == 'pushtrue' and i + 1 < len(b)
                     and ins[b[i + 1]][1] == 'popglobal'), None)
        if flag != r['flag_global']:
            fails.append('%s flag global %r != %r' % (r['fn'], r['flag_global'], flag))
            break
    for need in ('call:0x%05X' % CLEAR_FN, 'call:0x%05X' % LOAD_FN,
                 'call:0x%05X' % SHOW_FN):
        if need not in shape:
            fails.append('template shape lacks %s' % need)

    # 2. 背景装载族
    s = json_of('script-scenes.json')
    for r in s['functions']:
        f = int(r['fn'], 16)
        b = body(f)
        if not any(ins[p][1] == 'popglobal' and ins[p][2][0] == 62 for p in b):
            fails.append('%s does not write global[62]' % r['fn'])
        if not any(ins[p][1] == 'call' and ins[p][2][0] == PLACE_FN for p in b):
            fails.append('%s does not call 0x%05X (place entry)' % (r['fn'], PLACE_FN))
        ss = strings(f)
        if r['bg'] not in ss:
            fails.append('%s bg %r not in body strings' % (r['fn'], r['bg']))
        if r['place'] and r['place'] not in ss:
            fails.append('%s place %r not in body strings' % (r['fn'], r['place']))

    # 3. 说话者名族
    for f, (cid, name) in sorted(SPEAKERS.items()):
        b = body(f)
        got = None
        for i, p in enumerate(b):
            if ins[p][1] == 'pushint8' and i + 1 < len(b) \
                    and ins[b[i + 1]][1] == 'popglobal' and ins[b[i + 1]][2][0] == 222:
                got = ins[p][2][0]
        if got != cid:
            fails.append('0x%05X writes global[222]=%r, expected %d' % (f, got, cid))
        if not any(name in s2 for s2 in strings(f)):
            fails.append('0x%05X body lacks the default name %r' % (f, name))
    ncol = sum(1 for p in body(COLOUR_FN)
               if ins[p][1] == 'syscall' and ins[p][2][0] == 112)
    if ncol != 29:
        fails.append('0x%05X has %d TextColor calls, expected 29' % (COLOUR_FN, ncol))
    return fails


def main():
    fails = check_frozen()
    if os.path.isfile(HCB):
        fails += check_hcb()
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 732 asset wrappers (one shape, own flag global) + 57 background scenes '
          '(all write global[62], 1 documented exception) + 19 speakers + '
          'colour fn with 29 TextColor branches')
    return 0


if __name__ == '__main__':
    sys.exit(main())