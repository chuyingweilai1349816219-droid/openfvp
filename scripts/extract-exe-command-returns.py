#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-command-returns.py -- 命令返回值（Variant 类型）审计（A1-4 结项证据）。

第 482 轮。原来只知道"`PrimHit` 该返回 bool、我们推了 int"（第 473 轮修）。本轮把**所有**
命令的返回类型一次性扫出来：

约定（A 类）
-----------
  * 线程结构里 `thread+0x814` = 返回 Variant 的**类型字节**、`thread+0x818` = 值；
  * 类型编号同 `ref/exe-key-bits.json` 的 Variant：0 = false / null、1 = true(bool)、
    2 = int、5 = float、6 = str/其它；
  * 三个 `movb $0,0x814` 是**线程状态复位**（伴随 `+0x810 让出`、`+0x808 状态`），
    不是命令返回值 —— 必须从表里排除：
      `0x441D7B`（0x441D70 循环清 8 字节表之后，随 `pop esi; ret`）
      `0x4447BF`（`movb $1,0x810` 让出 + `movl $0,0x808` 状态）
      `0x444A10`（`incl 0x820` 之后，`ret`）

扫法
----
抓 `work/iroseka_HD.asm` 里所有 `movb $imm,0x814(%reg)`，用
`ref/exe-cmd-dispatch.json` 的 handler 地址归属到命令 id（取 `handler <= pc` 的最近一条）。

结论（本作出现过的）
--------------------
**返回 bool（类型 1）的命令只有 6 条**：`AudioState(3)` `DissolveWait(15)` `FlagGet(18)`
`MotionMoveS2Test(56)` `PrimHit(76)` `TextPrint(123)`。其余要么返回 int/float/str，
要么根本不写返回（脚本也不会读）。

本引擎状态（第 482 轮修完）：
  * `PrimHit(76)` —— 第 473 轮已改成 `fvp_vm_make_bool`；
  * `AudioState(3)` / `FlagGet(18)` —— 本轮改成 `fvp_vm_make_bool`（原来是 `fvp_make_int`）；
  * `DissolveWait(15)` / `MotionMoveS2Test(56)` —— 早就用 legacy/faithful 分叉（类型对）；
  * `TextPrint(123)` —— 我们没写返回值；本作 48 个调用点里 **0 个**读它（脚本不读），
    记为已知缺口。

用法：
    python scripts/extract-exe-command-returns.py            # 打印 + 写 json
    python scripts/extract-exe-command-returns.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
DISPATCH = os.path.join(ROOT, 'ref', 'exe-cmd-dispatch.json')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD', 'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'exe-command-returns.json')

LINE = re.compile(r'^\s*([0-9a-f]{5,6}):\s+((?:[0-9a-f]{2} )+)\s*(.*)$')
STORE = re.compile(r'movb\s+\$0x([0-9a-f]+),0x814\(%e')
THREAD_RESET = {0x441D7B, 0x4447BF, 0x444A10}

# 第 482 轮修完之后的本引擎状态（人工核对，每条给依据）
ENGINE = {
    'fixed_round_473': [76],
    'fixed_round_482': [3, 18],
    'already_faithful': [15, 56],
    'not_implemented_but_unread': [123],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: %s missing' % ASM)
        return 0

    ins = {}
    for ln in io.open(ASM, encoding='utf-8', errors='replace'):
        m = LINE.match(ln)
        if m:
            ins[int(m.group(1), 16)] = m.group(3).strip()

    d = json.load(io.open(DISPATCH, encoding='utf-8'))
    hs = sorted((int(c['handler'], 16), c['id'], c.get('name'), c.get('argc'))
                for c in d['commands'])

    def owner(pc):
        cur = None
        for h in hs:
            if h[0] <= pc:
                cur = h
            else:
                break
        return cur

    rows = {}
    resets = []
    for pc in sorted(ins):
        m = STORE.search(ins[pc])
        if not m:
            continue
        if pc in THREAD_RESET:
            resets.append({'pc': '0x%05X' % pc, 'instr': ins[pc]})
            continue
        o = owner(pc)
        if o is None:
            continue
        key = '%d %s' % (o[1], o[2])
        rows.setdefault(key, {'id': o[1], 'name': o[2], 'handler': '0x%05X' % o[0],
                              'returns': []})
        rows[key]['returns'].append({'type': int(m.group(1), 16),
                                     'pc': '0x%05X' % pc, 'instr': ins[pc]})

    cmds = [rows[k] for k in sorted(rows, key=lambda k: rows[k]['id'])]
    bool_cmds = sorted(c['id'] for c in cmds
                       if any(r['type'] == 1 for r in c['returns']))

    # 脚本侧：TextPrint 的返回值有没有人读
    tp_sites = 0
    tp_reads = 0
    if os.path.isfile(GAME):
        sys.path.insert(0, os.path.join(ROOT, 'ref'))
        import fvm_ref  # noqa: E402

        code = fvm_ref.Code(io.open(GAME, 'rb').read(), 'cp932')
        pcs = sorted(code.instr)
        pos = {p: i for i, p in enumerate(pcs)}
        for p in pcs:
            op, name, args = code.instr[p]
            if name == 'syscall' and args and args[0] == 123:
                tp_sites += 1
                nxt = [code.instr[q][1] for q in pcs[pos[p] + 1:pos[p] + 4]]
                if 'pushtemp' in nxt:
                    tp_reads += 1

    doc = {
        'schema': 'fvp-exe-command-returns/1',
        '_round': 482,
        '_date': '2026-12-06',
        '_doc': ('命令返回值 Variant 类型审计（A1-4）：thread+0x814 = 返回类型字节、'
                 '+0x818 = 值；三个 movb $0 是线程状态复位不是返回值。'
                 'In this title 返回 bool（类型 1）的命令只有 6 条：3/15/18/56/76/123。'),
        'convention': {
            'type_field': 'thread+0x814（1 字节 Variant 类型）',
            'value_field': 'thread+0x818',
            'types': {'0': 'false / null', '1': 'true (bool)', '2': 'int',
                      '5': 'float', '6': 'str / 其它'},
            'thread_reset_sites': resets,
            'thread_reset_note': ('这三处伴随 +0x810 让出 / +0x808 状态 / +0x820 计数，'
                                  '是线程让出或返回时的复位，不是命令返回值。'),
        },
        'bool_commands': bool_cmds,
        'commands': cmds,
        'engine_status': ENGINE,
        'textprint_script_usage': {'sites': tp_sites, 'reads_return': tp_reads,
                                   'note': '脚本不读 TextPrint 的返回值 ⇒ 我们不实现也无人受害'},
        'open': ['44/47/59 等 *Test 命令没有 `movb $1,0x814` 写点：它们要么返回 int 0/1'
                 '（类型 2），要么根本不设返回值 —— 需要逐个 handler 读它的 0x814/0x818 写法',
                 '0x43B5F0 等辅助函数的返回值与本表无关（不是命令 handler）'],
    }

    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if old.get('bool_commands') != bool_cmds:
            print('FAIL: bool 命令集合变了：%r -> %r'
                  % (old.get('bool_commands'), bool_cmds))
            return 1
        if old.get('convention') != doc['convention']:
            print('FAIL: 约定表（含三处线程复位）与现场不一致')
            return 1
        print('ok: 命令返回类型表一致；bool 命令 = %r' % (bool_cmds,))
        return 0

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('bool 返回命令: %r' % (bool_cmds,))
    print('线程复位（排除）: %r' % ([r['pc'] for r in resets],))
    print('TextPrint 脚本调用 %d 处，读返回值 %d 处' % (tp_sites, tp_reads))
    print('-> %s (%d 条命令有返回写点)' % (OUT, len(cmds)))
    return 0


if __name__ == '__main__':
    sys.exit(main())