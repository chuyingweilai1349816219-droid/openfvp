#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_sprite_anim.py -- 第 164–165 轮的结论门禁（背景特效线程 / 退场切换器）。

全部断言来自 iroseka.hcb 字节码：

  1. `0x4AC89`（退场切换器）：`initstack 2|0`；12 个 `pushstack 253; pushint8 V; eq; jmpcond`
     分支（V = 角色 id 1,2,3,4,5,7,8,9,10,11,0,12），每支固定四步：
     `pushint8 3 → popglobal 290+k`、`pushfalse → popglobal 563+k`、
     `pushstack 254 → popglobal 446+k`、`g[316+k]==1 ? 0 : 1 → popglobal 316+k`。
  2. `0x43EDE`（背景特效线程）：`initstack 0|14`；每角色分支把
     `g[459+4k]/g[460+4k]/g[461+4k]/g[462+4k]` 抄进 local0..3、`g[381+k]`→local4、
     `g[355+k]`→local5、`g[511+k]`→local6；帧号映射三组（6..10 / 23..27 / 28..32，else 8/25/30）；
     换帧 `call 0x2354B(505, bu_effect1_*, 帧, false)`；坐标/属性
     `call 0x35D14(505,local0,local1)`、`PrimSetZ(505,local10)`、
     `PrimSetRS(505,local3,local11)`、`PrimSetAlpha(505,0)`。

缺 HCB 时只校验冻结 JSON 里的用途文本，打印 SKIP。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'ref', 'script-functions.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

EXIT_FN = 0x4AC89
EFFECT_FN = 0x43EDE
# (角色 id, 槽号 k)：角色 6 不存在，所以 7 号角色从槽 6 开始；角色 0 → 槽 11、12 → 槽 12
ROLE_SLOTS = [(1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (7, 6),
              (8, 7), (9, 8), (10, 9), (11, 10), (0, 11), (12, 12)]
# 背景特效线程只有 10 个 g839 分支：角色 10（あゆむ）与 11（時雨）没有
EFFECT_ROLES = [(1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (7, 6),
                (8, 7), (0, 11), (9, 8), (12, 12)]
EFFECT_MISSING = [10, 11]
BLOCKS = {1: 0x4ACAB, 2: 0x4ACEB, 3: 0x4AD2B, 4: 0x4AD6B, 5: 0x4ADAB,
          7: 0x4ADEB, 8: 0x4AE2B, 9: 0x4AE6B, 10: 0x4AEAB, 11: 0x4AEEB,
          0: 0x4AF2B, 12: 0x4AF6B}
FRAMES = [(0, [6, 7, 8, 9, 10], 8), (1, [23, 24, 25, 26, 27], 25),
          (2, [28, 29, 30, 31, 32], 30)]

fails = []


def check(cond, msg):
    print(('  ok    ' if cond else '  FAIL  ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def load():
    sys.path.insert(0, os.path.join(ROOT, 'ref'))
    import fvm_ref
    return fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr


def verify_frozen():
    d = json.load(io.open(REF, encoding='utf-8'))
    by = {x['fn'].lower(): x for x in d['functions']}
    for fn, want in (('0x4ac89', ('立绘退场切换器', 'A')),
                     ('0x43ede', ('背景特效线程', 'A')),
                     ('0x3e64f', ('立绘差分装载器', 'A'))):
        r = by.get(fn) or {}
        p = r.get('purpose') or ''
        check(want[0] in p, '%s 用途含「%s」' % (fn, want[0]))
        check(r.get('purpose_confidence') == want[1],
              '%s 置信度 = %s（实际 %r）' % (fn, want[1], r.get('purpose_confidence')))
        check(bool(r.get('purpose_evidence')), '%s 有证据串' % fn)
    return by


def verify_hcb(ins):
    pcs = sorted(ins)

    def at(pc):
        return ins.get(pc)

    print('== 1. 0x4AC89 退场切换器')
    e = at(EXIT_FN)
    check(e and e[0] == 0x01 and e[2] == [2, 0],
          '0x4AC89: initstack[2,0]（实际 %r）' % (e,))
    check(at(0x4AC95)[0] == 0x0C and at(0x4AC95)[2][0] == 0,
          'arg1 == false → 0（0x4AC95 pushint8 0）')
    check(at(0x4AC99)[0] == 0x0C and at(0x4AC9C)[0] == 0x02 and
          at(0x4AC9C)[2][0] == 0x37217,
          '进入时 call 0x37217(0,false)（0x4AC9C）')
    for role, k in ROLE_SLOTS:
        start = BLOCKS[role]
        # 块内偏移（字节）：+0 pushint8 3、+2 popglobal 290+k、+5 pushfalse、
        # +6 popglobal 563+k、+9 pushstack 254、+11 pushfalse、+12 neq、
        # +13 jmpcond、+18 pushstack 254、+20 popglobal 446+k、+23 pushglobal 316+k
        check(at(start)[0] == 0x0C and at(start)[2][0] == 3 and
              at(start + 2)[0] == 0x15 and at(start + 2)[2][0] == 290 + k,
              '角色 %-2d（槽 %d）：0x%05X pushint8 3 → popglobal %d'
              % (role, k, start, 290 + k))
        check(at(start + 5)[0] == 0x08 and at(start + 6)[0] == 0x15 and
              at(start + 6)[2][0] == 563 + k,
              '角色 %-2d：pushfalse → popglobal %d（显示标志清掉）' % (role, 563 + k))
        check(at(start + 9)[0] == 0x10 and at(start + 9)[2][0] == 254 and
              at(start + 12)[0] == 0x23 and
              at(start + 18)[0] == 0x10 and at(start + 18)[2][0] == 254 and
              at(start + 20)[0] == 0x15 and at(start + 20)[2][0] == 446 + k,
              '角色 %-2d：arg1 != false → popglobal %d（方向码）' % (role, 446 + k))
        check(at(start + 23)[0] == 0x0F and at(start + 23)[2][0] == 316 + k,
              '角色 %-2d：接着读 g%d 决定表页翻转' % (role, 316 + k))
        # 翻转：g==1 ? 0 : 1 → popglobal 316+k
        flip = [p for p in pcs if start < p < start + 60 and at(p)[0] == 0x15
                and at(p)[2][0] == 316 + k]
        check(len(flip) == 2, '角色 %-2d：两条写 g%d 的路径（翻转的两支）'
              % (role, 316 + k))
    check(at(0x4AF9C)[0] == 0x04, '0x4AF9C ret')

    print('== 2. 0x43EDE 背景特效线程')
    e = at(EFFECT_FN)
    check(e and e[0] == 0x01 and e[2] == [0, 14],
          '0x43EDE: initstack[0,14]（实际 %r）' % (e,))
    # 分派：`pushglobal 839; pushint8 <角色 id>`，共 10 支
    sites = {}
    for i, p in enumerate(pcs):
        if not (EFFECT_FN <= p < 0x45400) or i < 1:
            continue
        if at(p)[0] == 0x0C:
            prev = pcs[i - 1]
            if at(prev)[0] == 0x0F and at(prev)[2][0] == 839:
                sites[at(p)[2][0]] = p
    check(sorted(sites) == sorted(x for x, _ in EFFECT_ROLES),
          'g839 分派值 = 10 个角色 id（实际 %s）' % sorted(sites))
    for role in EFFECT_MISSING:
        check(role not in sites,
              '角色 %d 没有特效分支（落到缺省值 local0=%d）' % (role, -35))
    for role, k in EFFECT_ROLES:
        base = 459 + 4 * k
        reads = {at(p)[2][0] for p in pcs
                 if EFFECT_FN <= p < 0x45400 and at(p)[0] == 0x0F
                 and base <= at(p)[2][0] <= base + 3}
        check(len(reads) >= 3,
              '角色 %-2d：基向量 g%d..g%d 至少三个分量被读（实际 %s）'
              % (role, base, base + 3, sorted(reads)))
    angle = [p for p in pcs if EFFECT_FN <= p < 0x45400 and at(p)[0] == 0x0F
             and at(p)[2][0] == 462]
    check(bool(angle), '0x43EDE 里读到 g462（角色 1 分支 = 角度分量）')

    # 帧号映射三组：计数 0..4 → 帧号，else → 默认帧号
    for group, frames, dflt in FRAMES:
        for i, fr in enumerate(frames):
            hit = [p for p in pcs if 0x441C0 <= p < 0x44320
                   and at(p)[0] == 0x0C and at(p)[2][0] == fr
                   and at(p + 2)[0] == 0x16 and at(p + 2)[2][0] == 7]
            check(bool(hit), '组 %d 计数 %d：pushint8 %d → copystack 7（帧号）'
                  % (group, i, fr))
        hit = [p for p in pcs if 0x441C0 <= p < 0x44320
               and at(p)[0] == 0x0C and at(p)[2][0] == dflt
               and at(p + 2)[0] == 0x16 and at(p + 2)[2][0] == 7]
        check(bool(hit), '组 %d 的缺省帧号 %d' % (group, dflt))

    # 换帧 / 坐标 / 属性
    call = [p for p in pcs if 0x44300 <= p < 0x44450 and at(p)[0] == 0x02
            and at(p)[2][0] == 0x2354B]
    check(len(call) >= 3, '至少 3 处 call 0x2354B(505, bu_effect*, 帧, false)'
          '（实际 %d）' % len(call))
    strs = {at(p)[2][0] for p in pcs
            if 0x44300 <= p < 0x44450 and at(p)[0] == 0x0E}
    for s in ('bu_effect1_F_1', 'bu_effect1_N_1', 'bu_effect1_L_1'):
        check(s in strs, '素材串 %s 出现在换帧支里' % s)
    check(at(0x443E2)[0] == 0x02 and at(0x443E2)[2][0] == 0x35D14,
          '0x443E2 call 0x35D14(505, local0, local1) = PrimSetXY 包装')
    check(at(0x443D6)[0] == 0x02 and at(0x443D6)[2][0] == 0x35AB7,
          '0x443D6 call 0x35AB7(505, local8, local9, false) = PrimSetOP + 坐标换算')
    for pc, sid, name in ((0x443EC, 91, 'PrimSetZ(505, local10)'),
                          (0x443F6, 82, 'PrimSetRS(505, local3, local11)'),
                          (0x443FE, 77, 'PrimSetAlpha(505, 0)')):
        check(at(pc)[0] == 0x03 and at(pc)[2][0] == sid,
              '0x%05X syscall %d = %s' % (pc, sid, name))



    print('== 3. 0x3E64F 的 arg1 = 资源包选择码（graph_vis / vis1 / vis2）')
    e = at(0x3E64F)
    check(e and e[0] == 0x01 and e[2] == [10, 0],
          '0x3E64F: initstack[10,0]（实际 %r）' % (e,))
    check(at(0x3E89C)[0] == 0x10 and at(0x3E89C)[2][0] == 254,
          '0x3E89C pushstack 254 = arg1')
    check(at(0x3E89E)[0] == 0x0C and at(0x3E89E)[2][0] == 1 and
          at(0x3E8A0)[0] == 0x22,
          'arg1 == 1 的比较（0x3E89E pushint8 1 / 0x3E8A0 eq）')
    for pc, s in ((0x3E8A6, 'graph_vis1/'), (0x3E8C8, 'graph_vis2/'),
                  (0x3E8E0, 'graph_vis/')):
        check(at(pc)[0] == 0x0E and at(pc)[2][0] == s,
              '0x%05X pushstring %r（包前缀）' % (pc, s))
    check(at(0x3E8B6)[0] == 0x1A and at(0x3E8B7)[0] == 0x16 and
          at(0x3E8B7)[2][0] == 245,
          '前缀 + arg10 → copystack 245（拼资源名）')

    print('== 4. g[563+k] = 「该槽已刷新/已着色」标志')
    check(at(0x4B61D)[0] == 0x09 and at(0x4B61E)[0] == 0x15 and
          at(0x4B61E)[2][0] == 563,
          '0x4B61D pushtrue → popglobal 563（槽块里置 true）')
    check(at(0x4C4A9)[0] == 0x0F and at(0x4C4A9)[2][0] == 563 and
          at(0x4C4AC)[0] == 0x08 and at(0x4C4AD)[0] == 0x22,
          '0x4C4A9 读 g563 与 false 比（只在没刷新过时才补 RGB）')
    for pc, g in ((0x4C4C1, 524), (0x4C4C4, 525), (0x4C4C7, 526)):
        check(at(pc)[0] == 0x0F and at(pc)[2][0] == g,
              '0x%05X 读 g%d（RGB 三色）' % (pc, g))
    check(at(0x4C4CA)[0] == 0x03 and at(0x4C4CA)[2][0] == 23,
          '0x4C4CA syscall 23 = GraphRGB(prim, g524, g525, g526)')
    check(at(0x4C4DC)[0] == 0x03 and at(0x4C4DC)[2][0] == 70,
          '0x4C4DC syscall 70 = PartsRGB(prim, g524, g525, g526)')
    check(at(0x4DCC0)[0] == 0x08 and at(0x4DCC1)[0] == 0x15 and
          at(0x4DCC1)[2][0] == 563,
          '0x4DCC1 pushfalse → popglobal 563（重载段清 false）')

    print('== 5. UI 收起链：0x23804 / 0x3F389 / 0x3F436 / g28 / g53')
    check(at(0x23822)[0] == 0x03 and at(0x23822)[2][0] == 79,
          '0x23822 syscall 79 = PrimSetDraw(prim, draw)')
    check(at(0x2381E)[0] == 0x10 and at(0x2381E)[2][0] == 253 and
          at(0x23820)[0] == 0x10 and at(0x23820)[2][0] == 254,
          '0x2381E/0x23820：先压 prim(arg2) 再压 draw(arg1)')
    check(at(0x3F40B)[0] == 0x03 and at(0x3F40B)[2][0] == 42,
          '0x3F40B syscall 42 = MotionAlpha（0x3F389 的淡入淡出内核）')
    check(at(0x3F419)[0] == 0x03 and at(0x3F419)[2][0] == 44,
          '0x3F419 syscall 44 = MotionAlphaTest（轮询）')
    check(at(0x3F3E9)[0] == 0x09 and at(0x3F3EA)[0] == 0x15 and
          at(0x3F3EA)[2][0] == 1312,
          '0x3F3E9 g1312 = true（播放标志）')
    check(at(0x3F495)[0] == 0x02 and at(0x3F495)[2][0] == 0x35A37,
          '0x3F495 call 0x35A37（FloatToInt + MotionMove 8 参包装）')
    check(at(0x3F46B)[0] == 0x10 and at(0x3F46B)[2][0] == 254,
          '0x3F46B arg1(slot254) 与 −1 比较（位移动画的特殊值）')
    # g28：22 个说话者函数各写 1；g53：只有 0x37217 两个写点
    w28 = [p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == 28]
    r28 = [p for p in pcs if at(p)[0] == 0x0F and at(p)[2][0] == 28]
    check(len(w28) == 22, 'g28 有 22 个写点（说话者名前面板）实际 %d' % len(w28))
    check(r28 == [0x37293], 'g28 唯一读者 = 0x37293（0x37217 内）实际 %r'
          % ['0x%05X' % p for p in r28[:3]])
    w53 = sorted(p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == 53)
    check(w53 == [0x37347, 0x373FA], 'g53 只有两个写点，都在 0x37217：%r'
          % ['0x%05X' % p for p in w53])

    print('== 6. Motion 执行器族五兄弟（统一骨架）')
    FAMILY = [(0x3F389, 0x3F40B, 42, 0x3F419, 44, 'MotionAlpha'),
              (0x3F436, 0x3F495, 0x35A37, 0x3F4A5, 50, 'MotionMove'),
              (0x3F4C2, 0x3F513, 57, 0x3F521, 59, 'MotionMoveZ'),
              (0x3F5BE, 0x3F60F, 51, 0x3F61D, 53, 'MotionMoveR'),
              (0x3F53E, 0x3F593, 54, 0x3F5A1, 56, 'MotionMoveS2')]
    for fn, launch_pc, launch, test_pc, test_id, name in FAMILY:
        e = at(fn)
        check(bool(e) and e[0] == 0x01, '0x%05X 以 initstack 开头' % fn)
        if launch == 0x35A37:
            check(at(launch_pc)[0] == 0x02 and at(launch_pc)[2][0] == launch,
                  '0x%05X call 0x35A37（FloatToInt + MotionMove）' % launch_pc)
        else:
            check(at(launch_pc)[0] == 0x03 and at(launch_pc)[2][0] == launch,
                  '0x%05X syscall %d = %s' % (launch_pc, launch, name))
        check(at(test_pc)[0] == 0x03 and at(test_pc)[2][0] == test_id,
              '0x%05X syscall %d = %sTest' % (test_pc, test_id, name))
        # 门控 g1551 / g245 在同一函数体内
        gate = [p for p in pcs if fn <= p < fn + 0x120
                and at(p)[0] == 0x0F and at(p)[2][0] == 1551]
        check(bool(gate), '0x%05X 门控读 g1551' % fn)
    # ThreadNext 让出线程
    tn = [p for p in (0x3F42A, 0x3F4B6, 0x3F532, 0x3F5B2) if at(p)[0] == 0x02
          and at(p)[2][0] == 0x23827]
    check(len(tn) == 4, '四个执行器用 call 0x23827（ThreadNext）让出线程（实际 %d）'
          % len(tn))

    print('== 7. 动画跳过门控：g1551 / g245 / g91')
    w1551 = sorted(p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == 1551)
    check(w1551 == [0x25F29, 0x6CE87],
          'g1551 两个写点 = 选项 setter(0x25F29) + 默认回填(0x6CE87)：%r'
          % ['0x%05X' % p for p in w1551])
    check(at(0x6CE84)[0] == 0x0F and at(0x6CE84)[2][0] == 943 and
          at(0x6CE87)[0] == 0x15 and at(0x6CE87)[2][0] == 1551,
          '0x6CE84/0x6CE87：g943 → g1551（默认值回填）')
    w245 = sorted(p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == 245)
    check(w245 == [0x2395E, 0x23967],
          'g245 只有两个写点（0x2395E true / 0x23967 false）实际 %r'
          % ['0x%05X' % p for p in w245])
    # 这两个写者所在的小函数零引用
    for fn, tgt in ((0x2395A, 0x2395E), (0x23963, 0x23967)):
        refs = [p for p in pcs
                if (at(p)[0] == 0x02 and at(p)[2][0] == fn) or
                   (at(p)[0] in (0x0A, 0x0B, 0x0C) and at(p)[2][0] == fn)]
        check(not refs, '0x%05X（写 g245 的小函数）零引用（实际 %d 处）'
              % (fn, len(refs)))
    w91 = sorted(p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == 91)
    check(w91 == [0x38B67, 0x3923E, 0x392A6, 0x39D1C],
          'g91 四个写点：%r' % ['0x%05X' % p for p in w91])

    print('== 8. g91 = 章节过场（eyecatch）闩锁')
    w91 = sorted(p for p in pcs if at(p)[0] == 0x15 and at(p)[2][0] == 91)
    check(w91 == [0x38B67, 0x3923E, 0x392A6, 0x39D1C],
          'g91 四个写点：%r' % ['0x%05X' % p for p in w91])
    for pc in w91:
        prev = [p for p in pcs if p < pc][-1]
        check(at(prev)[0] == 0x09, '0x%05X 前置是 pushtrue（只置 true，无清点）' % pc)
    # 写点归属：0x38B67/0x3923E 在 0x38B22；0x392A6/0x39D1C 在 0x39254
    import json as _json
    fj = _json.load(io.open(os.path.join(ROOT, 'ref', 'script-functions.json'),
                            encoding='utf-8'))
    ent = sorted(int(x['fn'], 16) for x in fj['functions'])
    owners = [max(e for e in ent if e <= pc) for pc in w91]
    check(owners == [0x38B22, 0x38B22, 0x39254, 0x39254],
          'g91 写点归属 = [0x38B22, 0x38B22, 0x39254, 0x39254]（实际 %r）'
          % ['0x%05X' % o for o in owners])

def main():
    verify_frozen()
    if os.path.isfile(HCB):
        verify_hcb(load())
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 0x4AC89 退场四步（状态/标志/方向码/表页翻转）+ 0x43EDE 基向量与帧映射')
    return 0


if __name__ == '__main__':
    sys.exit(main())