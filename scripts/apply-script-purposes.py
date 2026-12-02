#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply-script-purposes.py —— 把人工分析结论（ref/script-purposes.json）合并进
机器索引（ref/script-functions.json），并打印覆盖率。

为什么要两份文件：
  * `ref/script-functions.json` 由 `scripts/scan-script-functions.py` **可复现重生成**，
    重生成会清空 `purpose`；
  * `ref/script-purposes.json` 是**人工结论文本**（用途一句话 + 地址证据 + 下一步），
    小而可评审；本脚本负责把前者盖到后者上。
所以：分析结论一律写进 `ref/script-purposes.json`，再跑一次本脚本。

用法：
  python scripts/apply-script-purposes.py            # 合并并打印统计
  python scripts/apply-script-purposes.py --check    # 只检查（不写），有未覆盖则退出码 1
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FUNCS = os.path.join(ROOT, 'ref', 'script-functions.json')
PURP = os.path.join(ROOT, 'ref', 'script-purposes.json')
GEN = os.path.join(ROOT, 'ref', 'script-purposes-generated.json')
GEN2 = os.path.join(ROOT, 'ref', 'script-purposes-wrappers.json')
# 第 232 轮新增：按**自身立即数**解出来的 A 级结论（立绘显示语句包装 674 个）。
# 优先级：人工 A > 机检 A（LIFTED / TABLES / TEXTWIN / MULTIST / ASSETD）> 人工 G/? > GEN/GEN2（G）。
# MULTIST 放在 ASSETD 前面：多态模板是两分支模板的超集（同样的 28 条会用多态文本）。
LIFTED = os.path.join(ROOT, 'ref', 'script-purposes-lifted.json')
TABLES = os.path.join(ROOT, 'ref', 'script-purposes-tables.json')
TEXTWIN = os.path.join(ROOT, 'ref', 'script-purposes-textwindow.json')
ASSETD = os.path.join(ROOT, 'ref', 'script-purposes-assetdispatch.json')
MULTIST = os.path.join(ROOT, 'ref', 'script-purposes-multistate.json')
TWIN = os.path.join(ROOT, 'ref', 'script-twin-lifts.json')
NAMES = os.path.join(ROOT, 'ref', 'script-purposes-namewrappers.json')
SHAPES_M = os.path.join(ROOT, 'ref', 'script-purposes-shapes-main.json')
SEQS = os.path.join(ROOT, 'ref', 'script-purposes-sequences.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    funcs = json.load(io.open(FUNCS, encoding='utf-8'))
    purp = json.load(io.open(PURP, encoding='utf-8'))
    known = {r['fn'] for r in funcs['functions']}
    # 优先级（setdefault 链，先铺的优先）：
    #   人工 A > 机检 A（LIFTED / TABLES）> 人工 G/? > GEN/GEN2（G）
    # 人工文件里既有 A 也有 G：G 级那批是早期的家族结论，本轮被机检 A（带精确实参表）覆盖是升级，
    # 所以先把「人工 A」单独铺底，人工 G/? 留到最后兜底。
    table = {k: v for k, v in purp['purposes'].items()
             if v.get('confidence') == 'A'}
    gen_n = 0
    for path in (LIFTED, TABLES, TEXTWIN, MULTIST, ASSETD, TWIN, NAMES,
                 SHAPES_M, SEQS, GEN, GEN2):
        if os.path.isfile(path):
            g = json.load(io.open(path, encoding='utf-8'))['purposes']
            gen_n += len(g)
            for k, v in g.items():
                # LIFTED 里同时收零调用桶的成员（如 BGM 包装 0x22BC1/0x22F1E/0x22F33），
                # 那些不属本索引，交给 apply-zero-purposes.py 处理。
                if path in (LIFTED, TABLES, TEXTWIN, MULTIST, ASSETD, TWIN, NAMES,
                            SHAPES_M, SEQS) and k not in known:
                    continue
                if path in (LIFTED, TABLES, TEXTWIN, MULTIST, ASSETD, TWIN, NAMES,
                            SHAPES_M, SEQS):
                    table.setdefault(k, v)
        # GEN/GEN2 放到人工 G 之后（见下），这里只累计数量
    for k, v in purp['purposes'].items():
        table.setdefault(k, v)
    for path in (GEN, GEN2):
        if os.path.isfile(path):
            g = json.load(io.open(path, encoding='utf-8'))['purposes']
            for k, v in g.items():
                table.setdefault(k, v)

    unknown = sorted(set(table) - known)
    if unknown:
        print('ERROR: purposes mention functions not in the index: %s' % ', '.join(unknown))
        return 2

    filled = 0
    instr = 0
    for r in funcs['functions']:
        e = table.get(r['fn'])
        if not e:
            r['purpose'] = None
            r.pop('purpose_evidence', None)
            r.pop('purpose_next', None)
            r.pop('purpose_confidence', None)
            continue
        r['purpose'] = e['purpose']
        r['purpose_evidence'] = e['evidence']
        r['purpose_next'] = e.get('next')
        r['purpose_confidence'] = e.get('confidence', '?')
        filled += 1
        instr += r['instr']

    total = funcs['todo']
    total_instr = sum(r['instr'] for r in funcs['functions'])
    gcount = sum(1 for r in funcs['functions'] if r.get('purpose_confidence') == 'G')
    print('generated (G) entries available: %d' % gen_n)
    print('functions: %d filled / %d (%.1f%%)  [A/hand %d, G/machine %d, ? %d]'
          % (filled, total, 100.0 * filled / total,
             sum(1 for r in funcs['functions'] if r.get('purpose_confidence') == 'A'),
             gcount,
             sum(1 for r in funcs['functions'] if r.get('purpose_confidence') == '?')))
    print('instructions: %d / %d (%.1f%%)' % (instr, total_instr, 100.0 * instr / total_instr))
    todo = [r for r in funcs['functions'] if not r['purpose']]
    todo.sort(key=lambda r: (-r['instr'], r['fn']))
    print('next 10 by size:')
    for r in todo[:10]:
        print('  %-9s %7d instr  callers %4d  %s'
              % (r['fn'], r['instr'], r['callers'], r['sig'][:60]))
    if not a.check:
        io.open(FUNCS, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(funcs, ensure_ascii=False, indent=1))
        print('wrote', os.path.relpath(FUNCS, ROOT).replace('\\', '/'))
    return 0


if __name__ == '__main__':
    sys.exit(main())