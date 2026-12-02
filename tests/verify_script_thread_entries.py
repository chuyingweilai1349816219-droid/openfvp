#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_thread_entries.py -- 第 219 轮「线程入口口径」+「g74 四值」门禁。

两条结论都只依赖 iroseka.hcb 字节与 ref/ 里的冻结数据，不跑游戏、不看截图。

一、线程入口口径（第 219 轮订正，A 类）
   旧口径 = 任意 pushint16/32 的立即数恰好等于某个 initstack 入口。会误判数值巧合。
   新口径 = 只认 `syscall 136 ThreadStart` 前一条 `pushint16/32` 的立即数
            （ThreadStart argc=2，地址是最后压的那个参数）。

   期望：39 处 ThreadStart 站点；24 个不同入口；其中 19 个 callers==0（kind=thread）。
   3 个旧误判全部是 prim id 巧合：
     0x00308  ← pushint16 776   （776   = 0x308  ）
     0x01C52  ← pushint16 7250  （7250  = 0x1C52 ）
     0x1A214  ← pushint32 107028（107028 = 0x1A214）
   这 3 个在 ref/script-functions.json 里必须是 kind=never_called + preseen=true，
   即归入零调用收尾桶，但保留已有用途结论。

二、g74 符号表（第 219 轮订正「三态」→ 四值 -1/0/1/3）
   9 个写点（popglobal 74）、18 个读点（pushglobal 74）。

缺 iroseka.hcb 时只校验冻结 JSON 自身的一致性（打印 SKIP，不伪造通过）。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

CALLGRAPH = os.path.join(ROOT, 'ref', 'script-callgraph.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

# ---- 期望值（写死一份，JSON 与 HCB 两边都必须与之一致）---------------------
WANT_THREAD_START_SITES = 39
WANT_ENTRIES = 24
WANT_NEVER_BUT_PUSHED = 19
WANT_NEVER_ONLY = 1189
WANT_NEVER_CALLED = 1208
WANT_CALLED = 2227
WANT_PRESEEN = 3
WANT_TODO = 2249

# 19 个 callers==0 的真线程入口
WANT_THREAD = {
    0x1533A, 0x1539B, 0x153FD, 0x43EDE, 0x533C1, 0x5AAEC, 0x5C079,
    0x72FD7, 0x7680D, 0x76AA2, 0x76DE1, 0x77464, 0x777EC, 0x77A8D,
    0x78064, 0x784ED, 0x7BCF0, 0x7C1B5, 0x7C227,
}
# 另外 5 个既被 call 又被 ThreadStart 启动（计入「被调用」桶）
WANT_CALLED_THREAD = {0x3FBDC, 0x403BD, 0x40A53, 0x410D1, 0x5C52C}
# 旧口径误判的三例 → (触发立即数, 所在 push 指令地址)
WANT_FALSE = {
    0x00308: (776, 0x23679),
    0x01C52: (7250, 0x16B464),
    0x1A214: (107028, 0x21B924),
}

WANT_G74_WRITES = 9
WANT_G74_READS = 18
WANT_G74_VALUES = {-1, 0, 1, 3}


def check_frozen(cg, fn):
    fails = []
    if cg.get('never_but_pushed') != WANT_NEVER_BUT_PUSHED:
        fails.append('callgraph.never_but_pushed = %r != %d'
                     % (cg.get('never_but_pushed'), WANT_NEVER_BUT_PUSHED))
    if cg.get('never_only') != WANT_NEVER_ONLY:
        fails.append('callgraph.never_only = %r != %d'
                     % (cg.get('never_only'), WANT_NEVER_ONLY))
    if cg.get('thread_start_sites') != WANT_THREAD_START_SITES:
        fails.append('callgraph.thread_start_sites = %r != %d'
                     % (cg.get('thread_start_sites'),
                        WANT_THREAD_START_SITES))
    if cg.get('thread_entries') != WANT_ENTRIES:
        fails.append('callgraph.thread_entries = %r != %d'
                     % (cg.get('thread_entries'), WANT_ENTRIES))
    if cg.get('never_called') != WANT_NEVER_CALLED:
        fails.append('callgraph.never_called = %r != %d'
                     % (cg.get('never_called'), WANT_NEVER_CALLED))
    if cg.get('never_called') - cg.get('never_but_pushed') != cg.get('never_only'):
        fails.append('callgraph: never_called - never_but_pushed != never_only')

    for key, want in (('called', WANT_CALLED), ('thread', WANT_NEVER_BUT_PUSHED),
                      ('preseen', WANT_PRESEEN), ('todo', WANT_TODO)):
        if fn.get(key) != want:
            fails.append('script-functions.%s = %r != %d'
                         % (key, fn.get(key), want))
    recs = fn.get('functions') or []
    if len(recs) != WANT_TODO:
        fails.append('script-functions 记录数 %d != %d' % (len(recs), WANT_TODO))
    th = {r['fn'] for r in recs if r.get('kind') == 'thread'}
    want_th = {'0x%05X' % a for a in WANT_THREAD}
    if th != want_th:
        fails.append('kind=thread 集合不符：多 %r 少 %r'
                     % (sorted(th - want_th), sorted(want_th - th)))
    for a in WANT_FALSE:
        key = '0x%05X' % a
        r = [x for x in recs if x['fn'] == key]
        if not r:
            fails.append('%s 不在索引里' % key)
            continue
        r = r[0]
        if r.get('kind') != 'never_called':
            fails.append('%s kind = %r != never_called' % (key, r.get('kind')))
        if not r.get('preseen'):
            fails.append('%s 缺 preseen=true' % key)
        if not r.get('purpose'):
            fails.append('%s 的已有人工用途被丢了' % key)
    return fails


def check_hcb():
    import fvm_ref
    data = io.open(HCB, 'rb').read()
    ins = fvm_ref.Code(data, 'cp932').instr
    pcs = sorted(ins)
    pos = {p: i for i, p in enumerate(pcs)}
    funcset = {p for p in pcs if ins[p][1] == 'initstack'}
    callers = {}
    for p in pcs:
        if ins[p][1] == 'call':
            callers[ins[p][2][0]] = callers.get(ins[p][2][0], 0) + 1
    fails = []

    # 1) ThreadStart 站点 39 处，且每个站点前一条都是压入口地址的字面量
    sites = []
    for p in pcs:
        if ins[p][1] == 'syscall' and ins[p][2] == [136]:
            sites.append(p)
    if len(sites) != WANT_THREAD_START_SITES:
        fails.append('ThreadStart 站点 %d != %d'
                     % (len(sites), WANT_THREAD_START_SITES))
    entries = set()
    bad = []
    for p in sites:
        prev = ins[pcs[pos[p] - 1]]
        if prev[1] not in ('pushint16', 'pushint32') or not prev[2]:
            bad.append('0x%05X 前一条不是字面量压栈' % p)
            continue
        v = prev[2][0]
        if v not in funcset:
            bad.append('0x%05X 压的不是函数入口（0x%05X）' % (p, v))
            continue
        entries.add(v)
    fails += bad
    if entries != WANT_THREAD | WANT_CALLED_THREAD:
        fails.append('入口集合不符：多 %r 少 %r'
                     % (sorted(entries - (WANT_THREAD | WANT_CALLED_THREAD)),
                        sorted((WANT_THREAD | WANT_CALLED_THREAD) - entries)))
    zero = {v for v in entries if callers.get(v, 0) == 0}
    if zero != WANT_THREAD:
        fails.append('callers==0 的入口不符：多 %r 少 %r'
                     % (sorted(zero - WANT_THREAD), sorted(WANT_THREAD - zero)))
    for a in WANT_CALLED_THREAD:
        if callers.get(a, 0) == 0:
            fails.append('0x%05X 记为「也被 call」但 callers==0' % a)

    # 2) 三个误判：确实没有 ThreadStart 站点，且触发立即数就在给定地址
    for a, (imm, at_pc) in WANT_FALSE.items():
        if a in entries:
            fails.append('0x%05X 竟然真被 ThreadStart 启动' % a)
        e = ins.get(at_pc)
        ok = (e and e[1] in ('pushint16', 'pushint32') and e[2]
              and e[2][0] == imm)
        if not ok:
            fails.append('0x%05X 处不是 pushint16/32 %d（实为 %r）'
                         % (at_pc, imm, e))
        # 立即数 == 入口地址的十进制，这正是误判来源（数值巧合）
        if imm != a:
            fails.append('0x%05X 与立即数 %d 不相等，这不是数值巧合' % (a, imm))

    # 3) g74：9 写 / 18 读；写入值集合 = {-1,0,1,3}
    writes, reads = [], []
    for p in pcs:
        e = ins[p]
        if e[1] == 'popglobal' and e[2] == [74]:
            writes.append(p)
        elif e[1] == 'pushglobal' and e[2] == [74]:
            reads.append(p)
    if len(writes) != WANT_G74_WRITES:
        fails.append('g74 写点 %d != %d' % (len(writes), WANT_G74_WRITES))
    if len(reads) != WANT_G74_READS:
        fails.append('g74 读点 %d != %d' % (len(reads), WANT_G74_READS))
    # 每个写点的「值」由写点前的常数/neg 决定
    values = {}
    for p in writes:
        i = pos[p]
        prev = ins[pcs[i - 1]]
        if prev[1] == 'neg':
            values[p] = -ins[pcs[i - 2]][2][0]
        elif prev[1] in ('pushint8', 'pushint16', 'pushint32'):
            values[p] = prev[2][0]
    if set(values.values()) != WANT_G74_VALUES:
        fails.append('g74 写入值集合 %r != %r'
                     % (sorted(set(values.values())), sorted(WANT_G74_VALUES)))
    # -1 由 0x3E866 写入；3 由 0x590BC/0x590D3 写入
    for pc, want in ((0x3E866, -1), (0x590BC, 3), (0x590D3, 3),
                     (0x3E12F, 1), (0x3E139, 0), (0x363F6, 0)):
        if values.get(pc) != want:
            fails.append('0x%05X 的 g74 写入值 %r != %d'
                         % (pc, values.get(pc), want))
    # -1 的触发链：0x3E843..0x3E85D 是 g1552 的四值 OR
    chain = [p for p in pcs if 0x3E843 <= p <= 0x3E85D]
    n1552 = sum(1 for p in chain if ins[p][1] == 'pushglobal'
                and ins[p][2] == [1552])
    if n1552 != 4:
        fails.append('0x3E843..0x3E85D 里 g1552 读点 %d != 4' % n1552)
    return fails


def main():
    fails = []
    for path in (CALLGRAPH, FUNCS):
        if not os.path.isfile(path):
            print('verify_script_thread_entries: FAIL missing %s' % path)
            return 1
    cg = json.load(io.open(CALLGRAPH, encoding='utf-8'))
    fn = json.load(io.open(FUNCS, encoding='utf-8'))
    fails += check_frozen(cg, fn)
    if os.path.isfile(HCB):
        fails += check_hcb()
    else:
        print('SKIP: iroseka.hcb not found -> frozen JSON consistency only')
    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 39 处 ThreadStart / 24 个入口 / 19 个零调用线程入口（旧记 22）；'
          '3 个数值巧合（0x00308←776、0x01C52←7250、0x1A214←107028）'
          '归入零调用桶且保留用途；g74 为四值 -1/0/1/3（9 写 18 读）')
    return 0


if __name__ == '__main__':
    sys.exit(main())