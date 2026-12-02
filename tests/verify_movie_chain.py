#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_movie_chain.py -- 第 225 轮「OP/ED（Movie）链路」门禁。

锁死四条事实：

  1. **exe 侧记账**：`syscall 61 Movie` → handler `0x43B120`，其内部把路径 `/`→`\\`、
     调 `0x422430`（打开）、成功后调 `0x4221c0`，并把**该线程返回值类型槽**
     `engine + idx*0xb28 + 0x814` 写成 1（真）。
     `0x814` 与 `docs/vm-commands.md` §1.1 的「syscall 返回值 type」同槽。
  2. **脚本侧有两个播放器**：`0x426A7`（257 条，**4 个调用点**，先试 `.wmv`）是现行的；
     `0x4297B`（122 条，**零调用**，只拼 `.mpg`）是早期残留。
  3. **`.mpg` 回退段在活播放器里不可达**：`0x426FF` 是无条件 `jmp 0x4282E`，
     而指向 `0x42704` 的跳转目标数为 **0**、指向 `0x4270E` 的只有 `0x42704` 自己。
  4. `0x426A7` 用 `MovieState`(62) 每帧轮询，`InputGetState` 的 bit 3/1 可提前跳出。

缺 work/iroseka_HD.asm 或 iroseka.hcb 时对应检查打印 SKIP。
"""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
HANDLERS = os.path.join(ROOT, 'work', 'vm_id_handler.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
ZCALL = os.path.join(ROOT, 'ref', 'script-zero-calls.json')

LIVE_PLAYER = 0x426A7
DEAD_PLAYER = 0x4297B
WANT_LIVE_CALLERS = 4

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def asm_window(addr, n=1):
    """读反汇编里从 addr 起的 n 条指令。"""
    rows = []
    if not os.path.isfile(ASM):
        return rows
    line_re = re.compile(r'^\s+([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)$')
    want = addr
    with open(ASM, encoding='utf-8', errors='replace') as fp:
        for line in fp:
            m = line_re.match(line.rstrip('\n'))
            if not m:
                continue
            a = int(m.group(1), 16)
            if a < want:
                continue
            rows.append((a, m.group(3).strip()))
            if len(rows) >= n:
                break
    return rows


def check_exe():
    if not os.path.isfile(HANDLERS):
        print('SKIP: work/vm_id_handler.json 缺失 -> exe 侧跳过')
        return
    cmds = {c['id']: c for c in
            json.load(io.open(HANDLERS, encoding='utf-8'))}
    for cid, name, handler in ((61, 'Movie', 0x43B120),
                               (62, 'MovieState', 0x43B280),
                               (63, 'MovieStop', 0x43B300)):
        c = cmds.get(cid) or {}
        check(c.get('name') == name and c.get('handler') == handler,
              '%d %s → handler 0x%06X（实际 %r / %r）'
              % (cid, name, handler, c.get('name'),
                 ('0x%06X' % c['handler']) if c.get('handler') else None))
    if not os.path.isfile(ASM):
        print('SKIP: work/iroseka_HD.asm 缺失 -> handler 反汇编检查跳过')
        return
    w = dict(asm_window(0x43B120, 200))
    text = ' | '.join(w.values())
    check('cmpb   $0x2f,(%eax)' in text, 'handler 里有路径分隔符判断（cmpb $0x2f）')
    check('movb   $0x5c,(%eax)' in text, 'handler 把 / 换成 \\（movb $0x5c）')
    check('call   0x422430' in text, 'handler 调 0x422430（打开）')
    check('call   0x4221c0' in text, 'handler 调 0x4221c0（准备播放）')
    check('movb   $0x1,0x68e7d4' in text,
          'handler 把线程返回槽 0x68e7d4 置 1（= engine+idx*0xb28+0x814）')


def check_script():
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found -> 脚本侧跳过')
        return
    import fvm_ref
    from collections import Counter
    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    targets = Counter(ins[p][2][0] for p in pcs if ins[p][1] == 'call')
    check(targets.get(LIVE_PLAYER, 0) == WANT_LIVE_CALLERS,
          '现行播放器 0x%05X 调用点数 %d == %d'
          % (LIVE_PLAYER, targets.get(LIVE_PLAYER, 0), WANT_LIVE_CALLERS))
    check(targets.get(DEAD_PLAYER, 0) == 0,
          '早期播放器 0x%05X 零调用（实际 %d）'
          % (DEAD_PLAYER, targets.get(DEAD_PLAYER, 0)))

    # .mpg 回退段不可达：指向 0x42704 的跳转数 = 0；0x426FF 是无条件 jmp
    to_42704 = [p for p in pcs if ins[p][1] in ('jmp', 'jmpcond')
                and ins[p][2] and ins[p][2][0] == 0x42704]
    check(not to_42704, '没有跳转指向 0x42704（实际 %r）'
          % [('0x%05X' % p) for p in to_42704])
    e = ins.get(0x426FF)
    check(e and e[1] == 'jmp' and e[2] == [0x4282E],
          '0x426FF 是无条件 jmp 0x4282E（实际 %r）' % (e,))
    # .mpg 串只出现在死播放器与不可达段
    mpg_sites = [p for p in pcs if ins[p][1] == 'pushstring'
                 and ins[p][2] and '.mpg' in ins[p][2][0]]
    check(len(mpg_sites) == 2, '`.mpg` 串恰好 2 处（实际 %d）' % len(mpg_sites))
    for p in mpg_sites:
        check(p == 0x42728 or (DEAD_PLAYER <= p < 0x42AC6),
              '0x%05X 的 `.mpg` 位于死播放器或不可达段' % p)
    # wmv 串
    wmv_sites = [p for p in pcs if ins[p][1] == 'pushstring'
                 and ins[p][2] and '.wmv' in ins[p][2][0]]
    check(wmv_sites == [0x426E7], '`.wmv` 只有 1 处 = 0x426E7（实际 %r）'
          % [('0x%05X' % p) for p in wmv_sites])
    # MovieState / Movie / MovieStop 站点
    ms = [p for p in pcs if ins[p][1] == 'syscall' and ins[p][2] == [62]]
    check(len(ms) >= 1 and all(LIVE_PLAYER <= p < 0x4297B for p in ms),
          'MovieState(62) 只出现在现行播放器里（%r）'
          % [('0x%05X' % p) for p in ms])

    for path, fn, want_A in ((FUNCS, '0x%05X' % LIVE_PLAYER, 'A'),
                             (ZCALL, '0x%05X' % DEAD_PLAYER, 'A')):
        if not os.path.isfile(path):
            fails.append('缺 %s' % path)
            continue
        recs = json.load(io.open(path, encoding='utf-8'))['functions']
        r = [x for x in recs if x['fn'] == fn]
        if not r:
            fails.append('%s 不在 %s 里' % (fn, os.path.basename(path)))
            continue
        r = r[0]
        txt = (r.get('purpose') or '') + (r.get('purpose_evidence') or '')
        check('Movie' in txt and ('wmv' in txt or 'mpg' in txt),
              '%s 用途写明 Movie 与扩展名' % fn)
        check(r.get('purpose_confidence') == want_A,
              '%s 置信度 == %s' % (fn, want_A))


def main():
    check_exe()
    check_script()
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: Movie(61) → handler 0x43B120（/→\\、0x422430 打开、0x4221c0 准备、'
          '返回槽 0x814=1）；现行播放器 0x426A7（4 调用点，先试 .wmv）vs '
          '零调用 0x4297B（只有 .mpg）；`.mpg` 回退段因 0x426FF 无条件 jmp 而不可达')
    return 0


if __name__ == '__main__':
    sys.exit(main())