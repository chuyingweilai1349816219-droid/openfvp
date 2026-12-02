#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-frame-layout.py —— 从 exe 的四个 handler 提取**栈帧布局与形参槽位公式**。

为什么需要它（第 221 轮）：
  `docs/` 里对「arg1」有两套相反的编号方向（0x474AD 用「arg1 = 最后压栈」，
  §4.31 的 0x3B220 用「arg1 = 最先压栈」）。形参标签是我们起的，但**槽位是引擎定的**，
  所以先把引擎侧的槽位公式从 handler 里提出来，再按它统一口径。

证据（全部在 work/iroseka_HD.asm，地址 = exe VA）：
  * opcode 0x01 initstack → handler 0x445890：读两个有符号字节 → `call 0x444580`
  * opcode 0x02 call      → handler 0x4458c0：把返回地址写进新帧头，`0x820` 不动
  * opcode 0x10 pushstack → handler 0x445c20：`movsbl` 取下标 → `0x824 + idx` 取帧条目
  * 帧初始化             → helper 0x444580：帧头 8 字节（byte0 = argc，byte1 = ?，
    +0xa = 返回地址）、之后按第二个操作数清零 N 个 8 字节条目（= locals）

产物 `ref/exe-frame-layout.json`（只含结构常量，不含游戏数据）。
用法：
  python scripts/extract-exe-frame-layout.py            # 打印 + 写 json
  python scripts/extract-exe-frame-layout.py --check    # 只比对（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
OUT_JSON = os.path.join(ROOT, 'ref', 'exe-frame-layout.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')

# 必须出现在窗口里的关键指令（模式 → 结论）
WINDOWS = {
    0x445890: ('opcode 0x01 initstack',
               [(r'mov\s+0x81c\(%ecx\),%eax', '0x81c = 当前 pc'),
                (r'movsbl\s+\(%edx,%eax,1\),%esi', '第一个操作数按有符号字节读'),
                (r'call\s+0x444580', '交给帧初始化 helper（参数 = 两个操作数）')]),
    0x4458c0: ('opcode 0x02 call',
               [(r'mov\s+0x820\(%ecx\),%eax', '0x820 = 栈顶条目下标'),
                (r'mov\s+%dx,0xa\(%ecx,%eax,8\)', '帧头 +0xa = 返回地址（8 字节/条目）'),
                (r'cmpl\s+\$0x100,0x820\(%ecx\)', '栈深上限 0x100'),
                (r'8b 04 10|mov\s+\(%eax,%edx,1\),%eax', '读出 call 目标地址')]),
    0x445c20: ('opcode 0x10 pushstack',
               [(r'mov\s+0x824\(%ecx\),%edx', '0x824 = 当前帧基准（第一个 local 的下标）'),
                (r'add\s+%esi,%edx', '源条目下标 = 帧基准 + 有符号下标'),
                (r'movsbl\s+\(%esi,%edx,1\),%esi', '下标按有符号字节读'),
                (r'0x8\(%ecx,%edx,8\)', '条目步长 8 字节')]),
    0x444580: ('帧初始化 helper 0x444580',
               [(r'mov\s+0x4\(%esp\),%dl', '操作数1 → 帧头 byte0（= argc）'),
                (r'mov\s+%dl,\(%eax\)', '写帧头 byte0'),
                (r'mov\s+0x8\(%esp\),%edx', '操作数2 = 清零条目数（= locals）'),
                (r'movb\s+\$0x0,\(%eax\)', 'locals 逐条清 0'),
                (r'ret\s+\$0x8', '两个操作数')]),
}

FORMULA = {
    'entry_bytes': 8,
    'header_offsets': {'argc': 0, 'ret_pc': 0xa},
    'vm_fields': {'0x81c': 'pc', '0x820': 'stack_top_entry_index',
                  '0x824': 'frame_base_entry_index (= first local)'},
    'initstack_operands': ['argc', 'locals'],
    'arg_slot_formula': 'slot(i) = 254 + i - argc',
    'argc_slot_formula': 'arg1_slot = 255 - argc',
    'arg1_meaning': '第一个压栈的实参（引擎 args[0]）',
    'old_convention': ('docs 里若写 argN = 255 - slot，那是「arg1 = 最后压栈」的旧编号；'
                       '换算 i_new = argc + 1 - i_old'),
    'evidence': {
        'initstack': '0x445890', 'call': '0x4458c0', 'pushstack': '0x445c20',
        'frame_helper': '0x444580',
        'checked_in_hcb': {
            '0x235C9 (initstack[1,0])': 'uses slot 254 = arg1',
            '0x23804 (initstack[2,0])': 'uses slot 253/254 = arg1/arg2',
            '0x3B220 (initstack[8,21])': 'uses slot 247..254 = arg1..arg8',
            '0x3E64F (initstack[10,0])': 'uses slot 245..254 = arg1..arg10',
        },
    },
}


def load_asm(path):
    rows = []
    with open(path, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            m = LINE_RE.match(line.rstrip('\n'))
            if m:
                rows.append((int(m.group(1), 16), m.group(3).strip()))
    return rows


def window(rows, start, max_instr=60):
    out = []
    for addr, text in rows:
        if addr < start:
            continue
        out.append((addr, text))
        if text.startswith('ret') or len(out) >= max_instr:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: work/iroseka_HD.asm not found')
        return 0
    rows = load_asm(ASM)
    result = {'schema': 'fvp-exe-frame-layout/1',
              'note': '从 exe handler 静态分析提取的运行时栈帧结构（A 类事实）；'
                      '由 scripts/extract-exe-frame-layout.py 生成',
              **FORMULA, 'handlers': {}}
    fails = []
    for start, (name, checks) in WINDOWS.items():
        win = window(rows, start)
        text = '\n'.join(t for _, t in win)
        got = []
        for pat, why in checks:
            ok = re.search(pat, text) is not None
            got.append({'pattern': pat, 'meaning': why, 'found': ok})
            if not ok:
                fails.append('%s (0x%05X): 找不到 `%s`' % (name, start, pat))
        result['handlers']['0x%05X' % start] = {
            'name': name, 'instr': len(win), 'checks': got}
    if a.check:
        if not os.path.isfile(OUT_JSON):
            print('check: FAIL missing ref/exe-frame-layout.json')
            return 1
        old = json.load(io.open(OUT_JSON, encoding='utf-8'))
        for k in ('entry_bytes', 'header_offsets', 'vm_fields',
                  'arg_slot_formula', 'arg1_meaning'):
            if old.get(k) != result.get(k):
                fails.append('%s 与冻结 JSON 不一致' % k)
        if fails:
            print('check: FAIL (%d)' % len(fails))
            for f in fails:
                print('  -', f)
            return 1
        print('check: OK（4 个 handler 的关键指令都在，公式与冻结 JSON 一致）')
        return 0
    io.open(OUT_JSON, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(result, ensure_ascii=False, indent=1))
    print(json.dumps({k: result[k] for k in
                      ('entry_bytes', 'argc_slot_formula', 'arg_slot_formula',
                       'arg1_meaning')}, ensure_ascii=False, indent=1))
    for k, v in result['handlers'].items():
        print('%s %-28s %d instr  checks %d/%d'
              % (k, v['name'], v['instr'],
                 sum(1 for c in v['checks'] if c['found']), len(v['checks'])))
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('wrote', OUT_JSON)
    return 0


if __name__ == '__main__':
    sys.exit(main())