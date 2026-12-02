#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-cmd-stubs.py —— 找出**空实现**的脚本命令（handler 只有 `ret $0x4`）。

为什么（第 222 轮）：
  `work/vm_id_handler.json` 给出 148 条命令 → handler 地址。若某个 handler 的全部指令
  就是一条 `ret $0x4`（argc=1 的标准返回），那么这条命令在 exe 侧**什么都不做** ⇒
  实现时必须做成 no-op，且不能拿它当任何行为的证据。

产物 `ref/cmd-stubs.json`（只含命令 id/名字/地址，不含游戏数据）。
用法：
  python scripts/extract-cmd-stubs.py            # 打印 + 写 json
  python scripts/extract-cmd-stubs.py --check    # 只比对冻结 json
"""
import argparse
import io
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
HANDLERS = os.path.join(ROOT, 'work', 'vm_id_handler.json')
OUT = os.path.join(ROOT, 'ref', 'cmd-stubs.json')

LINE_RE = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')
STUB_RE = re.compile(r'^ret\s+\$0x4$')


def load_asm(path):
    rows = {}
    with open(path, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            m = LINE_RE.match(line.rstrip('\n'))
            if m:
                rows[int(m.group(1), 16)] = m.group(3).strip()
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM) or not os.path.isfile(HANDLERS):
        print('SKIP: work/iroseka_HD.asm 或 work/vm_id_handler.json 缺失')
        return 0
    asm = load_asm(ASM)
    cmds = json.load(io.open(HANDLERS, encoding='utf-8'))
    by_handler = defaultdict(list)
    for c in cmds:
        by_handler[c['handler']].append(c)

    stubs = []
    for addr, group in sorted(by_handler.items()):
        text = asm.get(addr)
        if text is None or not STUB_RE.match(text):
            continue
        nxt = asm.get(addr + 3, '')
        stubs.append({
            'handler': '0x%06X' % addr,
            'handler_instr': text,
            'next_instr_at_+3': nxt,
            'ids': [{'id': c['id'], 'name': c['name'], 'argc': c['argc']}
                    for c in sorted(group, key=lambda x: x['id'])],
        })
    res = {
        'schema': 'fvp-cmd-stubs/1',
        'source': ['work/vm_id_handler.json', 'work/iroseka_HD.asm'],
        'rule': ('a command is a stub when its handler\'s instruction at that exact '
                 'address is `ret $0x4` (the argc=1 no-op return)'),
        'stub_handlers': len(stubs),
        'stub_commands': sum(len(s['ids']) for s in stubs),
        'stubs': stubs,
    }
    if a.check:
        if not os.path.isfile(OUT):
            print('check: FAIL missing ref/cmd-stubs.json')
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if (old.get('stub_handlers') != res['stub_handlers']
                or old.get('stub_commands') != res['stub_commands']):
            print('check: FAIL 计数变化')
            return 1
        print('check: OK（%d 个空 handler / %d 条命令）'
              % (res['stub_handlers'], res['stub_commands']))
        return 0
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(res, ensure_ascii=False, indent=1))
    print('stub handlers: %d   stub commands: %d'
          % (res['stub_handlers'], res['stub_commands']))
    for s in stubs:
        print('  %s %-10s  argc=%s   ids=%s'
              % (s['handler'], s['handler_instr'],
                 [i['argc'] for i in s['ids']],
                 ', '.join('%d %s' % (i['id'], i['name']) for i in s['ids'])))
    print('wrote', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())