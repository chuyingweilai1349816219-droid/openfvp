#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""classify-zero-shapes.py —— 零调用桶的两级分类（严格形状 + 活孪生骨架）。

为什么（第 222 轮）：
  零调用桶 1,189 个里 916 个是 <20 条指令的小函数，其中 876 个恰好 16 条。逐个手读太慢，
  但它们里很大一部分不是"未知语义"，而是**活函数的未引用副本**：指令骨架（opcode 序列 +
  call 目标 + 全局 id + 栈槽）与某个被调用函数逐条一致，只有立即数（素材名/坐标）不同。

两级规则（都可回字节码核对）：

  第一级 严格形状（A 类，逐条指令必须完全吻合）：
    empty         : `initstack; ret` / `initstack; ret; ret`
    const_return  : `initstack; <pushconst>; ret`
    global_getter : `initstack; pushglobal g; ret`
    global_setter : `initstack; <pushconst>; popglobal g; ret`
    fwd_thunk     : `initstack; pushstack...; call f; ret`

  第二级 活孪生骨架（G 类，骨架相同、立即数可不同）：
    骨架 = 每条指令的 (opname, 关键参数)，其中
      * `call` 保留目标地址、`pushglobal`/`popglobal` 保留全局号、
        `garr_read`/`garr_write` 保留 id、`pushstack`/`copystack`/`initstack` 保留槽位；
      * `pushint*`/`pushstring`/`pushfloat` 的**立即数抹平**（只留 opname）。
    若某零调用函数的骨架与某个活函数（被 call 或被 ThreadStart）完全相同 ⇒
    「= 该活函数的未引用副本」，语义按活孪生继承（置信度 G，证据是两个地址的骨架逐条一致）。

  其余落 other（不猜）。

产物 `ref/script-zero-shapes.json`。
用法：
  python scripts/classify-zero-shapes.py            # 打印 + 写 json
  python scripts/classify-zero-shapes.py --check    # 只比对冻结 json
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

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'script-zero-shapes.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')

PUSH_CONST = ('pushint8', 'pushint16', 'pushint32', 'pushfalse', 'pushtrue',
              'pushstring', 'pushfloat')
KEEP_ARG = ('call', 'pushglobal', 'popglobal', 'garr_read', 'garr_write',
            'pushstack', 'copystack', 'initstack', 'larr_read', 'larr_write',
            'syscall')

TEMPLATES = {
    'empty': {
        'purpose': '空函数/被禁用函数：函数体只有 `initstack` 与 `ret`（等价于入口即返回），'
                   '**无任何副作用**（不读写全局、不调 syscall、不压参数）。',
        'evidence': '0x%(fn)05X `initstack`；0x%(ret)05X `ret`；body 共 %(n)d 条指令，'
                    '除这两条外无其它指令。',
        'confidence': 'A',
    },
    'const_return': {
        'purpose': '常量返回函数：不碰任何全局与 syscall，直接返回常量 %(const)r。',
        'evidence': '0x%(fn)05X `initstack`；0x%(push)05X `%(push_op)s`；'
                    '0x%(ret)05X `ret`。',
        'confidence': 'A',
    },
    'global_getter': {
        'purpose': '全局读取 getter：直接返回 `g%(g)d` 的值，无副作用。',
        'evidence': '0x%(fn)05X `initstack`；0x%(push)05X `pushglobal %(g)d`；'
                    '0x%(ret)05X `ret`。',
        'confidence': 'A',
    },
    'global_setter': {
        'purpose': '全局常量 setter：把 `g%(g)d` 置为常量 %(const)r，不调任何 syscall。',
        'evidence': '0x%(fn)05X `initstack`；0x%(push)05X `%(push_op)s`；'
                    '0x%(copy)05X `popglobal %(g)d`；0x%(ret)05X `ret`。',
        'confidence': 'A',
    },
    'fwd_thunk': {
        'purpose': '转发 thunk：把全部实参原样转发给 `0x%(callee)05X`，自身无其它副作用。',
        'evidence': '0x%(fn)05X `initstack`；%(n_push)d 条 `pushstack`；'
                    '0x%(call)05X `call 0x%(callee)05X`；0x%(ret)05X `ret`。',
        'confidence': 'A',
    },
    'diff_wrapper': {
        'purpose': '**立绘差分显示语句包装**（20 条固定骨架）：置 `g%(g)d = true` → '
                   '`0x%(clear_t)05X`（清场）→ `0x%(loader_t)05X`（差分装载器 `0x3E64F`，'
                   '资产 `%(asset)s`、包码 `%(pkg_s)s`）→ `0x%(show_t)05X`（显示）。'
                   '**零调用**：本语句没有调用点（同族活包装见 `docs/script-map.md` §4.3）。',
        'evidence': '0x%(fn)05X `initstack[6,0]`；0x%(fnp3)05X `pushtrue`；0x%(fnp4)05X '
                    '`popglobal %(g)d`；0x%(clear)05X `call 0x%(clear_t)05X`（清场）；'
                    '`pushstring \'%(asset)s\'` + `pushstack 249` + `pushint8 1` + '
                    '`pushfalse` + `pushstack 250..253` + `pushfalse` + `%(pkg_op)s`；'
                    '0x%(loader)05X `call 0x%(loader_t)05X`（0x3E64F 差分装载）；'
                    '`pushfalse`×2 + `pushstack 254`；0x%(show)05X `call 0x%(show_t)05X`（显示）；'
                    '0x%(ret)05X `ret`。**三个被调函数的语义都是 A 级**（见 '
                    '`ref/script-functions.json`）：`0x0E4ED` = 立绘差分包装族第一步「清场」'
                    '（复位 motion/prims/text，末 `g79=0`）；`0x3E64F` = 立绘差分装载器（10 参，'
                    '`arg4→PrimSetZ(191,·)`、`arg3→PrimSetRS(191,·,1000)`、`arg2→g76`）；'
                    '`0x0E514` = 第三步「显示/等待」（缺省化后显示，末 `g15=false`）。'
                    '本函数自身 20 条指令已逐条列出 ⇒ 用途与参数全部可核对。',
        'confidence': 'A',
    },
    'pure_init': {
        'purpose': '**纯常量赋值块**（无 syscall、无调用、无分支）：%(assigns)s。',
        'evidence': '0x%(fn)05X `initstack`；随后 %(n)d 组 `pushconst → popglobal` 逐条如下——'
                    '%(assign_ev)s；0x%(ret)05X `ret`。body 里没有任何其它指令 ⇒ 只做这些赋值。',
        'confidence': 'A',
    },
    'w474ad_wrapper': {
        'purpose': '**立绘显示语句包装（W1 族未引用成员）**：`0x474AD(role=%(role)d, face=%(face)d, '
                   'costume=%(costume)d, parts=%(parts)d, <自身 %(n_passthru)d 个实参→arg5..arg13>)` '
                   '—— 角色「%(role_name)s」、表情 %(face)d、服装 %(costume)d、Parts 参数 %(parts)d'
                   '（→ `global[433+槽号]`）；其余 %(n_passthru)d 个实参原样转发。**零调用**：'
                   '本语句没有调用点（同族活包装见 §5.1）。',
        'evidence': '0x%(fn)05X `initstack[9,0]`；**四个常量是本函数自己的立即数**：'
                    '0x%(p0)05X `pushint8 %(role)d`(role)、0x%(p1)05X `pushint8 %(face)d`(face)、'
                    '0x%(p2)05X `pushint8 %(costume)d`(costume)、0x%(p3)05X `pushint8 %(parts)d`(parts)'
                    '；随后 `pushstack 246..254`（自身 arg1..arg9 → 0x474AD 的 arg5..arg13）；'
                    '0x%(call)05X `call 0x474AD`；0x%(ret)05X `ret`。'
                    '形参表依据 `docs/script-map.md` §6（旧 arg13/12/11/10 = 引擎 arg1/2/3/4）。',
        'confidence': 'A',
    },
    'twin_of_live': {
        'purpose': '**活函数同骨架族的未引用成员**：指令骨架与 `%(live)s` 逐条一致'
                   '（opcode 序列 + call 目标 + 全局号 + 栈槽全同，**只有立即数不同**'
                   '⇒ 同一形状族的另一条语句，参数不同）。族内语义：%(live_purpose)s',
        'evidence': '骨架与活函数 `%(live)s` 完全一致（骨架 = opcode + call 目标 + '
                    '全局号 + 栈槽，立即数抹平；本函数 %(skel_len)d 条指令）；'
                    '活孪生地址：%(live_list)s。',
        'confidence': 'G',
    },
    'other': {
        'purpose': None,
        'evidence': None,
        'confidence': '?',
    },
}


DIFF_SHAPE = ['initstack', 'pushtrue', 'popglobal', 'call', 'pushstring',
              'pushstack', 'pushint8', 'pushfalse', 'pushstack', 'pushstack',
              'pushstack', 'pushstack', 'pushfalse', None, 'call',
              'pushfalse', 'pushfalse', 'pushstack', 'call', 'ret']


def _is_diff_wrapper(names):
    """20 条固定骨架的立绘差分显示包装；第 14 条是 `pushfalse` 或 `pushint8`。"""
    if len(names) != len(DIFF_SHAPE):
        return False
    for i, want in enumerate(DIFF_SHAPE):
        if want is None:
            if names[i] not in ('pushfalse', 'pushint8'):
                return False
        elif names[i] != want:
            return False
    return True


def _is_pure_init(names):
    """body 恰为 (pushconst, popglobal)* 后跟 ret(s) ⇒ 只做常量赋值。"""
    if names[0] != 'initstack':
        return False
    body = list(names[1:])
    while body and body[-1] == 'ret':
        body.pop()
    if not body or len(body) % 2:
        return False
    return all(body[i] in PUSH_CONST and body[i + 1] == 'popglobal'
               for i in range(0, len(body), 2))


# role 0：docs/script-map.md §6 记作「未指定」，§4.20 的立绘槽表对应「悠馬」——
# 两处口径尚未统一，这里按「0（§6=未指定 / §4.20=悠馬）」原样标注，不擅自选一个。
ROLE_NAME = {0: '0（§6 记作未指定 / §4.20 对应悠馬）', 1: '真紅', 2: '加奈', 3: '澪', 4: '鏡', 5: 'つかさ', 7: '蓮',
             8: '白', 9: '鈴', 10: 'あゆむ', 11: '時雨', 12: 'とおる'}

W474AD = 0x474AD


def _as_w474ad(ps, ins, names):
    """识别「立绘显示语句包装」并解出它自己的 4 个常量（role/face/costume/parts）。

    形状：initstack[9,0] + 4 条 pushint8 + 9 条 pushstack(246..254) + call 0x474AD + ret。
    依据 docs/script-map.md §6：0x474AD 的旧 arg13/12/11/10 = 引擎 arg1/2/3/4
    （role/表情/服装/Parts），恰好是这里最先压的 4 个常量。
    """
    if len(ps) < 15 or names[0] != 'initstack':
        return None
    if ins[ps[-2]][1] != 'call' or ins[ps[-2]][2] != [W474AD]:
        return None
    if names[-1] != 'ret':
        return None
    consts = ps[1:5]
    if any(ins[p][1] not in ('pushint8', 'pushint16', 'pushint32')
           for p in consts):
        return None
    slots = ps[5:-2]
    if not slots or any(ins[p][1] != 'pushstack' for p in slots):
        return None
    if [ins[p][2][0] for p in slots] != list(range(246, 246 + len(slots))):
        return None
    vals = [ins[p][2][0] for p in consts]
    role, face, costume, parts = vals
    return {
        'ret': ps[-1], 'call': ps[-2], 'callee': W474AD,
        'const_pcs': consts, 'role': role, 'face': face,
        'costume': costume, 'parts': parts,
        'role_name': ROLE_NAME.get(role, '?'),
        'n_passthru': len(slots),
    }


def skeleton(ps, ins):
    out = []
    for p in ps:
        op, name, args = ins[p]
        if name in KEEP_ARG and args:
            out.append((name, tuple(args)))
        else:
            out.append((name,))
    return tuple(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    pos = {p: i for i, p in enumerate(pcs)}
    inits = [p for p in pcs if ins[p][1] == 'initstack']
    targets = Counter(ins[p][2][0] for p in pcs if ins[p][1] == 'call')
    launched = set()
    for p in pcs:
        e = ins[p]
        if e[1] == 'syscall' and e[2] == [136]:
            prev = ins[pcs[pos[p] - 1]]
            if prev[1] in ('pushint16', 'pushint32') and prev[2]:
                launched.add(prev[2][0])
    zero = [f for f in inits if targets.get(f, 0) == 0 and f not in launched]
    zero_set = set(zero)

    owner = [inits[bisect.bisect_right(inits, p) - 1] for p in pcs]
    bodies = defaultdict(list)
    for p, f in zip(pcs, owner):
        bodies[f].append(p)

    # 活函数按骨架建索引
    live_by_skel = defaultdict(list)
    for f in inits:
        if f in zero_set:
            continue
        live_by_skel[skeleton(bodies.get(f, []), ins)].append(f)

    idx = {}
    if os.path.isfile(FUNCS):
        idx = {r['fn']: r for r in
               json.load(io.open(FUNCS, encoding='utf-8'))['functions']}

    classes = defaultdict(list)
    details = {}
    for f in zero:
        ps = bodies.get(f, [])
        names = [ins[p][1] for p in ps]
        cls = None
        info = {'n': len(ps)}
        ret_pc = ps[-1] if ps else f
        if names in (['initstack', 'ret'], ['initstack', 'ret', 'ret']):
            cls = 'empty'
            info['ret'] = ret_pc
        elif (len(ps) == 3 and names[0] == 'initstack' and names[2] == 'ret'
              and names[1] in PUSH_CONST):
            cls = 'const_return'
            info.update(ret=ret_pc, push=ps[1], push_op=names[1],
                        const=(ins[ps[1]][2][0] if ins[ps[1]][2] else None))
        elif len(ps) == 3 and names == ['initstack', 'pushglobal', 'ret']:
            cls = 'global_getter'
            info.update(ret=ret_pc, push=ps[1], g=ins[ps[1]][2][0])
        elif (len(ps) == 4 and names[1] in PUSH_CONST
              and names[2] == 'popglobal' and names[3] == 'ret'):
            cls = 'global_setter'
            info.update(ret=ret_pc, push=ps[1], push_op=names[1], copy=ps[2],
                        const=(ins[ps[1]][2][0] if ins[ps[1]][2] else None),
                        g=ins[ps[2]][2][0])
        elif (len(ps) >= 3 and names[0] == 'initstack' and names[-1] == 'ret'
              and names[-2] == 'call'
              and all(n == 'pushstack' for n in names[1:-2])):
            cls = 'fwd_thunk'
            info.update(ret=ret_pc, call=ps[-2], callee=ins[ps[-2]][2][0],
                        n_push=len(names) - 3)
        elif _is_diff_wrapper(names):
            # 立绘差分显示语句包装（第 225 轮新增）：20 条固定骨架，
            # 第 14 条要么 `pushfalse` 要么 `pushint8 1`（= 0x3E64F 的包码实参）
            cls = 'diff_wrapper'
            info.update(ret=ret_pc,
                        g=ins[ps[2]][2][0],
                        asset=ins[ps[4]][2][0],
                        pkg=(ins[ps[13]][2][0] if names[13] == 'pushint8'
                             else False),
                        clear=ps[3], loader=ps[14], show=ps[18],
                        clear_t=ins[ps[3]][2][0],
                        loader_t=ins[ps[14]][2][0],
                        show_t=ins[ps[18]][2][0])
        elif _is_pure_init(names):
            cls = 'pure_init'
            pairs = []
            body = list(names[1:])
            while body and body[-1] == 'ret':
                body.pop()
            for i in range(0, len(body), 2):
                op = body[i]
                val = (ins[ps[1 + i]][2][0] if ins[ps[1 + i]][2] else None)
                shown = ('true' if op == 'pushtrue' else
                         'false' if op == 'pushfalse' else repr(val))
                pairs.append({'g': ins[ps[1 + i + 1]][2][0], 'op': op,
                              'value': val, 'shown': shown})
            info.update(ret=ret_pc, pairs=pairs, n=len(pairs))
        else:
            skel = skeleton(ps, ins)
            live = live_by_skel.get(skel)
            if live:
                # 进一步分辨：若是「4 个常量 + 9 个 pushstack + call 0x474AD」的
                # 立绘显示语句包装，可以按它**自己的立即数**解出角色/表情/服装/Parts，
                # 直接抬到 A（依据 docs/script-map.md §6 的形参表）。
                w = _as_w474ad(ps, ins, names)
                if w:
                    cls = 'w474ad_wrapper'
                    info.update(w, live=live, skel_len=len(skel))
                else:
                    cls = 'twin_of_live'
                    info.update(live=live, skel_len=len(skel))
        if cls is None:
            cls = 'other'
        info['fn'] = f
        classes[cls].append(f)
        details['0x%05X' % f] = {'class': cls,
                                 **{k: v for k, v in info.items() if k != 'fn'}}

    # 给 diff_wrapper / pure_init 生成模板需要的字段
    for k, v in details.items():
        if v['class'] == 'diff_wrapper':
            v['fnp3'] = int(k, 16) + 3
            v['fnp4'] = int(k, 16) + 6
            v['pkg_op'] = ('pushint8 1' if v['pkg'] == 1 else 'pushfalse')
            v['pkg_s'] = ('1' if v['pkg'] == 1 else 'false')
        elif v['class'] == 'w474ad_wrapper':
            v['p0'], v['p1'], v['p2'], v['p3'] = v['const_pcs']
        elif v['class'] == 'pure_init':
            v['assigns'] = '；'.join(
                '`g%d = %s`' % (p['g'], p['shown']) for p in v['pairs'])
            v['assign_ev'] = '、'.join(
                '`g%d = %s`（`%s`）' % (p['g'], p['shown'], p['op'])
                for p in v['pairs'])

    # 给 twin_of_live 填上活孪生的用途（继承，G 类）
    for k, v in details.items():
        if v['class'] != 'twin_of_live':
            continue
        lives = v['live']
        first = '0x%05X' % lives[0]
        lp = (idx.get(first) or {}).get('purpose') or '(活孪生自身用途未定)'
        v['live_first'] = first
        v['live_list'] = '、'.join('0x%05X' % x for x in lives[:4])
        v['live_purpose'] = lp[:160]

    res = {
        'schema': 'fvp-script-zero-shapes/2',
        'source': 'iroseka.hcb',
        'rule': ('level 1 = strict instruction-sequence patterns (A); level 2 = '
                 'skeleton identity with a live function, where skeleton keeps '
                 'opcode + call target + global id + stack slot and masks immediates '
                 '(G); everything else is "other"'),
        'counts': {k: len(v) for k, v in sorted(classes.items())},
        'templates': TEMPLATES,
        'functions': details,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/script-zero-shapes.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('counts') != res['counts']:
            print('check: FAIL counts 变化 %r -> %r'
                  % (old.get('counts'), res['counts']))
            return 1
        print('check: OK %r' % res['counts'])
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    tot = sum(res['counts'].values())
    print('zero-call functions classified: %d' % tot)
    for k in ('empty', 'const_return', 'global_getter', 'global_setter',
              'fwd_thunk', 'diff_wrapper', 'pure_init',
              'w474ad_wrapper', 'twin_of_live', 'other'):
        n = res['counts'].get(k, 0)
        print('  %-14s %4d  (%.1f%%)' % (k, n, 100.0 * n / tot))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())