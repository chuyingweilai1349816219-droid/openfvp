#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_sprite_slots.py -- 第 162 轮「立绘槽表」结论门禁。

结论（全部来自 iroseka.hcb 字节，不跑游戏、不看截图）：

  角色 id（0x474AD 的 arg13 / 栈槽 242）→ 槽号 k → 一整组全局
    g[290+k]      槽状态（0 无 / 1 / 2 / 3）
    g[316+k]      两个 prim 的前后顺序（1 → 100 在前，0 / 其它 → 101 在前）
    g[329+k] / g[355+k] / g[381+k]   默认锚点（0x474AD 里 arg2/arg3/arg4 缺省时读）
    g[446+k]      → 0x4E35C 的参数
    g[651+7k .. 657+7k]  几何/时间七元组（x1,y1,x2,y2,time,z1,z2）
    prim (100+2k, 101+2k) → g[611+2k], g[612+2k]
    g[433+k]      Parts 参数槽（0x474AD 把 arg10 写这里）
    g[511+k]      动作组槽（语义 ?，下一步读 0x43F23 起的 reader）

  角色 id 6 不存在：0x474AD 里没有 CHR_ 块，槽 5 的 g295/g321/g334/g451 全脚本零写入。
  槽 13..19 是备用组：prim g637..g650、几何 g742..g790 只有清零那一条写。

缺 iroseka.hcb 时只校验冻结 JSON 自身的一致性（打印 SKIP，不伪造通过）。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'ref', 'script-sprite-slots.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

# 期望值：把表本身写死一份，JSON 与 HCB 两边都必须与它一致
WANT = [
    # role, chr,         k,  state, page, coord,param, geom,  prim_a, prim_b, parts, group
    (1,  '真紅',      0,  290, 316, 329, 446, 651, 100, 101, 433, 511),
    (2,  '加奈',      1,  291, 317, 330, 447, 658, 102, 103, 434, 512),
    (3,  '澪',        2,  292, 318, 331, 448, 665, 104, 105, 435, 513),
    (4,  '鏡',        3,  293, 319, 332, 449, 672, 106, 107, 436, 514),
    (5,  'つかさ',    4,  294, 320, 333, 450, 679, 108, 109, 437, 515),
    (7,  '蓮',        6,  296, 322, 335, 452, 693, 112, 113, 439, 517),
    (8,  '白',        7,  297, 323, 336, 453, 700, 114, 115, 440, 518),
    (9,  '鈴',        8,  298, 324, 337, 454, 707, 116, 117, 441, 519),
    (10, 'あゆむ',    9,  299, 325, 338, 455, 714, 118, 119, 442, 520),
    (11, '時雨',      10, 300, 326, 339, 456, 721, 120, 121, 443, 521),
    (0,  '悠馬',      11, 301, 327, 340, 457, 728, 122, 123, 444, 522),
    (12, 'とおる',    12, 302, 328, 341, 458, 735, 124, 125, 445, 523),
]
MASTER = 0x474AD
SLOT_FN = 0x4B189
ROLE_SLOT = 242
UNUSED_GLOBALS = (295, 321, 334, 451)
SPARE_PRIM = (637, 650)
SPARE_GEOM = (742, 790)


def check_frozen(d):
    fails = []
    if d.get('schema') != 'fvp-script-sprite-slots/1':
        fails.append('schema 不是 fvp-script-sprite-slots/1')
    mf = d.get('master_fn') or {}
    if mf.get('fn') != '0x474ad':
        fails.append('master_fn.fn = %r' % mf.get('fn'))
    if mf.get('initstack') != [13, 16]:
        fails.append('master_fn.initstack = %r（应为 13|16）' % mf.get('initstack'))
    if sorted(mf.get('role_ids') or []) != sorted(w[0] for w in WANT):
        fails.append('role_ids 与 12 个角色不符：%r' % mf.get('role_ids'))
    if 6 in (mf.get('role_ids') or []):
        fails.append('role_ids 里不该有 6（原版没有角色 6）')
    rows = {(r.get('role_id'), r.get('chr_name')): r for r in d.get('slots') or []}
    if len(rows) != len(WANT):
        fails.append('slots 条数 %d != 12' % len(rows))
    for role, chr_name, k, st, page, coord, param, geom, pa, pb, parts, group in WANT:
        r = rows.get((role, chr_name))
        if r is None:
            fails.append('缺行：角色 %d %s' % (role, chr_name))
            continue
        want = {
            'slot_index': k, 'state_global': st, 'page_global': page,
            'param_global': param, 'geometry_base': geom,
            'parts_param_global': parts, 'motion_group_global': group,
            'prim_pair': [pa, pb],
            'prim_globals': [611 + 2 * k, 612 + 2 * k],
            'coord_globals': [coord, coord + 26, coord + 52],
            'chr_graph': 'graph_bs/CHR_' + chr_name,
        }
        for key, val in want.items():
            if r.get(key) != val:
                fails.append('角色 %d %s 的 %s = %r，应为 %r'
                             % (role, chr_name, key, r.get(key), val))
        if r.get('geometry_globals') != list(range(geom, geom + 7)):
            fails.append('角色 %d 的 geometry_globals = %r'
                         % (role, r.get('geometry_globals')))
    un = d.get('unused') or {}
    if un.get('role_id') != 6 or un.get('slot_index') != 5:
        fails.append('unused 应记角色 6 / 槽 5')
    if sorted(un.get('globals', {}).values()) != sorted(UNUSED_GLOBALS):
        fails.append('unused.globals = %r' % un.get('globals'))
    sp = d.get('spare_groups') or {}
    if sp.get('prim_globals') != list(SPARE_PRIM) or \
            sp.get('geometry_globals') != list(SPARE_GEOM):
        fails.append('spare_groups 范围和预期不符：%r' % sp)
    elems = d.get('geometry_elements') or []
    if [e.get('name') for e in elems] != ['x1', 'y1', 'x2', 'y2', 'time', 'z1', 'z2']:
        fails.append('geometry_elements = %r' % [e.get('name') for e in elems])
    if not all(e.get('evidence', '').startswith('0x4C') for e in elems):
        fails.append('geometry_elements 的每条都要带 0x4Cxxx 的读者地址')
    return fails


def load_ins():
    sys.path.insert(0, os.path.join(ROOT, 'ref'))
    import fvm_ref
    return fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr


def check_hcb(d):
    fails = []
    ins = load_ins()
    pcs = sorted(ins)

    def at(pc):
        return ins.get(pc)

    def prev_of(pc):
        lo = [p for p in pcs if p < pc]
        return at(lo[-1]) if lo else None

    rows = {r['role_id']: r for r in d['slots']}
    for role, chr_name, k, st, page, coord, param, geom, pa, pb, parts, group in WANT:
        r = rows[role]
        # 1) 角色块里的 graph_bs/CHR_<名字> 串
        pc = int(r['chr_string_pc'], 16)
        e = at(pc)
        if not e or e[0] != 0x0E or e[2][0] != 'graph_bs/CHR_' + chr_name:
            fails.append('0x%05X 不是 pushstring graph_bs/CHR_%s（实际 %r）'
                         % (pc, chr_name, e))
        # 2) 角色 → 槽状态全局的分派：pushstack 242(2B) pushint8 R(2B) eq(1B)
        #    jmpcond(5B) pushglobal g
        spc = int(r['state_dispatch_pc'], 16)
        s0, s1, s2, s3, s4 = (at(spc + off) for off in (0, 2, 4, 5, 10))
        if not s0 or s0[0] != 0x10 or s0[2][0] != ROLE_SLOT:
            fails.append('角色 %d 的状态分派 0x%05X 不是 pushstack 242' % (role, spc))
        if not s1 or s1[0] != 0x0C or s1[2][0] != role:
            fails.append('角色 %d 的状态分派 0x%05X 不是 pushint8 %d' % (role, spc, role))
        if not s2 or s2[0] != 0x22:
            fails.append('角色 %d 的状态分派 0x%05X 缺 eq' % (role, spc))
        if not s3 or s3[0] != 0x07:
            fails.append('角色 %d 的状态分派 0x%05X 缺 jmpcond' % (role, spc))
        if not s4 or s4[0] != 0x0F or s4[2][0] != st:
            fails.append('角色 %d 的状态分派没读到 g%d（实际 %r）' % (role, st, s4))
        # 3) prim 字面量：g[611+2k] / g[612+2k] 被 pushint8 pa/pb 赋值
        seen = set()
        for g in (611 + 2 * k, 612 + 2 * k):
            sites = [p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == g]
            for s in sites:
                pv = prev_of(s)
                if pv and pv[0] == 0x0C:
                    seen.add(pv[2][0])
        if seen != {pa, pb}:
            fails.append('槽 %d 的 prim 字面量 %r != {%d,%d}' % (k, seen, pa, pb))
        # 4) 几何七元组每个都有写点
        for g in range(geom, geom + 7):
            if not [p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == g]:
                fails.append('槽 %d 的 g%d 没有写点' % (k, g))
        # 5) 分派写入的 Parts 参数槽 / 动作组槽
        for want_g in (parts, group):
            if not [p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == want_g]:
                fails.append('g%d 没有写点（角色 %d）' % (want_g, role))

    # 6) 空槽全局零写入
    for g in UNUSED_GLOBALS:
        ws = [p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == g]
        if ws:
            fails.append('空槽 g%d 竟然有写点 %r' % (g, ws[:3]))
    # 7) 备用组：每个全局只有一条写（清零段），且都在 0x4B189 体内
    for g in list(range(SPARE_PRIM[0], SPARE_PRIM[1] + 1)) + \
            list(range(SPARE_GEOM[0], SPARE_GEOM[1] + 1)):
        ws = [p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == g]
        if len(ws) != 1:
            fails.append('备用 g%d 的写点数 %d != 1' % (g, len(ws)))
        elif not (SLOT_FN <= ws[0] < 0x4E35C):
            fails.append('备用 g%d 的写点 0x%05X 不在 0x4B189 体内' % (g, ws[0]))
    # 8) 0x474AD 里没有角色 6 的块
    for i, p in enumerate(pcs):
        if at(p)[0] != 0x10 or at(p)[2][0] != ROLE_SLOT:
            continue
        if i + 1 < len(pcs) and at(pcs[i + 1])[0] == 0x0C and \
                at(pcs[i + 1])[2][0] == 6:
            fails.append('0x474AD 里出现了 pushint8 6 的角色块 @0x%05X' % p)
    return fails


def main():
    fails = []
    if not os.path.isfile(REF):
        print('verify_script_sprite_slots: FAIL missing %s' % REF)
        return 1
    d = json.load(io.open(REF, encoding='utf-8'))
    fails += check_frozen(d)
    if os.path.isfile(HCB):
        fails += check_hcb(d)
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 12 个立绘槽（角色 id → 槽 k → g[290+k]/g[316+k]/g[329+k]/'
          'g[446+k]/g[651+7k..657+7k]/prim 100+2k,101+2k/g[433+k]/g[511+k]）；'
          '角色 6 与槽 5 空缺，槽 13..19 为备用组')
    return 0


if __name__ == '__main__':
    sys.exit(main())