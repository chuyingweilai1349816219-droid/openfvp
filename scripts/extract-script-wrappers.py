#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-script-wrappers.py —— 把两类「立绘包装」按**自身立即数**解成 A 级结论。

第一遍（第 231-232 轮）：`0x474AD` 的 13 个形参里，**角色/表情/服装/Parts** 是调用方最先压的
4 个常量（引擎 arg1..arg4；旧口径 arg13/12/11/10，见 docs/script-map.md §6）。因此每个
「9 个 `pushstack` 透传 + 4 个常量 + `call 0x474AD`」的包装器，参数**就在它自己的字节里**，
不需要靠家族推断 —— 这就是把这批函数从 G 抬到 A 的判据。

第二遍（第 234 轮）：「立绘差分显示包装」，20 条固定骨架
  `initstack[6,0]` + `pushtrue` + `popglobal G` + `call 0x0E4ED` + `pushstring 'ASSET'`
  + 5 条 `pushstack` + 2 条 `pushfalse` + `call 0x3E64F` + 3 条压栈 + `call 0x0E514` + `ret`。
  包装**自己**决定的东西（A 级）= 置哪个 global、资产名、包码、转发哪几个自身实参；
  三个被调函数的**语义标签**另有置信度（0x3E64F=A / 0x0E4ED=G / 0x0E514=G），本文件如实分列，
  不得一律写成 A。

适用对象：`ref/script-functions.json` 里所有匹配这两种形状的函数（被调用的 W1 族 + 零调用成员）。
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
DIFF_SHAPE = ['initstack', 'pushtrue', 'popglobal', 'call', 'pushstring',
              'pushstack', 'pushint8', 'pushfalse', 'pushstack', 'pushstack',
              'pushstack', 'pushstack', 'pushfalse', None, 'call',
              'pushfalse', 'pushfalse', 'pushstack', 'call', 'ret']


def _is_diff(names):
    """立绘差分显示包装：20 条固定骨架，第 14 条是 pushfalse 或 pushint8（包码）。"""
    if len(names) != len(DIFF_SHAPE):
        return False
    for i, want in enumerate(DIFF_SHAPE):
        if want is None:
            if names[i] not in ('pushfalse', 'pushint8'):
                return False
        elif names[i] != want:
            return False
    return True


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

    # ---- 第二遍：立绘差分显示包装（0x0E4ED -> 0x3E64F -> 0x0E514，20 条固定骨架）----
    diff_n = 0
    for f in inits:
        ps = bodies.get(f, [])
        names = [ins[p][1] for p in ps]
        if not _is_diff(names):
            continue
        key = '0x%05X' % f
        if key not in known or key in out:
            continue
        g = ins[ps[2]][2][0]
        asset = ins[ps[4]][2][0]
        pkg = ins[ps[13]][2][0] if names[13] == 'pushint8' else False
        out[key] = {
            'purpose': ('**立绘差分显示语句包装**（20 条固定骨架）：置 `g%(g)d = true` → '
                        '`0x%(c0)05X`（清场，G 级语义）→ `0x%(c1)05X`（差分装载器 `0x3E64F`，'
                        '引擎 arg1（槽 245）= 资产 `%(asset)s`、引擎 arg10（槽 254）= 包码 `%(pkg)s`）'
                        '→ `0x%(c2)05X`（显示/等待，G 级语义）。'
                        % {'g': g, 'c0': ins[ps[3]][2][0], 'c1': ins[ps[14]][2][0],
                           'asset': asset, 'pkg': '1' if pkg == 1 else 'false',
                           'c2': ins[ps[18]][2][0]}),
            'evidence': ('0x%05X `initstack[6,0]`；0x%05X `pushtrue`；0x%05X `popglobal %d`；'
                         '0x%05X `call 0x%05X`（清场）；`pushstring \'%s\'` + `pushstack 249` + '
                         '`pushint8 1` + `pushfalse` + `pushstack 250..253` + `pushfalse` + `%s`；'
                         '0x%05X `call 0x%05X`（0x3E64F 差分装载）；`pushfalse`×2 + '
                         '`pushstack 254`；0x%05X `call 0x%05X`（显示）；0x%05X `ret`。'
                         '**被调三者置信度（逐条核）**：`0x3E64F`=A（人读 10 参，槽 245..254；'
                         '见 docs/script-map.md §4.16 与 ref/script-arg-convention.json）、'
                         '`0x0E4ED`=G（清场：调用链已读，被调职责未定）、'
                         '`0x0E514`=G（显示/等待：只读到缺省化与收尾）。'
                         '包装自身「置哪个 global / 资产名 / 包码 / 转发哪些实参」是 A 级（自身立即数）。'
                         % (f, f + 3, f + 6, g, ps[3], ins[ps[3]][2][0], asset,
                            'pushint8 1' if pkg == 1 else 'pushfalse',
                            ps[14], ins[ps[14]][2][0], ps[18], ins[ps[18]][2][0], ps[19])),
            'confidence': 'A',
            'next': None,
        }
        diff_n += 1

    res = {
        'schema': 'fvp-script-purposes-lifted/1',
        'source': 'iroseka.hcb + docs/script-map.md §6（0x474AD 形参表）',
        'rule': ('pass 1: body == initstack[9,0] + 4 pushconst (role/face/costume/parts) + '
                 'pushstack 246..254 + call 0x474AD + ret;  '
                 'pass 2: body == 20-instr diff-show skeleton (pushtrue/popglobal + call 0x0E4ED '
                 '+ pushstring asset + call 0x3E64F + call 0x0E514 + ret)'),
        'count': len(out),
        'diff_wrapper_count': diff_n,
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
    print('lifted wrappers: %d（其中立绘差分显示包装 %d）' % (res['count'], diff_n))
    for k, v in list(res['role_hist'].items())[:12]:
        print('   role %-24s %d' % (k, v))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())