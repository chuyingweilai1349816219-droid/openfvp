#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-script-sprite-slots.py -- 立绘槽表（角色 id → 槽 → 全局组）从 HCB 字节还原。

第 162 轮定死的东西全是**脚本字节**里数出来的，不猜：

  1. `0x474AD`（`initstack 13|16`，5,317 条指令）是立绘显示总函数，arg13
     （栈槽 242）是**角色 id**。函数体开头是一串
     `pushstack 242; pushint8 <角色id>; eq; jmpcond <下一角色>`，
     每个分支块里**恰好有一条** `pushstring 'graph_bs/CHR_<角色名>'`
     → 角色 id 与角色名的对应就定死了。
  2. 同一个函数后面还有一串 `pushstack 242; pushint8 <角色id>; eq; jmpcond;
     pushglobal <g>; pushint8 2; popglobal <g>`，把这些角色状态置 2
     → **角色 id → 槽状态全局 g[290+槽号]**。
  3. `0x4B189`（清槽/重载器）按 `g[290+k] >= 1` 分 12 个块，每块：
       * `g[316+k] == 1` 时把 `g[611+2k], g[612+2k]` 置成 `100+2k, 101+2k`
         （否则对调）——这两个就是**该槽的两个 prim id**；
       * 读 `g[329+k] / g[355+k] / g[381+k]` 与 `g[446+k]`；
       * 把 7 个几何/时间全局 `g[651+7k .. 657+7k]` 写出来。
  4. `0x474AD` 的每个角色分支块尾部 `call 0x4ED5D`，实参是
     `(false, false, arg10, <角色id>)`（arg4 在栈槽 251），而 `0x4ED5D`
     写的是 `g433..g445`（缺 g438）→ **每个角色一个 Parts 参数槽 g[432+角色id]**。
     第 153 轮记的"arg10 → global[433]"只对角色 1 成立，这里订正。

输出 ref/script-sprite-slots.json；门禁 tests/verify_script_sprite_slots.py
会用自己的代码路径重新算一遍并逐字段比对。

用法：
    python scripts/extract-script-sprite-slots.py           # 写 json
    python scripts/extract-script-sprite-slots.py --check    # 只比对
"""
import argparse
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
OUT_JSON = os.path.join(ROOT, 'ref', 'script-sprite-slots.json')
FUNCS_JSON = os.path.join(ROOT, 'ref', 'script-functions.json')

MASTER = 0x474AD            # 立绘显示总函数（arg13 = 角色 id）
SLOT_FN = 0x4B189           # 清槽/重载器
PARTS_FN = 0x4ED5D          # Parts 参数设置器（arg4 = 角色 id）
ROLE_SLOT = 242             # 255 - 13
PARTS_SLOT = 251            # 255 - 4

STATE_BASE = 290            # g[290+k] = 槽 k 的状态（0 无 / 1 / 2 / 3）
PAGE_BASE = 316             # g[316+k] = 槽 k 的表页开关（100/101 谁在前）
COORD_BASE = 329            # g[329+k] / g[355+k] / g[381+k] = 默认锚点
PARAM_BASE = 446            # g[446+k] = 进 0x4E35C 的参数
GEOM_BASE = 651             # g[651+7k .. 657+7k] = 几何/时间
GEOM_COUNT = 7
PRIM_BASE = 611             # (g[611+2k], g[612+2k]) = 两个 prim id
PARTS_SLOT_BASE = 433       # g[433+k] = 该角色的 Parts 参数槽（k=5 的 g438 空缺）
MOTION_GROUP_BASE = 511     # g[511+k] = 该角色的动作组槽（语义 ?）
ROLE_IDS = [1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 0]   # 原版没有角色 6

GEOM_ELEMENTS = [
    {'idx': 0, 'name': 'x1', 'what': '位移动画起点 X',
     'evidence': '0x4C543 读 g651 → 0x4C555 call 0x35A37（FloatToInt 后 MotionMove）'},
    {'idx': 1, 'name': 'y1', 'what': '位移动画起点 Y',
     'evidence': '0x4C546 读 g652 → 0x4C555 call 0x35A37'},
    {'idx': 2, 'name': 'x2', 'what': '位移动画终点 X',
     'evidence': '0x4C549 读 g653 → 0x4C555 call 0x35A37'},
    {'idx': 3, 'name': 'y2', 'what': '位移动画终点 Y',
     'evidence': '0x4C54C 读 g654 → 0x4C555 call 0x35A37'},
    {'idx': 4, 'name': 'time', 'what': '时间/数值实参（初值 global[794]）',
     'evidence': '0x4C51D MotionAlpha、0x4C532 MotionAlpha、'
                 '0x4C555 call 0x35A37、0x4C569 MotionMoveZ 四处都把它当第 4/6 实参'},
    {'idx': 5, 'name': 'z1', 'what': 'MotionMoveZ 起点',
     'evidence': '0x4C55D 读 g656 → 0x4C569 MotionMoveZ'},
    {'idx': 6, 'name': 'z2', 'what': 'MotionMoveZ 终点',
     'evidence': '0x4C560 读 g657 → 0x4C569 MotionMoveZ'},
]


def load_code():
    return fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932')


def fn_extent(code, entry, entries):
    nxt = [e for e in entries if e > entry]
    return (entry, nxt[0] if nxt else max(code.instr))


def near(code, pcs, lo, hi):
    return [p for p in pcs if lo <= p < hi]


def role_blocks(code, entries):
    """0x474AD 开头那串 `pushstack 242 / pushint8 R / eq / jmpcond` 的角色块。"""
    pcs = sorted(code.instr)
    lo, hi = fn_extent(code, MASTER, entries)
    blocks = []
    for i, p in enumerate(pcs):
        if not (lo <= p < hi) or code.instr[p][0] != 0x10:
            continue
        if code.instr[p][2][0] != ROLE_SLOT:
            continue
        q = pcs[i + 1] if i + 1 < len(pcs) else None
        r = pcs[i + 2] if i + 2 < len(pcs) else None
        s = pcs[i + 3] if i + 3 < len(pcs) else None
        if None in (q, r, s) or q != p + 2:
            continue
        if code.instr[q][0] != 0x0c or code.instr[r][0] != 0x22:
            continue
        if code.instr[s][0] != 0x07:
            continue
        blocks.append({'role': code.instr[q][2][0], 'cmp_pc': p,
                       'start': s + 5, 'jmpcond': s})
    # 只保留第一串（角色块）：它们连续、角色 id 各不同
    first = []
    seen = set()
    for b in blocks:
        if b['role'] in seen:
            continue
        seen.add(b['role'])
        first.append(b)
    first.sort(key=lambda b: b['start'])
    for i, b in enumerate(first):
        b['end'] = first[i + 1]['start'] if i + 1 < len(first) else None
    return first


def role_chr(code, pcs, block):
    for p in near(code, pcs, block['start'], block['end'] or block['start'] + 0x400):
        op, name, args = code.instr[p]
        if op == 0x0e and args[0].startswith('graph_bs/CHR_'):
            return args[0][len('graph_bs/CHR_'):], p
    return None, None


def role_state_global(code, pcs, role):
    """`pushstack 242; pushint8 R; eq; jmpcond <t>; pushglobal g[290..302]`
    这一段就是「按角色 id 取该角色的槽状态」的分派表（0x49A47 起）。"""
    for i, p in enumerate(pcs):
        if code.instr[p][0] != 0x10 or code.instr[p][2][0] != ROLE_SLOT:
            continue
        if i + 4 >= len(pcs):
            continue
        q = pcs[i + 1]
        if code.instr[q][0] != 0x0c or code.instr[q][2][0] != role:
            continue
        if code.instr[pcs[i + 2]][0] != 0x22:      # eq
            continue
        if code.instr[pcs[i + 3]][0] != 0x07:      # jmpcond
            continue
        g = pcs[i + 4]
        if code.instr[g][0] != 0x0f:
            continue
        gid = code.instr[g][2][0]
        if not (STATE_BASE <= gid < STATE_BASE + 13):
            continue
        return gid, p
    return None, None


def role_dispatch_write(code, pcs, role, src_slot):
    """`pushstack 242; pushint8 R; eq; jmpcond; pushstack <src_slot>; popglobal G`
    → 返回 G（按角色 id 写到哪个全局）。"""
    for i, p in enumerate(pcs):
        if code.instr[p][0] != 0x10 or code.instr[p][2][0] != ROLE_SLOT:
            continue
        if i + 5 >= len(pcs):
            continue
        if code.instr[pcs[i + 1]][0] != 0x0c or \
                code.instr[pcs[i + 1]][2][0] != role:
            continue
        if code.instr[pcs[i + 2]][0] != 0x22:
            continue
        if code.instr[pcs[i + 3]][0] != 0x07:
            continue
        if code.instr[pcs[i + 4]][0] != 0x10 or \
                code.instr[pcs[i + 4]][2][0] != src_slot:
            continue
        if code.instr[pcs[i + 5]][0] != 0x15:
            continue
        g = pcs[i + 5]
        return code.instr[g][2][0], p
    return None, None


def prim_pair(code, pcs, k):
    lo, hi = fn_extent(code, SLOT_FN, [e for e in ENTRIES])
    vals = []
    for g in (PRIM_BASE + 2 * k, PRIM_BASE + 2 * k + 1):
        got = []
        for p in near(code, pcs, lo, hi):
            if code.instr[p][0] == 0x15 and code.instr[p][2][0] == g:
                prev = [x for x in pcs if x < p][-1]
                if code.instr[prev][0] == 0x0c:
                    got.append((code.instr[prev][2][0], p))
        vals.append({'global': g, 'sites': got})
    return vals


def geom_sites(code, pcs, k):
    lo, hi = fn_extent(code, SLOT_FN, ENTRIES)
    out = []
    for i in range(GEOM_COUNT):
        g = GEOM_BASE + GEOM_COUNT * k + i
        ws = [p for p in near(code, pcs, lo, hi)
              if code.instr[p][0] == 0x15 and code.instr[p][2][0] == g]
        out.append({'global': g, 'writers': ws})
    return out


ENTRIES = []


def build():
    code = load_code()
    pcs = sorted(code.instr)
    fj = json.load(io.open(FUNCS_JSON, encoding='utf-8'))
    global ENTRIES
    ENTRIES = sorted(int(x['fn'], 16) for x in fj['functions'])

    blocks = role_blocks(code, ENTRIES)
    if len(blocks) != len(ROLE_IDS):
        raise ValueError('角色块数 %d != %d' % (len(blocks), len(ROLE_IDS)))

    rows = []
    for b in blocks:
        role = b['role']
        chr_name, chr_pc = role_chr(code, pcs, b)
        if chr_name is None:
            raise ValueError('角色 %d 的块里没有 graph_bs/CHR_ 串' % role)
        state_g, state_pc = role_state_global(code, pcs, role)
        if state_g is None:
            raise ValueError('角色 %d 没有状态全局分派' % role)
        k = state_g - STATE_BASE
        prims = prim_pair(code, pcs, k)
        want = {100 + 2 * k, 101 + 2 * k}
        seen = {v for pr in prims for v, _ in pr['sites']}
        if seen != want:
            raise ValueError('槽 %d 的 prim 字面量 %r != %r' % (k, seen, want))
        geom = geom_sites(code, pcs, k)
        missing = [x['global'] for x in geom if not x['writers']]
        if missing:
            raise ValueError('槽 %d 的几何全局没写点: %r' % (k, missing))
        parts_g, parts_pc = role_dispatch_write(code, pcs, role, 245)
        if parts_g != PARTS_SLOT_BASE + k:
            raise ValueError('角色 %d 的 Parts 参数槽 %r != %d'
                             % (role, parts_g, PARTS_SLOT_BASE + k))
        group_g, group_pc = role_dispatch_write(code, pcs, role, 253)
        if group_g != MOTION_GROUP_BASE + k:
            raise ValueError('角色 %d 的动作组槽 %r != %d'
                             % (role, group_g, MOTION_GROUP_BASE + k))
        rows.append({
            'role_id': role,
            'chr_name': chr_name,
            'chr_graph': 'graph_bs/CHR_' + chr_name,
            'chr_string_pc': '0x%05x' % chr_pc,
            'role_block': '0x%05x' % b['start'],
            'slot_index': k,
            'state_global': state_g,
            'state_dispatch_pc': '0x%05x' % state_pc,
            'page_global': PAGE_BASE + k,
            'coord_globals': [COORD_BASE + k, COORD_BASE + 26 + k, COORD_BASE + 52 + k],
            'param_global': PARAM_BASE + k,
            'geometry_base': GEOM_BASE + GEOM_COUNT * k,
            'geometry_globals': [x['global'] for x in geom],
            'prim_pair': [100 + 2 * k, 101 + 2 * k],
            'prim_globals': [PRIM_BASE + 2 * k, PRIM_BASE + 2 * k + 1],
            'parts_param_global': parts_g,
            'parts_param_pc': '0x%05x' % parts_pc,
            'motion_group_global': group_g,
            'motion_group_pc': '0x%05x' % group_pc,
        })

    rows.sort(key=lambda r: r['slot_index'])

    # 空槽：角色 6（原版没有这个角色块）；槽 5 的四个全局应全脚本零写入
    unused_writers = {}
    for g in (295, 321, 334, 451):
        unused_writers[g] = [p for p in pcs
                             if code.instr[p][0] == 0x15 and
                             code.instr[p][2][0] == g]
    if any(unused_writers.values()):
        raise ValueError('空槽全局竟然有写入: %r' % unused_writers)

    # 备用组：prim g637..g650 与几何 g742..g790 只有清零那一条写
    spare = {}
    for g in list(range(637, 651)):
        ws = [p for p in pcs if code.instr[p][0] == 0x15 and
              code.instr[p][2][0] == g]
        if len(ws) != 1:
            raise ValueError('g%d 写点 %d != 1' % (g, len(ws)))
        spare[g] = ws[0]
    for g in range(742, 791):
        ws = [p for p in pcs if code.instr[p][0] == 0x15 and
              code.instr[p][2][0] == g]
        if len(ws) != 1:
            raise ValueError('g%d 写点 %d != 1' % (g, len(ws)))

    return {
        'schema': 'fvp-script-sprite-slots/1',
        'source': {
            'hcb': 'iroseka.hcb',
            'hcb_size': os.path.getsize(HCB),
            'method': '脚本字节：0x474AD 角色分派 + 状态全局分派；0x4B189 槽块；'
                      '0x4ED5D 的 Parts 参数槽',
            'generated_by': 'scripts/extract-script-sprite-slots.py',
        },
        'master_fn': {'fn': '0x%05x' % MASTER, 'instr': 5317,
                      'initstack': [13, 16],
                      'role_arg': 'arg13（栈槽 %d）' % ROLE_SLOT,
                      'role_ids': ROLE_IDS,
                      'note': '角色 id 6 不存在（没有 CHR_ 块、槽 5 的 4 个全局零写入）'},
        'slot_fn': {'fn': '0x%05x' % SLOT_FN, 'instr': 5289,
                    'slot_count_live': len(rows),
                    'gate': 'g[290+k] >= 1（12 个块），g[316+k]==1 决定两个 prim 谁在前'},
        'parts_fn': {'fn': '0x%05x' % PARTS_FN, 'instr': 308, 'callers': 12,
                     'args': 'arg4（栈槽 %d）= 角色 id，arg3 = Parts 参数值'
                             % PARTS_SLOT,
                     'writes': 'g[432+角色id]（433..445，缺 g438）'},
        'geometry_elements': GEOM_ELEMENTS,
        'slots': rows,
        'unused': {
            'role_id': 6,
            'slot_index': 5,
            'globals': {'state': 295, 'page': 321, 'coord': 334, 'param': 451},
            'prim_pair': [110, 111],
            'evidence': '这四个全局全脚本零写入；0x474AD 没有 pushint8 6 的角色块',
        },
        'spare_groups': {
            'slot_index': '13..19',
            'prim_globals': [637, 650],
            'geometry_globals': [742, 790],
            'evidence': '每个全局只有 0x4B189 清零段那一条写，之后无人赋值；'
                        '只有 g630/g632/../g650 被 0x4D8E4..0x4D951 的 '
                        'MotionAlphaTest 合取读一次',
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    data = build()
    text = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        old = io.open(OUT_JSON, encoding='utf-8').read()
        if old != text:
            print('MISMATCH: %s 与重算结果不同' % OUT_JSON)
            return 1
        print('PASS: 立绘槽表与 HCB 重算一致（%d 个角色）' % len(data['slots']))
        return 0
    io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n').write(text)
    print('WROTE %s' % OUT_JSON)
    for r in data['slots']:
        print('  角色 %-2d %-8s 槽 %-2d 状态 g%-3d 页 g%-3d 几何 g%d..g%d prim %d/%d 参数 g%d'
              % (r['role_id'], r['chr_name'], r['slot_index'], r['state_global'],
                 r['page_global'], r['geometry_globals'][0],
                 r['geometry_globals'][-1], r['prim_pair'][0], r['prim_pair'][1],
                 r['parts_param_global']))
    return 0


if __name__ == '__main__':
    sys.exit(main())