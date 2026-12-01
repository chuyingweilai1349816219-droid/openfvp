#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_menu_confirm.py -- 钉住系统菜单的**确认机制**（ref/script-menu-confirm.json）。

第 118 轮静态分析结论（全部来自 iroseka.hcb 字节码，不跑游戏、不抓帧）：

  1. `global[153]` 是**高亮项编号 1..8**（0 = 无）。第 117 轮记成「悬停索引 0..7」是错的。
  2. 确认门 = `(InputGetDown & (bit1|bit3)) && global[153]==k && global[155]!=true`，
     每项一个门（0x55E69 / 0x55F30 / 0x55FFA / 0x5612D / 0x56214 / 0x562DE /
     0x563C5 / 0x564A9）。第 3 项另并入 `(bit0 && global[155]==false)`。
  3. 按下后有按下动画 `0x56D16`（8 路）与帮助条定位 `0x56FBA`（prim 794，8 路）。
  4. 只有 3 项走确认框 `0x577C8`：undo(arg 1) / title(arg 2) / exit(arg 3)；
     返回 1 才执行 `0x23BAE` / `0x239BC` / `0x23D43`。
  5. undo = `Load(903)`（選択肢直前の重放快照，`global[1580]` 是「已读入」标记，
     `0x23BCE` 用完即 `SaveData(2, 903, false)` 清掉）；title = `Load(901)`；
     exit = 3000 ms 淡出 + `GraphLoad(99, 'menu_byebye')`。
  6. 菜单函数 `0x54C68..0x56800` 里**没有** `Load(40)` 也没有 `SaveWrite(96)`：
     save/load/config/return 四项的动作不在这里（列入下一轮）。

有游戏数据时逐条回到字节码核对；没有时只校验冻结 JSON 的内部一致性
（并打印 SKIP，不伪造通过）。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REF = os.path.join(ROOT, 'ref', 'script-menu-confirm.json')
FVM_REF = os.path.join(ROOT, 'ref', 'fvm_ref.py')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')

MENU_LO = 0x54C68
MENU_HI = 0x56800

_INS = None


def _load_ins():
    """整个 iroseka.hcb 的指令表（只解析一次）。"""
    global _INS
    if _INS is None:
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref
        _INS = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    return _INS


def check_frozen(d):
    """冻结 JSON 的内部一致性（与游戏数据无关）。"""
    fails = []
    acts = d.get('actions', {})
    items = [1, 2, 3, 4, 5, 6, 7, 8]
    writes = d['hover']['writes']
    if [w['item'] for w in writes] != items:
        fails.append('hover.writes item order is not 1..8')
    for i, w in enumerate(writes, 1):
        base = 138 + 3 * i
        if (w['prim_normal'], w['prim_hover'], w['prim_mask']) != (base, base + 1, base + 2):
            fails.append('item %d prim triple is not %d/%d/%d' % (i, base, base + 1, base + 2))
    if [g['item'] for g in d['confirm']['gates']] != items:
        fails.append('confirm.gates item order is not 1..8')
    for name, arg in (('undo', 1), ('title', 2), ('exit', 3)):
        a = acts[name]
        if a['confirm_arg'] != arg:
            fails.append('%s confirm_arg != %d' % (name, arg))
        if a['confirm_target'] != '0x577C8':
            fails.append('%s confirm_target != 0x577C8' % name)
    if acts['undo']['slot'] != 903 or acts['title']['slot'] != 901:
        fails.append('undo/title slots are not 903/901')
    for name in ('save', 'load', 'config', 'return'):
        if acts[name].get('status') != 'unresolved':
            fails.append('%s must stay marked unresolved until its action is pinned' % name)
    if d['absent_in_menu']['Load'].find('0') < 0:
        fails.append('absent_in_menu.Load lost its count')
    return fails


def check_bytecode(d):
    """回到 iroseka.hcb 核对每条地址。"""
    sys.path.insert(0, os.path.join(ROOT, 'ref'))
    import fvm_ref
    code = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932')
    ins = code.instr
    fails = []

    def at(pc):
        return ins.get(pc)

    def want(pc, name, arg=None, label=''):
        e = at(pc)
        if e is None:
            fails.append('%s: no instruction at 0x%05X' % (label, pc))
            return
        if e[1] != name:
            fails.append('%s: 0x%05X is %s, expected %s' % (label, pc, e[1], name))
            return
        if arg is not None and (not e[2] or e[2][0] != arg):
            fails.append('%s: 0x%05X arg %r, expected %r' % (label, pc, e[2], arg))

    # 1) 高亮索引 0 = 无，1..8 = 各项
    want(0x55134, 'pushint8', 0, 'hover reset value')
    want(0x55136, 'popglobal', 153, 'hover reset')
    for w in d['hover']['writes']:
        want(int(w['pc'], 16), 'popglobal', 153, 'hover item %d' % w['item'])
        if at(int(w['pc'], 16) - 2) is None or at(int(w['pc'], 16) - 2)[2][0] != w['item']:
            fails.append('hover item %d: no pushint8 %d just before 0x%05X'
                         % (w['item'], w['item'], int(w['pc'], 16)))

    # 2) 确认门：pushglobal[153] / pushint8[k] / eq，且用 InputGetDown 的 bit1|bit3
    for g in d['confirm']['gates']:
        pc = int(g['pc'], 16)
        want(pc, 'pushglobal', 153, 'gate item %d' % g['item'])
        want(pc + 3, 'pushint8', g['item'], 'gate item %d' % g['item'])
        want(pc + 5, 'eq', None, 'gate item %d' % g['item'])
    for pc in (0x55E60, 0x55E65):   # bit1 / bit3 of InputGetDown
        e = at(pc)
        if e is None or e[1] != 'pushint8' or e[2][0] not in (2, 8):
            fails.append('confirm bits: 0x%05X is not the bit1/bit3 test' % pc)
    want(0x55E70, 'pushglobal', 155, 'confirm guard global')

    # 3) 三个确认框调用 + 三个动作函数
    for name, call_pc, arg, fn_pc, fn in (
            ('undo', 0x5615B, 1, 0x56169, 0x23BAE),
            ('title', 0x5630C, 2, 0x5631A, 0x239BC),
            ('exit', 0x563F3, 3, 0x56401, 0x23D43)):
        want(call_pc - 2, 'pushint8', arg, '%s confirm arg' % name)
        want(call_pc, 'call', 0x577C8, '%s confirm call' % name)
        want(fn_pc, 'call', fn, '%s action call' % name)

    # 4) undo = Load(903)，用 global[1580] 做「已读入」标记，0x23BCE 用完即清
    want(0x23BAE, 'initstack', None, 'undo fn')
    want(0x23BB3, 'pushint16', 903, 'undo slot')
    want(0x23BB7, 'syscall', 95, 'undo SaveData')
    want(0x23BC3, 'popglobal', 1580, 'undo mark read')
    want(0x23BC6, 'pushint16', 903, 'undo slot (load)')
    want(0x23BC9, 'syscall', 40, 'undo Load')
    want(0x23BD1, 'pushglobal', 1580, 'undo consumer')
    want(0x23BDD, 'pushint16', 903, 'undo consumer slot')
    want(0x23BE1, 'syscall', 95, 'undo consumer SaveData')
    want(0x23BE5, 'popglobal', 1580, 'undo consumer reset')

    # 5) title = Load(901)
    want(0x239C1, 'pushint16', 901, 'title slot')
    want(0x239C5, 'syscall', 95, 'title SaveData')
    want(0x239E5, 'pushint16', 901, 'title slot (load)')
    want(0x239E8, 'syscall', 40, 'title Load')

    # 6) exit = global[284] + 3000 ms 淡出 + menu_byebye
    want(0x23D47, 'popglobal', 284, 'exit flag')
    for pc in (0x23D7F, 0x23D87, 0x23D8F):
        want(pc, 'pushint16', 3000, 'exit fade ms')
    want(0x23DBD, 'pushstring', 'menu_byebye', 'exit asset')

    # 7) hidewin：global[155] 置 true + TimerSet(4,2000) + 模态 0x3B220
    want(0x56070, 'pushtrue', None, 'hidewin press')
    want(0x56071, 'popglobal', 155, 'hidewin press')
    want(0x5608E, 'pushint16', 2000, 'hidewin timer')
    want(0x56091, 'syscall', 139, 'hidewin TimerSet')
    want(0x560BC, 'call', 0x3B220, 'hidewin modal')

    # 8) 按下动画 / 帮助条：各 8 路
    for entry, lo, hi, label in ((0x56D16, 0x56D16, 0x56FBA, 'press anim'),
                                 (0x56FBA, 0x56FBA, 0x5713A, 'help strip')):
        seen = set()
        for pc in sorted(ins):
            if not (lo <= pc < hi):
                continue
            e = ins[pc]
            if e[1] == 'pushstack' and e[2][0] == 254:
                nxt = ins.get(pc + 2)
                if nxt and nxt[1] == 'pushint8' and 1 <= nxt[2][0] <= 8:
                    seen.add(nxt[2][0])
        if seen != set(range(1, 9)):
            fails.append('%s: item branches %r, expected 1..8' % (label, sorted(seen)))

    # 9) 菜单函数内没有 Load / SaveWrite
    for pc in sorted(ins):
        if not (MENU_LO <= pc < MENU_HI):
            continue
        e = ins[pc]
        if e[1] == 'syscall' and e[2][0] in (40, 96):
            fails.append('menu body has syscall %d at 0x%05X (must be 0)'
                         % (e[2][0], pc))

    # 10) 打开/关闭各写一次 global[152]
    want(0x54CA8, 'pushtrue', None, 'menu open')
    want(0x54CA9, 'popglobal', 152, 'menu open')
    want(0x56798, 'pushfalse', None, 'menu close')
    want(0x56799, 'popglobal', 152, 'menu close')
    return fails


def check_option(d, ins):
    """OPTION 设置界面的入口与骨架（ref/script-option-screen.json）。"""
    fails = []

    def want(pc, name, arg=None, label=''):
        e = ins.get(pc)
        if e is None:
            fails.append('%s: no instruction at 0x%05X' % (label, pc))
            return
        if e[1] != name:
            fails.append('%s: 0x%05X is %s, expected %s' % (label, pc, e[1], name))
            return
        if arg is not None and (not e[2] or e[2][0] != arg):
            fails.append('%s: 0x%05X arg %r, expected %r' % (label, pc, e[2], arg))

    # 分派器 0x7076A：mode 在 global[1411]
    want(0x7076A, 'initstack', None, 'option master')
    want(0x7076F, 'popglobal', 1411, 'option master mode')
    want(0x70781, 'pushint8', 1, 'mode 1')
    want(0x70789, 'call', 0x71277, 'mode 1 -> option screen')
    want(0x70796, 'pushint8', 2, 'mode 2')
    want(0x7079E, 'pushint8', 2, 'mode 2 arg')
    want(0x707A0, 'call', 0x6E46B, 'mode 2 -> save screen')
    want(0x707AD, 'pushint8', 3, 'mode 3')
    want(0x707B5, 'pushint8', 1, 'mode 3 arg')
    want(0x707B7, 'call', 0x6E46B, 'mode 3 -> load screen')
    want(0x707C1, 'pushstring', '[OPTION_MASTER] error code.', 'error string')
    want(0x707E2, 'syscall', 13, 'error Debmess')

    # 三个 wrapper：0x70869/0x70875/0x70881 -> 0x7076A(1/2/3)
    for pc, mode in ((0x70869, 1), (0x70875, 2), (0x70881, 3)):
        want(pc, 'initstack', None, 'wrapper mode %d' % mode)
        want(pc + 3, 'pushint8', mode, 'wrapper mode %d' % mode)
        want(pc + 5, 'call', 0x7076A, 'wrapper mode %d' % mode)

    # OPTION 屏 0x71277：两页素材
    want(0x71288, 'pushstring', 'opt_sheet1', 'option page 1')
    want(0x7129E, 'pushstring', 'opt_parts', 'option parts')
    want(0x712B0, 'pushstring', 'opt_parts_w1', 'option page 1 width')
    want(0x712E1, 'pushstring', 'opt_sheet2', 'option page 2')
    want(0x71350, 'pushstring', 'opt_parts_w2', 'option page 2 width')
    names = set()
    for pc in sorted(ins):
        if 0x71277 <= pc < 0x71739 and ins[pc][1] == 'pushstring':
            names.add(ins[pc][2][0])
    for p in d['option_screen']['pointer_assets']:
        if p not in names:
            fails.append('pointer asset %r missing from 0x71277..0x71739' % p)

    # 6 个数值项：pushint8[prim] + pushglobal[g] + call 0x709B4
    for it in d['option_screen']['value_items']:
        pc = int(it['pc'], 16)
        want(pc, 'pushint8', it['prim'], 'value item prim %d' % it['prim'])
        want(pc + 2, 'pushglobal', it['global'], 'value item global %d' % it['global'])
        want(pc + 5, 'call', 0x709B4, 'value item render')

    # 分组 + 初始状态
    want(0x71442, 'pushint16', 2500, 'option group')
    want(0x71447, 'syscall', 73, 'option PrimGroupIn')
    want(0x7146C, 'popglobal', 1429, 'option init -1')
    want(0x71477, 'pushglobal', 1422, 'page global read')
    want(0x7147A, 'pushint8', 3, 'page global compare')

    # 0x709B4 是键值表写入器，不是渲染器（第 120 轮更正）
    want(0x709BD, 'pushglobal', 1314, 'value table length')
    want(0x709C8, 'garr_read', 1353, 'value table key column')
    want(0x709D7, 'garr_write', 1351, 'value table value column')

    # 选中项按类型表 1336 分派
    want(0x715A0, 'garr_read', 1336, 'type table')
    want(0x715BF, 'call', 0x72578, 'types 1/3/11')
    want(0x715D7, 'call', 0x728CD, 'type 8')
    want(0x715FD, 'call', 0x71985, 'types 2/4')
    want(0x71605, 'call', 0x729C4, 'types 2/4 second')
    want(0x7161D, 'call', 0x73242, 'type 5')
    want(0x719B2, 'pushint16', 128, 'focus gain')

    # 退出清理：20 个图形槽 + two sound ids
    want(0x71682, 'pushint16', 2500, 'cleanup slot lo')
    want(0x71685, 'pushint16', 3499, 'cleanup slot hi')
    want(0x7168D, 'pushint16', 2500, 'first GraphLoad')
    want(0x71691, 'syscall', 22, 'GraphLoad release')
    want(0x71712, 'pushint16', 2519, 'last GraphLoad')
    want(0x7171D, 'pushint8', 32, 'se id')
    want(0x71729, 'pushglobal', 213, 'bgm id')

    # 类型处理函数内部（第 121 轮）：默认值列 1352、二态开关 1/2、选项 setter 0x25E93
    want(0x725A7, 'garr_read', 1352, 'default value column')
    want(0x725AA, 'call', 0x709B4, 'reset writes default back')
    want(0x72628, 'pushint8', 1, 'toggle compares against 1')
    want(0x7262A, 'eq', None, 'toggle compare')
    want(0x72618, 'call', 0x25E93, 'option setter')
    want(0x728E8, 'call', 0x70749, 'type 8 sub entry')
    want(0x73251, 'syscall', 115, 'type 5 TextFontGet')
    want(0x725BF, 'popglobal', 1409, 'drag index')

    # 选项定义表：22 参数 -> 22 列，项数 global[1314]
    want(0x6DCD9, 'initstack', None, 'append entry')
    if ins[0x6DCD9][2] != [22, 0]:
        fails.append('append entry is not initstack[22,0]: %r' % (ins[0x6DCD9][2],))
    want(0x6DCE1, 'garr_write', 1336, 'column 1336')
    want(0x6DE91, 'garr_write', 1357, 'column 1357')
    want(0x6DE9A, 'popglobal', 1314, 'item count')

    # 105 个定义点：81 条字面量、2 条转发 wrapper、22 条含表达式
    PUSH = ('pushint8', 'pushint16', 'pushint32', 'pushtrue', 'pushfalse',
            'pushglobal', 'pushstring', 'pushstack', 'pushfloat')
    order = sorted(ins)
    pos = {pc: i for i, pc in enumerate(order)}
    calls = [pc for pc in order if ins[pc][1] == 'call' and ins[pc][2][0] == 0x6DCD9]
    if len(calls) != 105:
        fails.append('append call sites: %d, expected 105' % len(calls))
    lit = wrapper = expr = 0
    unset255 = 0
    types = {}
    for c in calls:
        got = []
        j = pos[c] - 1
        while len(got) < 22 and j >= 0 and ins[order[j]][1] in PUSH:
            got.append(ins[order[j]])
            j -= 1
        if len(got) != 22:
            expr += 1
            continue
        a = list(reversed(got))
        if a[0][1] == 'pushstack':
            wrapper += 1
            continue
        lit += 1
        if a[0][1] in ('pushint8', 'pushint16', 'pushint32'):
            t = a[0][2][0]
            types[t] = types.get(t, 0) + 1
        if a[17][1] in ('pushint8', 'pushint16') and a[17][2][0] == 255:
            unset255 += 1
    if (lit, wrapper, expr) != (81, 2, 22):
        fails.append('definition breakdown %r, expected (81,2,22)' % ((lit, wrapper, expr),))
    if types != {2: 47, 10: 16, 12: 8, 5: 6, 3: 3, 4: 1}:
        fails.append('definition types %r, expected {2:47,10:16,12:8,5:6,3:3,4:1}' % (types,))
    if unset255 != 24:
        fails.append('255 placeholders in key column: %d, expected 24' % unset255)

    # 六个设置值的第二条写路径（第 124 轮）
    for pc, key in ((0x26478, 35), (0x26482, 36), (0x2648C, 37),
                    (0x26496, 38), (0x264A0, 58)):
        want(pc, 'pushint8', key, 'second write path key %d' % key)
        want(pc + 2, 'pushglobal', None, 'second write path value %d' % key)
        want(pc + 5, 'call', 0x709B4, 'second write path %d' % key)
    # 快照暂存：两侧搬运
    want(0x26A7C, 'popglobal', 1382, 'restore side')
    want(0x26AA2, 'pushglobal', 1382, 'save side')
    want(0x26AA5, 'popglobal', 2628, 'save side target')
    # 表 id 复用：存档槽列表把 1353 当布尔表
    want(0x6FC9E, 'garr_write', 1353, 'table reuse (true)')
    want(0x6FCFF, 'garr_write', 1353, 'table reuse (false)')

    # 选项应用函数 0x25E93（第 125 轮）：key 33 -> global[1408]；1380->AudioVol；1382..1384->ColorSet
    want(0x25E93, 'initstack', None, 'option setter entry')
    if ins[0x25E93][2] != [2, 1]:
        fails.append('option setter is not initstack[2,1]: %r' % (ins[0x25E93][2],))
    want(0x26462, 'pushint8', 33, 'setter key 33')
    want(0x2646C, 'popglobal', 1408, 'setter key 33 target')
    want(0x26512, 'pushglobal', 1380, 'bgm volume global')
    want(0x26516, 'syscall', 6, 'AudioVol')

    def near(target, cfg, lo, hi, back=5):
        for pc in order:
            if not (lo <= pc < hi) or ins[pc][1] != 'syscall' or ins[pc][2][0] != target:
                continue
            ctx = [order[pos[pc] - k] for k in range(1, back + 1) if pos[pc] - k >= 0]
            got = [ins[q][1:3] for q in ctx]
            if all(c in got for c in cfg):
                return True
        return False

    if not near(7, [('pushglobal', [1382]), ('pushglobal', [1383]), ('pushglobal', [1384])],
                0x265C0, 0x26600):
        fails.append('ColorSet(7) with R/G/B globals 1382/1383/1384 not found')
    for sid in (101, 105, 106):
        if not near(sid, [], 0x25E93, 0x26965):
            fails.append('setter never calls syscall %d' % sid)

    # 滑条拖动（type 2/4）与「范围不在应用函数里」（第 126 轮）
    want(0x729C4, 'initstack', None, 'slider entry')
    slider_calls = {ins[pc][2][0] for pc in order
                    if 0x729C4 <= pc < 0x72ADB and ins[pc][1] == 'call'}
    for t in (0x25E93, 0x709B4):
        if t not in slider_calls:
            fails.append('slider handler never calls 0x%05X' % t)
    slider_sys = {ins[pc][2][0] for pc in order
                  if 0x729C4 <= pc < 0x72ADB and ins[pc][1] == 'syscall'}
    for sid in (29, 31, 35):
        if sid not in slider_sys:
            fails.append('slider handler never calls syscall %d' % sid)

    # 应用函数里没有任何比较/钳制指令：范围不在这一层
    cmps = [pc for pc in order
            if 0x25E93 <= pc < 0x26965 and ins[pc][1] in ('gt', 'lt', 'ge', 'le')]
    if cmps:
        fails.append('setter has %d comparison ops (expected 0): %r'
                     % (len(cmps), ['0x%05X' % c for c in cmps[:4]]))

    # 步长/上界证据：0x72BA3 有 10（div/mul），0x72E04 有 10 与 100（含 mod）
    def consts(lo, hi):
        return {ins[pc][2][0] for pc in order
                if lo <= pc < hi and ins[pc][1] in ('pushint8', 'pushint16', 'pushint32')}
    if 10 not in consts(0x72BA3, 0x72BBE):
        fails.append('0x72BA3 has no step constant 10')
    if not {10, 100} <= consts(0x72E04, 0x72EF3):
        fails.append('0x72E04 lacks the 10/100 quantization constants')

    # 第 127 轮更正：0x72E04 是数字显示（百/十/个位），100 是十位进制不是上界
    want(0x72E10, 'pushstring', '[NUMBER_SET Error] Prim not found', 'number set error string')
    want(0x72E3F, 'pushint8', 100, 'hundreds divisor')
    want(0x72E41, 'div', None, 'hundreds divisor op')
    want(0x72E57, 'pushint8', 10, 'tens divisor')
    want(0x72E59, 'mod', None, 'ones remainder op')
    # 0x72BFE：步长列 1345 与 10 比较（不是布尔）
    want(0x72C03, 'garr_read', 1345, 'step column')
    want(0x72C08, 'lt', None, 'step < 10 branch')

    # 第 128 轮：滑条几何参数表 0x72EF3 + 线性换算 0x72BA3
    want(0x72EF3, 'initstack', None, 'slider thumb entry')
    if ins[0x72EF3][2] != [1, 0]:
        fails.append('slider thumb entry is not initstack[1,0]')
    for pc, val in ((0x72EF6, 545), (0x72EFC, 768), (0x72F02, 15), (0x72F07, 19)):
        want(pc, 'pushint' + ('16' if val > 255 else '8'), val, 'slider geom %d' % val)
    for pc, val in ((0x72F16, 374), (0x72F1C, 493), (0x72F22, 12), (0x72F27, 28)):
        want(pc, 'pushint' + ('16' if val > 255 else '8'), val, 'slider track %d' % val)
    want(0x72F77, 'pushstring', '[SLIDER_THUMN_SET] ThumNumber Error', 'slider error string')
    # 0x72BA3 = (a * 10 * b) / c
    want(0x72BA6, 'pushstack', 252, 'math a')
    want(0x72BA8, 'pushint8', 10, 'math step factor')
    want(0x72BAA, 'mul', None, 'math mul')
    want(0x72BB0, 'div', None, 'math div')

    # 第 129 轮：冻结 105 个定义点的 22 个实参，回字节码逐条比对
    defs = json.load(io.open(os.path.join(ROOT, 'ref', 'script-option-defs.json'),
                             encoding='utf-8'))
    if defs.get('total') != 105:
        fails.append('defs total %r, expected 105' % defs.get('total'))

    def val(e):
        n, a = e[1], e[2]
        if n == 'pushglobal':
            return 'g%d' % a[0]
        if n == 'pushstack':
            return 's%d' % a[0]
        if n == 'pushstring':
            return a[0]
        if n == 'pushtrue':
            return True
        if n == 'pushfalse':
            return False
        if n == 'pushfloat':
            return 'f'
        return a[0]

    live = []
    for c in calls:
        got = []
        j = pos[c] - 1
        while len(got) < 22 and j >= 0 and ins[order[j]][1] in PUSH:
            got.append(ins[order[j]])
            j -= 1
        if len(got) != 22:
            live.append({'pc': '0x%05X' % c, 'kind': 'expression'})
        elif got[-1][1] == 'pushstack' and got[0][1] == 'pushstack':
            live.append({'pc': '0x%05X' % c, 'kind': 'wrapper'})
        else:
            live.append({'pc': '0x%05X' % c, 'kind': 'literal',
                         'args': [val(e) for e in reversed(got)]})
    if live != defs['sites']:
        for a, b in zip(live, defs['sites']):
            if a != b:
                fails.append('defs mismatch at %s' % a.get('pc'))
                break
        else:
            fails.append('defs length mismatch %d vs %d' % (len(live), len(defs['sites'])))

    # 第 130 轮：离线统计——255 占位 = type 10 + type 12，共 24 条
    def col(a, c):
        return a[c - 1336]
    unset = [s for s in defs['sites'] if s['kind'] == 'literal'
             and col(s['args'], 1353) == 255]
    unset_types = sorted({col(s['args'], 1336) for s in unset})
    if len(unset) != 24:
        fails.append('255-key rows: %d, expected 24' % len(unset))
    if unset_types != [10, 12]:
        fails.append('255-key rows have types %r, expected [10, 12]' % unset_types)
    # type 2 是唯一带键族的一类，且 1352 落 1..6
    t2 = [s for s in defs['sites'] if s['kind'] == 'literal'
          and col(s['args'], 1336) == 2]
    if len(t2) != 47:
        fails.append('type 2 rows: %d, expected 47' % len(t2))
    counts = {col(s['args'], 1352) for s in t2}
    if not counts <= {1, 2, 3, 4, 5, 6, True, False, 's5'}:
        fails.append('type 2 col1352 has unexpected values %r' % (counts,))

    # 第 131 轮：项表分组（ref/script-option-items.json）
    items = json.load(io.open(os.path.join(ROOT, 'ref', 'script-option-items.json'),
                              encoding='utf-8'))
    if len(items['groups']) != 22 or items['type2_rows'] != 47:
        fails.append('option items: %d groups / %d rows, expected 22 / 47'
                     % (len(items['groups']), items['type2_rows']))
    bykey = {str(g['key']): g for g in items['groups']}
    got = [bykey[str(k)]['option_values'] for k in (200, 201, 202, 203, 204)]
    if got != [['2'], ['3'], ['4'], ['5'], ['6']]:
        fails.append('keys 200..204 option values %r, expected 2..6' % (got,))
    if bykey['70']['option_values'] != ['False', 'True']:
        fails.append('key 70 option values %r, expected False/True'
                     % (bykey['70']['option_values'],))

    # 第 132 轮：200 的 5 行几何完全相同（= 5 个界面各注册一份，不是 5 个位置）
    k200 = bykey['200']['rows']
    if len(k200) != 5:
        fails.append('key 200 has %d rows, expected 5' % len(k200))
    geo = set()
    for s in defs['sites']:
        if s['kind'] == 'literal' and col(s['args'], 1336) == 2 and col(s['args'], 1353) == 200:
            geo.add((col(s['args'], 1337), col(s['args'], 1339), col(s['args'], 1343)))
    if len(geo) != 1:
        fails.append('key 200 rows have %d distinct geometries, expected 1' % len(geo))
    # 0x72578 的调用点前不压参数（它直接读 global[1406]）
    if ins[0x715BF][2][0] != 0x72578:
        fails.append('0x715BF is not the call to 0x72578')
    if ins[0x715BA][1] != 'jmpcond':
        fails.append('0x715BA is not the jmpcond right before the handler call')

    # 第 133 轮：1351 二义性解除——表存显示值，应用函数按键路由
    if ins[0x709BD][2][0] != 1314 or ins[0x709F1][2][0] != 1314:
        fails.append('0x709B4 index bound is not global[1314] in both loops')
    want(0x268EB, 'pushint8', 59, 'apply key 59')
    want(0x268F5, 'popglobal', 3013, 'apply key 59 -> global[3013]')
    r1351 = sum(1 for pc in order if ins[pc][1] == 'garr_read' and ins[pc][2][0] == 1351)
    w1351 = sum(1 for pc in order if ins[pc][1] == 'garr_write' and ins[pc][2][0] == 1351)
    if (r1351, w1351) != (70, 10):
        fails.append('table 1351 access pattern %r, expected (70,10)' % ((r1351, w1351),))

    # 第 134 轮：应用函数的键空间 = 1..59 连续 + 100/101/102，共 62 个
    akeys = set()
    for pc in order:
        if not (0x25E93 <= pc < 0x26965):
            continue
        e = ins[pc]
        if e[1] == 'pushstack' and e[2][0] == 253:
            n = ins.get(pc + 2)
            after = ins.get(pc + 4)
            if n and n[1] == 'pushint8' and after and after[1] == 'eq':
                akeys.add(n[2][0])
    if len(akeys) != 62:
        fails.append('apply key branches: %d, expected 62' % len(akeys))
    if not set(range(1, 60)) <= akeys:
        fails.append('apply key branches miss part of 1..59')
    if not {100, 101, 102} <= akeys:
        fails.append('apply key branches miss 100/101/102')
    dkeys = {col(s['args'], 1353) for s in defs['sites'] if s['kind'] == 'literal'}
    if dkeys - akeys != {0, 60, 70, 200, 201, 202, 203, 204, 255, 300}:
        fails.append('definition-only keys %r, expected display-only set'
                     % (sorted(dkeys - akeys, key=str),))

    # 第 135 轮：配置 -> 运行时 拷贝块 0x6CE71，与 §3 的 7 个确认框开关逐条吻合
    pairs = [(0x6CEF0, 976, 1596), (0x6CEF6, 977, 1597), (0x6CEFC, 978, 1598),
             (0x6CF02, 979, 1593), (0x6CF08, 980, 1599), (0x6CF0E, 981, 1595),
             (0x6CF14, 982, 1594)]
    for pc, src, dst in pairs:
        want(pc, 'pushglobal', src, 'config copy src %d' % src)
        want(pc + 3, 'popglobal', dst, 'config copy dst %d' % dst)
    if ins[0x6CE71][2] != [1, 0]:
        fails.append('0x6CE71 is not initstack[1,0]')
    # global[918] 的档位表（13 个赋值点）
    lv = [pc for pc in order
          if 0x69140 <= pc < 0x69300 and ins[pc][1] == 'popglobal'
          and ins[pc][2][0] == 918]
    if len(lv) != 13:
        fails.append('global[918] level table has %d sites, expected 13' % len(lv))

    # 第 136 轮：出厂默认值的写入点（5 个批量 setter 的调用实参）
    PUSH2 = ('pushint8', 'pushint16', 'pushint32', 'pushtrue', 'pushfalse',
             'pushstring', 'pushglobal', 'pushstack', 'pushfloat')

    def eav(e):
        n, a = e[1], e[2]
        if n == 'pushstring':
            return a[0]
        if n == 'pushglobal':
            return 'g%d' % a[0]
        if n == 'pushstack':
            return 's%d' % a[0]
        if n == 'pushtrue':
            return True
        if n == 'pushfalse':
            return False
        if n == 'pushfloat':
            return 'f'
        return a[0]

    def argv(callpc, argc):
        got = []
        j = pos[callpc] - 1
        while len(got) < argc and j >= 0 and ins[order[j]][1] in PUSH2:
            got.append(ins[order[j]])
            j -= 1
        return [eav(e) for e in reversed(got)] if len(got) == argc else None

    dv = json.load(io.open(os.path.join(ROOT, 'ref', 'script-option-defaults.json'),
                           encoding='utf-8'))
    if dv.get('schema') != 'fvp-script-option-defaults/1':
        fails.append('unexpected defaults schema')
    for s in dv['sites']:
        live_args = argv(int(s['caller'], 16), s['argc'])
        if live_args != s['args']:
            fails.append('defaults args mismatch at %s: %r vs %r'
                         % (s['caller'], live_args, s['args']))
    d23016 = [s for s in dv['sites'] if s['caller'] == '0x23016'][0]['args']
    if d23016[:6] != [100, 100, 90, 70, 65, 70]:
        fails.append('volume defaults changed: %r' % (d23016[:6],))

    # 第 137 轮：滑条值 = 局部X × 10 × garr[1352] ÷ (garr[1343] − 12)，随后钳到 1352
    want(0x72A61, 'garr_read', 1352, 'slider scale column')
    want(0x72A66, 'garr_read', 1343, 'slider track column')
    want(0x72A69, 'pushglobal', 1416, 'slider track inset')
    want(0x72A6D, 'call', 0x72BA3, 'slider math call')
    want(0x72A75, 'pushstack', 254, 'clamp row index')
    want(0x72A7C, 'lt', None, 'clamp compare')
    want(0x72A87, 'copystack', 2, 'clamp assign')
    want(0x72A90, 'call', 0x709B4, 'slider writes value')
    want(0x72ACC, 'call', 0x25E93, 'slider applies value')

    # 第 139 轮：200..204 是 5 个并排按钮（prim/x/标签/取值各不相同）
    grp = [s for s in defs['sites']
           if s['kind'] == 'literal' and col(s['args'], 1353) in (200, 201, 202, 203, 204)
           and col(s['args'], 1337) in (2750, 2751, 2752, 2753, 2754)]
    if len(grp) != 5 * 5:
        fails.append('200..204 button rows: %d, expected 25 (5 screens x 5 buttons)' % len(grp))
    one = [s for s in grp if col(s['args'], 1337) in (2750, 2751, 2752, 2753, 2754)
           and col(s['args'], 1339) in (110, 400, 690, 980, 1270)][:5]
    expect = {2750: (110, 2), 2751: (400, 3), 2752: (690, 5), 2753: (980, 4), 2754: (1270, 6)}
    for s in one:
        prim = col(s['args'], 1337)
        x, ov = expect[prim]
        if col(s['args'], 1339) != x or col(s['args'], 1352) != ov:
            fails.append('button prim %d has x=%r value=%r, expected %d/%d'
                         % (prim, col(s['args'], 1339), col(s['args'], 1352), x, ov))
    return fails


def main():
    d = json.load(io.open(REF, encoding='utf-8'))
    if d.get('schema') != 'fvp-script-menu-confirm/1':
        print('FAIL unexpected schema %r' % d.get('schema'))
        return 1

    fails = check_frozen(d)
    opt = json.load(io.open(os.path.join(ROOT, 'ref', 'script-option-screen.json'),
                            encoding='utf-8'))
    if opt.get('schema') != 'fvp-script-option-screen/1':
        fails.append('unexpected option schema %r' % opt.get('schema'))
    if [m['mode'] for m in opt['dispatcher']['modes']] != [1, 2, 3, 65535]:
        fails.append('option dispatcher modes are not 1/2/3/0xFFFF')
    have_game = os.path.isfile(HCB) and os.path.isfile(FVM_REF)
    if have_game:
        fails += check_bytecode(d)
        fails += check_option(opt, _load_ins())
        mode = 'bytecode'
    else:
        mode = 'frozen-json-only (SKIP bytecode re-check: no iroseka.hcb)'

    if fails:
        for f in fails:
            print('FAIL %s' % f)
        print('RESULT: FAIL (%d)' % len(fails))
        return 1
    print('menu confirm: 8 hover writes are 1..8, 8 gates, 3 confirm dialogs '
          '(undo=903 / title=901 / exit=menu_byebye), no Load/SaveWrite in body')
    print('mode: %s' % mode)
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())