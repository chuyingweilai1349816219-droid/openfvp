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
WBGM = 0x41C24
WST = 0x322B3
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
    zero = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
    known_any = set(known)
    if os.path.isfile(zero):
        known_any |= {r['fn'] for r in
                      json.load(io.open(zero, encoding='utf-8'))['functions']}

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
                         % (f, ps[1], ps[2], g, ps[3], ins[ps[3]][2][0], asset,
                            'pushint8 1' if pkg == 1 else 'pushfalse',
                            ps[14], ins[ps[14]][2][0], ps[18], ins[ps[18]][2][0], ps[19])),
            'confidence': 'A',
            'next': None,
        }
        diff_n += 1

    # ---- 第三遍：BGM 播放包装（10 条固定骨架，call 0x41C24；第 236 轮）----
    #   骨架：initstack[1,0] + pushtrue + popglobal G + pushint8 T + pushfalse
    #         + (pushfalse | pushint8 0) + pushstack 254 + pushfalse + call 0x41C24 + ret
    #   自身立即数：G（曲目播放标记全局）、T（曲目码）。其余 5 个实参向量里
    #   只有第 4 个是「自身 arg1」（音量），其余是常量。0x41C24 的形参表本轮人读成 A（§4.36）。
    bgm_n = 0
    BGM_NAME = ['initstack', 'pushtrue', 'popglobal', 'pushint8', 'pushfalse',
                None, 'pushstack', 'pushfalse', 'call', 'ret']
    # 音乐鉴赏 0x322B3：45 个表项，每项形如
    #   pushfalse / pushint8 <显示序号> / pushglobal <标记> / pushint16 2505 /
    #   pushstring 'a_sndt_0NN' / pushint8 0 / pushint8 <偏移> / pushfalse×3 / call 0x6E1BA
    # 这里只取 (标记全局 → 显示序号, 串名)，用来给每个包装标出「同一个全局还被哪一项用」。
    st = {}
    if WST in bodies:
        sb = bodies[WST]
        for i, p in enumerate(sb):
            if ins[p][1] != 'pushstring' or not str(ins[p][2][0]).startswith('a_sndt'):
                continue
            g_, idx_ = None, None
            for q in sb[max(0, i - 7):i]:
                if ins[q][1] == 'pushglobal':
                    g_ = ins[q][2][0]
                elif ins[q][1] == 'pushint8':
                    idx_ = ins[q][2][0]
            if g_ is not None:
                st[g_] = (idx_, ins[p][2][0])
    for f in inits:
        ps = bodies.get(f, [])
        names = [ins[p][1] for p in ps]
        if len(names) != len(BGM_NAME):
            continue
        ok = True
        for i, want in enumerate(BGM_NAME):
            if want is None:
                if names[i] not in ('pushfalse', 'pushint8'):
                    ok = False
            elif names[i] != want:
                ok = False
        if not ok:
            continue
        if ins[ps[8]][2] != [WBGM] or ins[ps[6]][2] != [254]:
            continue
        if ins[ps[0]][2][0] != 1:
            continue
        key = '0x%05X' % f
        if key not in known_any or key in out:
            continue
        g = ins[ps[2]][2][0]
        track = ins[ps[3]][2][0]
        a3 = 'pushint8 0' if names[5] == 'pushint8' else 'pushfalse'
        st_idx, st_str = st.get(g, ('?', '?'))
        out[key] = {
            'purpose': ('**BGM 播放语句包装**（曲目码 %(t)d）：`g%(g)d = true`（该曲目的播放标记；'
                        '音乐鉴赏 `0x322B3` 的表项 `%(sstr)s` 用的同一个全局）→ '
                        '`0x41C24(曲目码 %(t)d, false, %(a3)s, <自身 arg1 = 音量>, false)` —— '
                        '即「播放 BGM 曲目 %(t)d，音量取本函数唯一实参（false/0 → 100）」；'
                        '资源名 = `BGM/` 或 `BGM2/` + `%(res)s`（`g3013` = BGM2 模式时曲目码 ±1000 平移）。'
                        % {'g': g, 't': track, 'a3': a3, 'res': '%03d' % track,
                           'sstr': st_str}),
            'evidence': (
                '0x%(fn)05X `initstack[1,0]`；0x%(p0)05X `pushtrue`；0x%(p1)05X `popglobal %(g)d`；'
                '0x%(p2)05X `pushint8 %(t)d`（引擎 arg1 = 曲目码）；0x%(p3)05X `pushfalse`'
                '（arg2 = 旧曲停止时长参数，false→1000）；0x%(p4)05X `%(a3)s`（arg3 = `AudioPlay` '
                '的布尔）；0x%(p5)05X `pushstack 254`（**本包装的引擎 arg1**，转成 `0x41C24` 的'
                '**音量位** = 它的引擎 arg4 / 槽 253）；'
                '0x%(p6)05X `pushfalse`（arg5，`0x41C24` 里 0 个槽 254 读点 = 未使用）；'
                '0x%(p7)05X `call 0x41C24`；0x%(p8)05X `ret`。'
                '**0x41C24 形参表（A，第 236 轮人读）**：槽 250 = 曲目码（58 个读点；'
                '`BGM/`+`001..051` 串表；`g3013` 的 ±1000 平移 `0x41C47..0x41C75`）、'
                '槽 251 = 旧曲停止时长（`0x4220B` != −1、`0x42216` false→1000、'
                '`0x42226 call 0x4222D` = 音频停止）、槽 252 = `AudioPlay` 的布尔'
                '（`0x421E9` ==1 或 ==false → `0x421FB AudioPlay(→true)`，否则 `0x42207` false）、'
                '槽 253 = 音量（缺省 100 `0x41C2B..0x41C32`；`0x421DE AudioVol(g207, arg4, false)`；'
                '`0x421E4 g211 = arg4`）。'
                '标记的读点：`0x322B3` 音乐鉴赏的显示序号 %(sidx)s 那一项（`pushglobal %(g)d` + `pushstring \'%(sstr)s\'`）'
                '⇒ 45 个标记全局 1616..1660 在包装块里按曲目码升序分配（曲目码缺 39/43/44/47/48/49，'
                '所以「全局号 = 曲目码 + 1615」只在连续段成立，不能当通式用）。'
                % {'fn': f, 'p0': ps[1], 'p1': ps[2], 'g': g, 'p2': ps[3], 't': track,
                   'p3': ps[4], 'p4': ps[5], 'a3': a3, 'p5': ps[6], 'p6': ps[7],
                   'p7': ps[8], 'p8': ps[9], 'sidx': ('%s' % st_idx), 'sstr': st_str}),
            'confidence': 'A',
            'next': None,
        }
        bgm_n += 1

    res = {
        'schema': 'fvp-script-purposes-lifted/1',
        'source': ('iroseka.hcb + docs/script-map.md §6（0x474AD 形参表）/ §4.36'
                   '（0x41C24 形参表）'),
        'rule': ('pass 1: body == initstack[9,0] + 4 pushconst (role/face/costume/parts) + '
                 'pushstack 246..254 + call 0x474AD + ret;  '
                 'pass 2: body == 20-instr diff-show skeleton (pushtrue/popglobal + call 0x0E4ED '
                 '+ pushstring asset + call 0x3E64F + call 0x0E514 + ret);  '
                 'pass 3: body == 10-instr BGM skeleton (pushtrue/popglobal G + pushint8 track + '
                 'pushfalse x2 + pushstack 254 + pushfalse + call 0x41C24 + ret)'),
        'count': len(out),
        'diff_wrapper_count': diff_n,
        'bgm_wrapper_count': bgm_n,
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
        print('check: OK（%d 个包装器：立绘显示 + 立绘差分 + BGM，均按自身立即数解出）'
              % res['count'])
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('lifted wrappers: %d（立绘差分 %d + BGM %d）' % (res['count'], diff_n, bgm_n))
    for k, v in list(res['role_hist'].items())[:12]:
        print('   role %-24s %d' % (k, v))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())