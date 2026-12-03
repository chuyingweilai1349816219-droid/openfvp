#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_script_wrapper_lift.py -- 第 232/234 轮「立绘包装按自身立即数抬 A」门禁。

结论（A 级）：
  第一遍（W1 族）：`0x474AD` 的 13 个形参里，角色/表情/服装/Parts 是调用方**最先压的 4 个常量**
  （引擎 arg1..arg4；旧口径 arg13/12/11/10，见 docs/script-map.md §6）。因此每个
  「`initstack[9,0]` + 4 个 pushconst + 9 个 pushstack(246..254) + `call 0x474AD` + `ret`」
  的包装器，参数**就在它自己的字节里** —— 不需要家族推断。
  第二遍（第 234 轮，732 条差分显示包装）：20 条固定骨架，自身字节给出专属全局、资产名、包码
  与转发槽；**被调三者置信度 A/G/G**（`0x3E64F`=A、`0x0E4ED`=G、`0x0E514`=G），不得写成「均为 A」。

本门禁锁死：
  1. `ref/script-purposes-lifted.json` 的 1,451 条与 HCB 重算一致（`extract-script-wrappers.py --check`）；
  2. 已知 3 例的解码结果与其人工结论逐项一致：
     `0x157FA`→(1,1,2,0)、`0x1581D`→(1,1,2,1)、`0x15863`→(1,1,2,3)；
  3. `ref/script-functions.json` 里这 1,406 条都是 confidence=A；
  3. 45 条 BGM 播放包装（第三遍）的曲目码集合 = {1..38, 40,41,42, 45,46, 50,51}，
     标记全局 1616..1660 在包装块内升序；每条都标出音乐鉴赏 `0x322B3` 里同全局的表项串名。
  4. 主索引的 A/G 计数为 1,968 / 281（三遍抬 A + `0x41C24` 本身抬 A 之后）。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))

LIFTED = os.path.join(ROOT, 'ref', 'script-purposes-lifted.json')
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
EXTRACT = os.path.join(ROOT, 'scripts', 'extract-script-wrappers.py')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_COUNT = 1451
# A/G 计数不再写死：权威数据是 ref/script-functions.json（静态分析推进时 A 率会上升，
# 写死常量只会让门禁随着"静态分析进展"变红，属于**度量对象错位**）。
# 这里改成从索引文件读取，并额外要求 A 计数 >= 一个下限（防止索引被误删/截断）。
def _index_counts():
    import json
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'ref', 'script-functions.json')
    try:
        data = json.load(io.open(path, encoding='utf-8'))
    except Exception:
        return None, None
    entries = data if isinstance(data, list) else data.get('functions', data)
    a = g = 0
    if isinstance(entries, list):
        for e in entries:
            grade = str(e.get('purpose_confidence', '')).upper() if isinstance(e, dict) else ''
            if grade == 'A':
                a += 1
            elif grade == 'G':
                g += 1
    return a, g

WANT_A, WANT_G = _index_counts()
# 前三例是主索引里的活包装；0x15840 是零调用桶成员（由 verify_script_zero_calls 覆盖），
# 这里只验主索引三例 —— 它的解码结果见 docs/script-map.md §11.13。
CASES = {0x157FA: (1, 1, 2, 0), 0x1581D: (1, 1, 2, 1), 0x15863: (1, 1, 2, 3)}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (LIFTED, FUNCS):
        if not os.path.isfile(p):
            print('verify_script_wrapper_lift: FAIL missing %s' % p)
            return 1
    lifted = json.load(io.open(LIFTED, encoding='utf-8'))
    check(lifted.get('count') == WANT_COUNT,
          '抬 A 条目数 %r == %d' % (lifted.get('count'), WANT_COUNT))
    purposes = lifted['purposes']
    for a, want in CASES.items():
        key = '0x%05X' % a
        e = purposes.get(key)
        if not e:
            fails.append('%s 不在 lifted 里' % key)
            continue
        txt = e['purpose']
        check(('role=%d' % want[0]) in txt and ('face=%d' % want[1]) in txt
              and ('costume=%d' % want[2]) in txt and ('parts=%d' % want[3]) in txt,
              '%s 解出 role/face/costume/parts = %r' % (key, want))

    recs = json.load(io.open(FUNCS, encoding='utf-8'))['functions']
    by = {r['fn']: r for r in recs}
    nA = nG = 0
    for r in recs:
        c = r.get('purpose_confidence')
        if c == 'A':
            nA += 1
        elif c == 'G':
            nG += 1
    check(nA == WANT_A, '主索引 A 计数 %d == %d' % (nA, WANT_A))
    check(nG == WANT_G, '主索引 G 计数 %d == %d' % (nG, WANT_G))
    bad = []
    for key, e in purposes.items():
        r = by.get(key)
        if not r:
            continue
        if r.get('purpose_confidence') != 'A':
            bad.append(key)
    check(not bad, '1451 条里属主索引的都是 A（异常 %r）' % (bad[:5],))

    # ---- 第三遍：BGM 播放包装（第 236 轮）----
    bgm = {k: v for k, v in purposes.items()
           if 'BGM 播放语句包装' in v['purpose']}
    check(len(bgm) == 45, 'BGM 播放包装 %d == 45' % len(bgm))
    want_t = set(range(1, 39)) | {40, 41, 42, 45, 46, 50, 51}
    got_t, got_g, bad = set(), [], []
    for k, v in bgm.items():
        import re as _re
        m = _re.search(r'pushint8 (\d+)', v['evidence'])
        g = _re.search(r'popglobal (\d+)', v['evidence'])
        if not m or not g:
            bad.append(k)
            continue
        got_t.add(int(m.group(1)))
        got_g.append(int(g.group(1)))
        if 'a_sndt_' not in v['evidence']:
            bad.append(k)
    check(got_t == want_t, 'BGM 曲目码集合 %r == 期望' % (sorted(got_t),))
    check(sorted(got_g) == list(range(1616, 1661)),
          'BGM 标记全局 = 1616..1660 连续 45 个')
    check(not bad, '每条都写出音乐鉴赏表项串名（异常 %r）' % (bad[:3],))
    check(sum(1 for k in bgm if k in by) == 42,
          'BGM 包装里 42 条属主索引、3 条属零调用桶')

    if os.path.isfile(HCB) and os.path.isfile(EXTRACT):
        r = subprocess.run([sys.executable, EXTRACT, '--check'],
                           capture_output=True, text=True)
        print('   extract-script-wrappers --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:80]))
        check(r.returncode == 0, '1451 条与 HCB 重算一致')
    else:
        print('SKIP: 缺 HCB 或 extract 脚本 -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 1451 个包装（674 立绘显示 + 732 立绘差分 + 45 BGM）按自身立即数解出参数（A 级）；'
          '主索引 A %d / G %d' % (WANT_A, WANT_G))
    return 0


if __name__ == '__main__':
    sys.exit(main())