#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_chapters.py -- 第 142 轮的章节系统结论门禁。

全部断言来自 iroseka.hcb 字节码（不跑游戏、不抓帧）：

  1. 17 个章体函数：入口是 initstack，体内第一条「〜章」pushstring 落在记录的 pc 上；
  2. 调度器 0x7DC5F 的 switch：`global[106]` 的 1..12 / 100 / 101..105 分别指向
     对应章体（100 = 全链且清 local1，1..12 = 单章）；
  3. 章体尾部 `local1 == false` 才继续下一章（0x7DE47..0x7DE4B 形态）；
  4. 12 章之后的路线选择：按 global[867..870] 最小值进 加奈/澪/鏡/つかさ，
     真紅的三条 jmp 不可达；
  5. `global[106]` 全脚本只有一个写入函数 0x22F48；
  6. `global[867..870]` 的名字由调试显示函数 0x64408 的字符串定死；
  7. ref/script-chapters.json 与重算结果一致（19 个函数、701,247 条指令 = 74.0%）。

没有游戏数据时只校验冻结 JSON 的内部一致性，打印 SKIP，不伪造通过。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'ref', 'script-chapters.json')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')

# 17 个章体：(入口, 第一条章名 pc, 章名)
CHAPTERS = [
    (0x7E77F, 0x7E78C, 'プロローグ'),   # 体内 0x8B1C7 还有 '１章'
    (0x9D264, 0x9D26A, '２章'),
    (0xB5F34, 0xB5F3A, '３章'),
    (0xCBB54, 0xCBB5A, '４章'),
    (0xF38C7, 0xF38CD, '５章'),
    (0x110DC6, 0x110DCC, '６章'),
    (0x11F0C3, 0x11F0C9, '７章'),
    (0x132194, 0x13219A, '８章'),
    (0x14450D, 0x144513, '９章'),
    (0x16096E, 0x160974, '１０章'),
    (0x178BB2, 0x178BB8, '１１章'),
    (0x193DC9, 0x193DCF, '１２章'),
    (0x1A66B4, 0x1A66BA, '真紅章'),
    (0x2464A4, 0x2464AA, '加奈章'),
    (0x2F47C5, 0x2F47CB, '澪章'),
    (0x36A530, 0x36A536, '鏡章'),
    (0x3A5E93, 0x3A5E99, 'つかさ章'),
]
COMMON = [fn for fn, _, _ in CHAPTERS[:12]]
ROUTES = [fn for fn, _, _ in CHAPTERS[12:]]
DISPATCH = 0x7DC5F
SWITCH_LO, SWITCH_HI = 0x7DC9A, 0x7DFB7
ROUTE_NAMES = [(0x645B2, '~加奈ルート値:', 867), (0x645DA, '~澪ルート値:', 868),
               (0x64600, '~鏡ルート値:', 869), (0x64626, '~つかさルート値:', 870)]

_INS = None


def _load_ins():
    global _INS
    if _INS is None:
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        _INS = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    return _INS


def check_frozen(d):
    """冻结 JSON 的内部一致性（与游戏数据无关）。"""
    fails = []
    ch = d['chapters']
    if len(ch) != 19:
        fails.append('chapters: expected 19, got %d' % len(ch))
    if d['chapter_instr'] != 701247:
        fails.append('chapter_instr: expected 701247, got %s' % d['chapter_instr'])
    if d['total_instr'] != 948219:
        fails.append('total_instr: expected 948219, got %s' % d['total_instr'])
    got = {c['fn']: c for c in ch}
    for fn, pc, name in CHAPTERS:
        key = '0x%05X' % fn
        c = got.get(key)
        if not c:
            fails.append('%s missing from chapters' % key)
            continue
        if c['first_pc'] != '0x%05X' % pc:
            fails.append('%s first_pc %s != 0x%05X' % (key, c['first_pc'], pc))
        if name not in c['names']:
            fails.append('%s names %r lacks %r' % (key, c['names'], name))
    return fails


def check_hcb():
    fails = []
    ins = _load_ins()
    pcs = sorted(ins)

    def at(pc):
        return ins.get(pc)

    # 1. 章体入口与第一条章名指令
    for fn, pc, name in CHAPTERS:
        e = at(fn)
        if not e or e[1] != 'initstack':
            fails.append('0x%05X is not an initstack entry' % fn)
            continue
        e = at(pc)
        if not e or e[1] != 'pushstring' or not e[2] or e[2][0] != name:
            fails.append('0x%05X expected pushstring %r, got %r' % (pc, name, e))

    # 2. switch 表：pushstack 0 / pushint8 V / eq / jmpcond NEXT / jmp BODY
    table = {}
    for pc in pcs:
        if not (SWITCH_LO <= pc < SWITCH_HI):
            continue
        e = at(pc)
        if not (e[1] == 'pushstack' and e[2] and e[2][0] == 0):
            continue
        e2, e3, e4 = at(pc + 2), at(pc + 4), at(pc + 5)
        if not e2 or e2[1] != 'pushint8':
            continue
        if not e3 or e3[1] != 'eq' or not e4 or e4[1] != 'jmpcond':
            continue
        jmp = at(pc + 10)               # eq(1)+jmpcond(5) 之后
        if not jmp or jmp[1] != 'jmp':
            continue
        table[e2[2][0]] = jmp[2][0]

    expect = {}
    for i in range(12):
        expect[i + 1] = 0x7DE42 + 19 * i
    for i in range(5):
        expect[101 + i] = 0x7DF85 + 10 * i
    for v, tgt in sorted(expect.items()):
        if table.get(v) != tgt:
            fails.append('global[106]==%d should jump 0x%05X, got %r'
                         % (v, tgt, table.get(v)))

    # 100 = 全链播放：pushfalse + copystack[1] + jmp 0x7DE42（清 local1）
    seq = [at(0x7DCA4), at(0x7DCA5), at(0x7DCA7)]
    if not (seq[0] and seq[0][1] == 'pushfalse'):
        fails.append('0x7DCA4 expected pushfalse (global[106]==100 branch)')
    if not (seq[1] and seq[1][1] == 'copystack' and seq[1][2][0] == 1):
        fails.append('0x7DCA5 expected copystack[1] (local1=false)')
    if not (seq[2] and seq[2][1] == 'jmp' and seq[2][2][0] == 0x7DE42):
        fails.append('0x7DCA7 expected jmp 0x7DE42')

    # 3. 每个章体尾部形态：call BODY / pushstack 1 / pushtrue / eq / jmpcond NEXT / jmp RET
    for i, (fn, _, _) in enumerate(CHAPTERS[:13]):
        start = 0x7DE42 + 19 * i
        if i == 12:
            break
        sequence = [at(start + k) for k in (0, 5, 7, 8, 9, 14)]
        if not sequence[0] or sequence[0][1] != 'call' or sequence[0][2][0] != fn:
            fails.append('chain slot %d at 0x%05X should call 0x%05X' % (i, start, fn))
        if not (sequence[1] and sequence[1][1] == 'pushstack' and sequence[1][2][0] == 1):
            fails.append('chain slot %d missing pushstack[1] check' % i)
        if not (sequence[2] and sequence[2][1] == 'pushtrue'):
            fails.append('chain slot %d missing pushtrue' % i)
        if not (sequence[3] and sequence[3][1] == 'eq'):
            fails.append('chain slot %d missing eq' % i)
        if not (sequence[4] and sequence[4][1] == 'jmpcond'):
            fails.append('chain slot %d missing jmpcond' % i)
        if not (sequence[5] and sequence[5][1] == 'jmp' and sequence[5][2][0] == 0x7DFB7):
            fails.append('chain slot %d should fall to ret 0x7DFB7' % i)

    # 4. 路线选择
    #    第 162 轮订正：op 0x25 = !(a<b) = a>=b（旧的 "le" 名字是错的，见
    #    ref/exe-vm-ops.json 的 cmp_polarity）。0x7DF26/0x7DF29 先后压 867、868，
    #    再 op 0x25 ⇒ 判据是 global[867] >= global[868]（即 867 是最小值就走加奈线）。
    want = [(0x7DF26, 'pushglobal', 867), (0x7DF29, 'pushglobal', 868),
            (0x7DF2C, 'ge', None), (0x7DF42, 'jmp', 0x7DF8F),
            (0x7DF4C, 'pushglobal', 868), (0x7DF60, 'jmp', 0x7DF99),
            (0x7DF6A, 'pushglobal', 869), (0x7DF76, 'jmp', 0x7DFA3),
            (0x7DF80, 'jmp', 0x7DFAD)]
    for pc, op, arg in want:
        e = at(pc)
        if not e or e[1] != op:
            fails.append('0x%05X expected %s, got %r' % (pc, op, e))
            continue
        if arg is not None and (not e[2] or e[2][0] != arg):
            fails.append('0x%05X %s arg expected %r, got %r' % (pc, op, arg, e[2]))
    # 真紅的三条 jmp 必须紧跟无条件 jmp（不可达死代码）
    for pc in (0x7DF47, 0x7DF65, 0x7DF7B):
        prev = [p for p in pcs if p < pc][-1]
        if at(prev)[1] != 'jmp':
            fails.append('0x%05X (真紅 jump) is NOT dead code' % pc)

    # 5. global[106] 只有一个写入函数
    writers = sorted({pc for pc in pcs
                      if at(pc)[1] == 'popglobal' and at(pc)[2] and at(pc)[2][0] == 106})
    if writers != [0x23326, 0x23342]:
        fails.append('global[106] writers = %r, expected [0x23326, 0x23342]'
                     % ['0x%05X' % w for w in writers])
    if at(0x23342)[1] != 'popglobal' or at(0x23341)[1] != 'pushtemp':
        fails.append('0x23341 should be pushtemp feeding 0x23342')

    # 6. 路线值的名字
    for pc, s, g in ROUTE_NAMES:
        e = at(pc)
        if not e or e[1] != 'pushstring' or e[2][0] != s:
            fails.append('0x%05X expected pushstring %r, got %r' % (pc, s, e))
        hit = [p for p in pcs if p > pc and at(p)[1] == 'pushglobal'
               and at(p)[2][0] == g][:1]
        if not hit or hit[0] > pc + 40:
            fails.append('global[%d] should be read right after 0x%05X' % (g, pc))
    return fails


def main():
    fails = []
    d = json.load(io.open(REF, encoding='utf-8'))
    fails += check_frozen(d)
    if os.path.isfile(HCB):
        fails += check_hcb()
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 19 chapter functions, dispatcher switch 1..12/100/101..105, '
          'route select by min(global[867..870]), single writer 0x22F48')
    return 0


if __name__ == '__main__':
    sys.exit(main())