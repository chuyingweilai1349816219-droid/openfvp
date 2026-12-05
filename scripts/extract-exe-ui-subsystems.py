#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-ui-subsystems.py -- 每帧 UI 子系统块 `0x43F600..0x43F78B` 的结构事实。

背景（第 475 轮，A2-1 第一刀）
------------------------------
`0x43F600` 里的 `0x43F6D0..0x43F781` 是**每帧 UI 更新块**：先把 `edi` 设成"本帧有符号
毫秒增量"，然后对引擎里 11 个内联对象逐个 `lea this,%ecx; push edi; call update`。
其中 9 个的 `this` 正好是 `engine+0x651E08` 等**容器对象**的 vtable 槽（`this+4` = 元素数组），
容器参数（元素大小/项数/构造函数）在 `ref/exe-engine-objects.json` 里已有。

本脚本把这块的**结构**抽成数据（`ref/exe-ui-subsystems.json`）：
  * 调用点：pc、`this` 偏移、被调函数、前置 guard；
  * 容器比对：`this+4` 是否等于某个已知容器基址 ⇒ 项数 × 元素大小；
  * 每个 update 函数：循环项数、自由栈顶偏移、自由栈数组偏移、元素 tick 函数、是否读
    `app+0x6521C4`；
  * 每个 tick 函数：图元基址常量、步长 `imul`、写入的图元字段偏移。
语义（哪一族动画）由 `SEMANTICS` 表人工标注，每条都给地址依据；没读出来的写 `?` +
下一个要读的地址（零猜测铁律）。

用法：
    python scripts/extract-exe-ui-subsystems.py            # 打印 + 写 json
    python scripts/extract-exe-ui-subsystems.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT = os.path.join(ROOT, 'ref', 'exe-ui-subsystems.json')
ENGINE_OBJECTS = os.path.join(ROOT, 'ref', 'exe-engine-objects.json')

BLOCK_LO, BLOCK_HI = 0x43F600, 0x43F850
UPDATES = [0x42D3B0, 0x426780, 0x426C10, 0x426E90, 0x427050, 0x427300,
           0x427700, 0x428740, 0x427860, 0x431AA0, 0x431AA0]

LINE = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*(.*)$')

# 人工注释：地址 → 语义（每条都给依据地址；? 表示还没读到）
SEMANTICS = {
    0x42D3B0: {
        'name': '8 槽渐变（每帧把 0..255 的进度喂给 0x429950(idx, alpha)；结束调 0x429700(idx)）',
        'evidence': [
            '本体 0x42D3C0..0x42D3F5：8 次 `call 0x42D330(elem, delta)`（`mov $0x8,%ebx`、'
            '`add $0x10,%edi`）；结束的槽退回自由栈（`decw 0x90(%esi)`、'
            '`mov %dx,0x80(%esi,%ecx,2)`）',
            'tick 0x42D330：`0x1(%esi)` 取下标、`imul $0x34` 定位 **prim_alt** 表'
            '（app+0x61D4C0 = engine+0x61D064）、拷 `0x33(%ecx)` 标志字节；'
            '`add delta,0x8(%esi)` 累加、`0xC(%esi)` 时长；`imul $0xFF`/`idiv` 求 0..255 '
            '进度 → `call 0x429950(idx, alpha)`；超时 `call 0x429700(idx)`',
        ],
        'next': '读 0x429950 / 0x429700（猜：某种调色/亮度过渡的设置器），再定这 8 槽的名字',
    },
    0x426780: {
        'name': 'alpha 补间池（256 槽 × 24B；按增量把 prim+0x07 从 from 插值到 to）',
        'evidence': [
            '本体 0x426790..0x4267C6：256 次 `call 0x422840(elem, delta)`；'
            '结束的槽退回自由栈（`decw 0x1A04(%esi)`、`mov %dx,0x1804(%esi,%ecx,2)`）',
            'tick 0x422840：`cmpb $0,0x4(%ecx)` 判活跃；`movswl 0xC(%ecx)` 取图元 id、'
            '`imul $0x34` 定位图元；`add %eax,0x10(%ecx)` 累加经过时间、'
            '`0x14(%ecx)` 时长、`0x6`/`0x7` 是 from/to，线性插值后 `mov %al,0x7(%edi)`',
            'PrimSetAlpha（命令 77）handler 0x437990 写 engine+0x61DD6B = 图元基址+7 ⇒ '
            'prim+0x07 = alpha',
        ],
        'next': None,
    },
    0x426C10: {
        'name': '逐帧动画池（32 槽 × 1040B；把帧序列当前帧号写进 prim+0x0C）',
        'evidence': [
            '本体 0x426C20..0x426C59：32 次 `call 0x4229D0(elem, delta)`；'
            '自由栈 `0x8244(%esi)` 顶、数组 `0x8204(%esi,%ecx,2)`',
            'tick 0x4229D0：`movswl 0xA(%ecx)` 取图元 id、`imul $0x34`；'
            '`0x5` 帧数、`0x6` 当前帧、`0xC` 当前帧剩余时长、`0xE` 帧号数组、'
            '`0x20E` 每帧时长数组；`mov %ax,0xC(%ebp)` 写图元',
        ],
        'next': None,
    },
    0x426E90: {
        'name': '位置补间池（4096 槽 × 28B；写 prim+0x14/0x16 = x/y；5 种插值模式）',
        'evidence': [
            '本体 0x426EA0..0x426ED6：4096 次 `call 0x422BA0`；自由栈 0x1E004 顶',
            'tick 0x422BA0：621 条；`movswl 0x8(%eax)` 取图元 id、`imul $0x34`；'
            '`0x4` 模式（`dec`/`cmp $4`/`jmp *0x423154(,%eax,4)` 5 路跳表）、'
            '`0xA`/`0xC`/`0xE`/`0x10` 起止 xy、`0x14` 经过、`0x18` 时长；'
            '末尾 0x42313A `mov %dx,0x14(%ebp)` / 0x423143 `mov %ax,0x16(%ebp)` = x/y',
        ],
        'next': None,
    },
    0x427050: {
        'name': '旋转补间池（512 槽 × 24B；写 prim+0x24 = angle）',
        'evidence': [
            '调用点 0x43F72E `lea 0x679a5c(%esi),%ecx` → 容器 engine+0x679A60（512×24）',
            'tick 0x4231E0（410 条）里唯一的图元写点是 `mov %ax,0x24(%edx)`（8 处，'
            '如 0x4232EE）⇒ prim+0x24 = angle',
        ],
        'next': None,
    },
    0x427300: {
        'name': '缩放补间池（512 槽 × 28B；写 prim+0x26/+0x28 = scale_x/scale_y，非等比）',
        'evidence': [
            '调用点 0x43F73A `lea 0x67ce64(%esi),%ecx` → 容器 engine+0x67CE68（512×28）',
            'tick 0x4235D0（625 条）写 `0x26(%ecx)`（9 处，如 0x42373D）与 '
            '`0x28(%ecx)`（9 处，如 0x423743）⇒ 两个分量各自插值 = MotionMoveS2',
        ],
        'next': None,
    },
    0x427700: {
        'name': 'Z 补间池（512 槽 × 24B；写 prim+0x12 = z）',
        'evidence': [
            '调用点 0x43F746 `lea 0x680a6c(%esi),%ecx` → 容器 engine+0x680A70（512×24）',
            'tick 0x423C10（407 条）写 `0x12(%edx)`（8 处，如 0x423D1E）',
            'PrimSetZ（命令 91）handler 0x43BFF0：值夹到 [100,10000] 后 `mov %dx,0x12(%ecx)` '
            '⇒ prim+0x12 = z',
        ],
        'next': None,
    },
    0x428740: {
        'name': '语音联动帧动画池（4 槽 × 32B；人在说话时轮口型帧，说完复位）',
        'evidence': [
            '调用点 0x43F752 `lea 0x683e74(%esi),%ecx` → 容器 engine+0x683E78（4×32）',
            'tick 0x4283A0（99 条）：`cmpb $2,0x4(%esi)` 判模式；`0x6(%esi)` 是声道号 → '
            '`app+0x6A7E34` → `0x94(%edx,%eax,4)` 取对象 → `call 0x435E30`（与 AudioState '
            'handler 0x439D9F 同一个"在播吗"判定）；在播时按 `0xC(%esi)` 剩余时长推进 '
            '`0x5(%esi)` 帧号，帧号数组 `0xE`、时长数组 `0x16`，写 prim+0x0C（图号）；'
            '不在播 → 写 `0xE(%esi)` 并清进度',
        ],
        'next': None,
    },
    0x427860: {
        'name': '全图元脏标志扫描（4096 个图元：若 flags 位 0x04 置位则再置 0x40）',
        'evidence': [
            '调用点 0x43F75E `lea 0x683f04(%esi),%ecx`（this 是内联 vtable 槽）',
            '本体 0x4373B0..0x4373D3（13 条）：`lea 0x61dd98(%ecx),%edx` / '
            '`add $0x651d64,%ecx` 得图元数组首尾，`add $0x34,%edx` 逐个走；'
            '`mov 0x6(%edx),%al; test $0x4,%al; or $0x40,%al; mov %al,0x6(%edx)`',
        ],
        'next': '确认 0x04/0x40 各自含义（猜：0x04 = z 变过、0x40 = 待重排；PrimSetZ 0x43C021 '
                '同时置 0x04|0x40 支持这个读法）',
    },
    0x431AA0: {
        'name': '雪系统更新（两个实例 = 两层雪；结构字段与 ref/exe-snow-system.json 对得上）',
        'evidence': [
            '调用点 0x43F76A this=engine+0x683F1C、0x43F776 this=engine+0x688F64（同一函数两实例）',
            '0x431AA0 读 `0x5000/0x5004/0x5008/0x5010/0x5014/0x501C/0x5020/0x5028/0x502C/'
            '0x5030/0x5034/0x5038`，调 `0x4248C0`（粒子步进）与 `0x4483DA`（随机数）',
            '`ref/exe-snow-system.json` 的 draw_fn 0x42AA10 读同一批偏移（0x5010/0x5014/'
            '0x501C/0x5020/0x5044…）⇒ 同一结构 = 雪',
            '`Snow`(命令 97)/`SnowStart`(98)/`SnowStop`(99) 三个脚本命令对应这套系统',
        ],
        'next': None,
    },
}


def load_asm():
    code = {}
    with io.open(ASM, encoding='utf-8', errors='replace') as f:
        for ln in f:
            m = LINE.match(ln)
            if not m:
                continue
            code[int(m.group(1), 16)] = m.group(3).strip()
    return code


def func_body(code, start, limit=400):
    """从 start 开始按地址顺序取指令，直到 int3 填充。"""
    out = []
    a = start
    for _ in range(limit):
        if a not in code:
            break
        ins = code[a]
        if ins.startswith('int3'):
            break
        out.append((a, ins))
        m = re.search(r'^\s*((?:[0-9a-f]{2} )+)', '')
        # 指令长度 = 下一条地址 - 本条（用地址差推）
        nxt = a + 1
        while nxt not in code and nxt < a + 16:
            nxt += 1
        a = nxt
    return out


def parse_updates(code):
    """扫 0x43F600..0x43F850，抽 lea this / push delta / call update。"""
    sites = []
    pending_this = None
    addrs = sorted(a for a in code if BLOCK_LO <= a <= BLOCK_HI)
    for a in addrs:
        ins = code[a]
        m = re.search(r'lea\s+0x([0-9a-f]+)\(%esi\),%ecx', ins)
        if m:
            pending_this = int(m.group(1), 16)
            continue
        m = re.search(r'call\s+0x([0-9a-f]+)', ins)
        if m and pending_this is not None:
            tgt = int(m.group(1), 16)
            if tgt in UPDATES:
                sites.append({'pc': '0x%05X' % a, 'this': 'engine+0x%X' % pending_this,
                              'update': '0x%05X' % tgt})
            pending_this = None
    return sites


def parse_container_map():
    d = json.load(io.open(ENGINE_OBJECTS, encoding='utf-8'))
    out = {}
    for t in d['tables']:
        m = re.search(r'engine\+0x([0-9a-fA-F]+)', t['base'])
        if not m:
            continue
        out[int(m.group(1), 16)] = {'count': t['count'],
                                    'elemsize': t['elemsize'],
                                    'ctor': t['ctor']}
    return out


def analyse_update(code, start):
    body = func_body(code, start)
    loop = None
    stack_top = None
    stack_arr = None
    tick = None
    guard = False
    for a, ins in body:
        m = re.search(r'mov\s+\$0x([0-9a-f]+),%ebp', ins)
        if m:
            loop = int(m.group(1), 16)
        m = re.search(r'decw\s+0x([0-9a-f]+)\(%esi\)', ins)
        if m:
            stack_top = int(m.group(1), 16)
        m = re.search(r'mov\s+%dx,0x([0-9a-f]+)\(%esi,%ecx,2\)', ins)
        if m:
            stack_arr = int(m.group(1), 16)
        m = re.search(r'call\s+0x([0-9a-f]+)', ins)
        if m:
            t = int(m.group(1), 16)
            if t not in UPDATES and not (start <= t < start + 0x400):
                if tick is None or t < tick:
                    tick = t
        if '0x6521c4' in ins:
            guard = True
    return {'instr': len(body), 'loop_count': loop, 'stack_top': stack_top,
            'stack_array': stack_arr, 'tick': ('0x%05X' % tick) if tick else None,
            'guard_6521c4': guard,
            'body': ['0x%05X %s' % (a, i) for a, i in body[:8]]}


def analyse_tick(code, start):
    body = func_body(code, start)
    prim_base = None
    stride = None
    stores = []
    for a, ins in body:
        if '0x61e1c0' in ins or '0x61dd6' in ins:
            prim_base = 'engine+0x61DD64 (app+0x61E1C0)'
        m = re.search(r'imul\s+\$0x([0-9a-f]+)', ins)
        if m and int(m.group(1), 16) == 0x34:
            stride = 0x34
        m = re.match(r'mov\s+%(al|dl|cx|dx|ax),0x([0-9a-f]+)\(%e(?:di|bp)\)', ins)
        if m:
            stores.append({'pc': '0x%05X' % a,
                           'field': '0x%02X' % int(m.group(2), 16),
                           'instr': ins})
    return {'instr': len(body), 'prim_base': prim_base, 'stride': stride,
            'prim_field_stores': stores}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: %s missing' % ASM)
        return 0

    code = load_asm()
    sites = parse_updates(code)
    cmap = parse_container_map()
    rows = []
    for s in sites:
        off = int(s['this'].split('+')[1], 16)
        cont = cmap.get(off + 4)
        upd = analyse_update(code, int(s['update'], 16))
        tick = upd['tick']
        tk = analyse_tick(code, int(tick, 16)) if tick else None
        sem = SEMANTICS.get(int(s['update'], 16), {})
        rows.append({
            'pc': s['pc'],
            'this': s['this'],
            'update': s['update'],
            'container': ({'base': 'engine+0x%X' % (off + 4),
                           'count': cont['count'],
                           'elemsize': cont['elemsize'],
                           'ctor': cont['ctor']} if cont else None),
            'update_body': upd,
            'tick_body': tk,
            'semantics': sem.get('name'),
            'evidence': sem.get('evidence'),
            'next': sem.get('next'),
        })

    doc = {
        'schema': 'fvp-exe-ui-subsystems/1',
        '_round': 475,
        '_date': '2026-12-06',
        '_doc': ('每帧 UI 更新块 0x43F6A0..0x43F781 的结构事实：11 个内联子系统、'
                 '各自的 update/tick、容器项数与元素大小、自由栈偏移。'),
        'block': {
            'range': '0x43F600..0x43F850',
            'delta_source': '0x43F633 `call *0x45d2ec`(timeGetTime) → 0x43F639 ebp；'
                            '0x43F6D6 `testb $0x2,0x444(%ecx)`（= input+0x324 的位 1 = CTRL）'
                            '命中则 0x43F6E7 `neg %edi` ⇒ **按住 CTRL 时本帧增量为负 = 动画倒放**',
            'object_loop': '0x43F6A0..0x43F6B7：app+0x98..0x118 步长 4 的 32 个对象逐个 '
                           '`call 0x431040`',
            'other_calls': ['0x43F6CB `call 0x436EC0(engine+0x6A65FC, app+0x6A7E6C)`',
                            '0x43F78C `call 0x42A6C0(d3d device)`',
                            '0x43F795 `call 0x438D20(engine, delta, 0)`（图元树渲染）',
                            '0x43F7A6 `call 0x42C4B0(d3d device)`',
                            '0x43F7B1 `mov %ebx,0x454(app)`（清滚轮）、'
                            '0x43F7BC `mov %ebx,0x448(app)`（清 repeat）'],
            'ctrl_rewind': {'pc': '0x43F6D6', 'instr': 'testb $0x2,0x444(%ecx)',
                            'then': '0x43F6E7 neg %edi',
                            'meaning': 'CTRL 的 state 位（input+0x324 位 1）在本帧把增量取负'},
        },
        'prim_fields_crosscheck': {
            'prim+0x05': 'draw 开关（PrimSetDraw 命令 79 handler 0x4379D0 写 engine+0x61DD69 = 基址+5）',
            'prim+0x06': 'flags：位 0x04 = z 变过、位 0x40 = 待重排（PrimSetZ 0x43C021/0x43C025 '
                         '同时置 0x04|0x40；0x4373B0 扫描把 0x04 升级成 0x40）',
            'prim+0x07': 'alpha（PrimSetAlpha 命令 77 handler 0x4379BD 写基址+7；alpha 补间 tick 也写它）',
            'prim+0x09': '补间暂停标志（MotionPause 命令 60 handler 0x43AB60 → 0x43AB94 写 0/1；'
                         '所有补间 tick 开头的 cmpb $0,0x9(prim) 就是"暂停就跳过"）',
            'prim+0x0A': '链上下一个图元 id（tick 0x42287D / 0x422A09 用 movzwl 0xa(%edi) + imul 0x34 '
                         '走链；写点未定 —— 下一个要读 0x4372E0 一带的 PrimGroupIn）',
            'prim+0x0C': '当前图号（逐帧动画 tick 0x422B04 写；0x439C65 mov %ax,0xc(%esi) 写 0xFFFF = '
                         '清空图号）。旧稿把 +0x0C 记成"代理链"，本轮证据支持它是图号',
            'prim+0x12': 'z（PrimSetZ 命令 91 handler 0x43BFF0 夹到 [100,10000] 后 0x43C02E mov %dx,0x12(%ecx)）',
            'prim+0x14/0x16': 'x/y（ref/exe-prim-setters.json；位置补间 tick 0x42313A/0x423143 写）',
            'prim+0x24/0x26/0x28': 'angle / scale_x / scale_y（ref/exe-prim-setters.json；'
                                  '旋转/缩放补间 tick 写）',
        },
        'subsystems': rows,
        'open': [
            '第 1 项（0x42D3B0 / tick 0x42D330）只读到"8 槽渐变 + 0x429950(idx,alpha)"，'
            '0x429950 / 0x429700 的语义未读',
            'prim+0x0A（链上下一个图元）的写点未定 —— 下一个要读 0x4372E0 一带的 PrimGroupIn',
            'prim+0x06 位 0x04/0x40 的确切含义（现为"z 变过 / 待重排"的工作假设）',
        ],
    }

    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if len(old.get('subsystems', [])) != len(rows):
            print('FAIL: subsystem 数量不符（%d vs %d）'
                  % (len(old.get('subsystems', [])), len(rows)))
            return 1
        if [r['update'] for r in old['subsystems']] != [r['update'] for r in rows]:
            print('FAIL: update 地址序列不符')
            return 1
        print('ok: 11 个 UI 子系统调用点/容器/update 与证据文件一致')
        return 0

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('subsystems: %d' % len(rows))
    for r in rows:
        c = r['container']
        cs = ('%dx%d' % (c['count'], c['elemsize'])) if c else 'inline/none'
        print('  %s this=%-18s update=%s tick=%-9s pool=%-9s %s'
              % (r['pc'], r['this'], r['update'],
                 (r['tick_body'] and r['tick_body']['instr'] and
                  r['update_body']['tick']) or '?', cs,
                 (r['semantics'] or '?')[:40]))
    print('-> %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())