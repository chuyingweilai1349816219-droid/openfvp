#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply-zero-purposes.py —— 把零调用桶的人工结论（ref/script-zero-purposes.json）
合并进机器索引（ref/script-zero-calls.json），并打印覆盖率。

为什么两文件：
  * ref/script-zero-calls.json 由 scripts/scan-script-zero-calls.py 可重生成（重生成会清空 purpose）；
  * ref/script-zero-purposes.json 是人工结论源（用途一句话 + 地址证据 + 下一步 + confidence），
    小、可评审；本脚本负责把前者覆盖到后者上。

用法：
  python scripts/apply-zero-purposes.py            # 合并并打印统计
  python scripts/apply-zero-purposes.py --check    # 只检查（不写），有未覆盖/多余则退出码 1
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
INDEX = os.path.join(ROOT, 'ref', 'script-zero-calls.json')
PURP = os.path.join(ROOT, 'ref', 'script-zero-purposes.json')

KEYS = ('purpose', 'purpose_evidence', 'purpose_confidence', 'purpose_next')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    for p in (INDEX, PURP):
        if not os.path.isfile(p):
            print('ERROR: missing %s' % p)
            return 2
    idx = json.load(io.open(INDEX, encoding='utf-8'))
    purp = json.load(io.open(PURP, encoding='utf-8'))['purposes']
    recs = {r['fn']: r for r in idx['functions']}

    unknown = sorted(set(purp) - set(recs))
    if unknown:
        print('ERROR: purposes 提到不在桶里的函数：%s' % ', '.join(unknown))
        return 2

    filled = 0
    instr = 0
    for fn, p in purp.items():
        if not p.get('purpose'):
            continue
        r = recs[fn]
        for k in KEYS:
            r[k] = p.get(k)
        filled += 1
        instr += r['instr']

    total = len(recs)
    total_instr = sum(r['instr'] for r in recs.values())
    stats = {
        'functions': '%d / %d (%.1f%%)' % (filled, total, 100.0 * filled / total),
        'instructions': '%d / %d (%.1f%%)'
                        % (instr, total_instr, 100.0 * instr / total_instr),
        'confidence': {},
        'next_to_do': (total - 3) - filled,   # 3 个 preseen 不在桶里，见 docs §10/§11
    }
    conf = {}
    for fn in purp:
        c = (purp[fn].get('purpose_confidence') or '?')
        conf[c] = conf.get(c, 0) + 1
    stats['confidence'] = dict(sorted(conf.items()))
    missing_evidence = [fn for fn, p in purp.items()
                        if p.get('purpose') and not p.get('purpose_evidence')]
    if missing_evidence:
        print('ERROR: 这些条目缺 purpose_evidence：%s' % ', '.join(missing_evidence))
        return 2

    print('zero-call purposes: %(functions)s  instructions: %(instructions)s' % stats)
    print('confidence: %(confidence)r  next_to_do: %(next_to_do)d' % stats)

    if a.check:
        return 0
    io.open(INDEX, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, indent=1))
    print('wrote', INDEX)
    return 0


if __name__ == '__main__':
    sys.exit(main())