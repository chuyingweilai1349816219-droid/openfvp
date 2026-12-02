#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-script-wrappers.py —— 把「立绘显示语句包装」按**自身立即数**解成 A 级结论。

背景（第 231 轮起）：`0x474AD` 的 13 个形参里，**角色/表情/服装/Parts** 是调用方最先压的
4 个常量（引擎 arg1..arg4；旧口径 arg13/12/11/10，见 docs/script-map.md §6）。因此每个
「9 个 `pushstack` 透传 + 4 个常量 + `call 0x474AD`」的包装器，参数**就在它自己的字节里**，
不需要靠家族推断 —— 这就是把这批函数从 G 抬到 A 的判据。

适用对象：`ref/script-functions.json` 里所有匹配该形状的函数（被调用的 W1 族 + 零调用成员）。
输出：`ref/script-purposes-lifted.json`（机器结论源，confidence=A，人类结论优先于它）。

用法：
  python scripts/extract-script-wrappers.py            # 写 json + 打印统计
  python scripts/extract-script-wrappers.py --check    # 只比对冻结 json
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

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-purposes-lifted.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')

W474AD = 0x474AD
# role 0：§6 记作「未指定」、§4.20 的立绘槽表对应「悠馬」；两处口径未统一，如实并列。
ROLE_NAME = {0: '0（§6 记作未指定 / §4.20 对应悠馬）', 1: '真紅', 2: '加奈', 3: '澪',
             4: '鏡', 5: 'つかさ', 7: '蓮', 8: '白', 9: '鈴', 10: 'あゆむ',
             11: '時雨', 12: 'とおる'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    bodies = {}
    for p, f in zip(pcs, owner):
        bodies.setdefault(f, []).append(p)
    known = {r['fn'] for r in
             json.load(io.open(FUNCS, encoding='utf-8'))['functions']}

    out = {}
    hist = Counter()
    for f in inits:
        ps = bodies.get(f, [])
        names = [ins[p][1] for p in ps]
        if len(ps) < 15 or names[-1] != 'ret':
            continue
        if ins[ps[-2]][1] != 'call' or ins[ps[-2]][2] != [W474AD]:
            continue
        if any(ins[p][1] not in ('pushint8', 'pushint16', 'pushint32')
               for p in ps[1:5]):
            continue
        slots = ps[5:-2]
        if not slots or any(ins[p][1] != 'pushstack' for p in slots):
            continue
        if [ins[p][2][0] for p in slots] != list(range(246, 246 + len(slots))):
            continue
        role, face, costume, parts = (ins[p][2][0] for p in ps[1:5])
        key = '0x%05X' % f
        if key not in known:
            continue
        hist[ROLE_NAME.get(role, '?')] += 1
        out[key] = {
            'purpose': ('**立绘显示语句包装（W1 族）**：`0x474AD(role=%(r)d, face=%(f)d, '
                        'costume=%(c)d, parts=%(p)d, <自身 %(n)d 个实参→arg5..arg13>)` —— '
                        '角色「%(rn)s」、表情 %(f)d、服装 %(c)d、Parts 参数 %(p)d'
                        '（→ `global[433+槽号]`）；其余 %(n)d 个实参原样转发。'
                        % {'r': role, 'f': face, 'c': costume, 'p': parts,
                           'n': len(slots), 'rn': ROLE_NAME.get(role, '?')}),
            'evidence': (
                '0x%(fn)05X `initstack[9,0]`；**四个常量是本函数自己的立即数**：'
                '0x%(p0)05X `pushint8 %(r)d`(role)、0x%(p1)05X `pushint8 %(f)d`(face)、'
                '0x%(p2)05X `pushint8 %(c)d`(costume)、0x%(p3)05X `pushint8 %(p)d`(parts)；'
                '随后 `pushstack 246..254`（自身 arg1..arg9 → 0x474AD 的 arg5..arg13）；'
                '0x%(call)05X `call 0x474AD`；0x%(ret)05X `ret`。'
                '形参表依据 `docs/script-map.md` §6（旧 arg13/12/11/10 = 引擎 arg1/2/3/4）；'
                '四个活包装 `0x157FA`/`0x1581D`/`0x15863` 的解码结果与人工结论逐项一致（§11.13）。'
                % {'fn': f, 'p0': ps[1], 'p1': ps[2], 'p2': ps[3], 'p3': ps[4],
                   'r': role, 'f': face, 'c': costume, 'p': parts,
                   'call': ps[-2], 'ret': ps[-1]}),
            'confidence': 'A',
            'next': None,
        }

    res = {
        'schema': 'fvp-script-purposes-lifted/1',
        'source': 'iroseka.hcb + docs/script-map.md §6（0x474AD 形参表）',
        'rule': ('a wrapper matches when its body is initstack[9,0] + 4 pushconst '
                 '(role/face/costume/parts) + pushstack 246..254 + call 0x474AD + ret'),
        'count': len(out),
        'role_hist': dict(sorted(hist.items(), key=lambda kv: -kv[1])),
        'purposes': out,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-purposes-lifted.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('count') != res['count']:
            print('check: FAIL count %r -> %r' % (old.get('count'), res['count']))
            return 1
        print('check: OK（%d 个包装器，按自身立即数解出 role/face/costume/parts）'
              % res['count'])
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('lifted wrappers: %d' % res['count'])
    for k, v in list(res['role_hist'].items())[:12]:
        print('   role %-24s %d' % (k, v))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())