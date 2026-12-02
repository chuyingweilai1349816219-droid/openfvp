#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frame-map.py —— 把 `--frame-hash-log` 与 `--dump-text-prims` 两份 sidecar 合成帧对照表。

为什么需要它：现在有两类可机检的"画面证据"——

  * `--frame-hash-log FILE`：每帧画布指纹（FNV-1a 64），回答"画面是否逐帧确定性生成"；
  * `--dump-text-prims FILE`：每帧 type-5 文本图元的几何（prim/tw/abs/draw/alpha/lines/size）。

两份文件都是**同一组参数、同一次跑**产出的，按 `step=` 对齐后就能得到
「第 N 步 → 画面指纹 + 文本层几何」的**帧对照表**，作为后续像素级回归的索引
（不需要把游戏画面存进仓库）。

用法：
  python scripts/frame-map.py --hash out/render-hash-1.txt \
                              --text out/text-prims.txt \
                              --out tests/frame-map.json [--min-step N] [--max-frames K]

输出 JSON：{"frames": [{"step": N, "fnv": "...", "texts": [{"prim":..,"tw":..,
"abs":[x,y],"draw":..,"alpha":..,"lines":..,"size":[w,h]}, ...]}], ...}
只包含两边都出现的 step；`--max-frames` 截断（默认不截断）。
"""
import argparse
import io
import json
import os
import re
import sys

HASH_RE = re.compile(r'^step=(\d+) fnv=([0-9a-f]{16})$')
TEXT_RE = re.compile(r'^prim=(\d+) tw=(-?\d+) abs=(-?\d+),(-?\d+) draw=(\d+) '
                     r'alpha=(\d+) lines=(\d+) size=(\d+)x(\d+)$')


def load_hashes(path):
    out = {}
    for line in io.open(path, encoding='utf-8', errors='replace'):
        m = HASH_RE.match(line.strip())
        if m:
            out[int(m.group(1))] = m.group(2)
    return out


def load_texts(path):
    out = {}
    cur = None
    for line in io.open(path, encoding='utf-8', errors='replace'):
        line = line.strip()
        if line.startswith('step='):
            cur = int(line.split('=')[1])
            out.setdefault(cur, [])
            continue
        m = TEXT_RE.match(line)
        if m and cur is not None:
            out[cur].append({
                'prim': int(m.group(1)),
                'tw': int(m.group(2)),
                'abs': [int(m.group(3)), int(m.group(4))],
                'draw': int(m.group(5)),
                'alpha': int(m.group(6)),
                'lines': int(m.group(7)),
                'size': [int(m.group(8)), int(m.group(9))],
            })
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--hash', required=True, help='--frame-hash-log 产物')
    ap.add_argument('--text', required=True, help='--dump-text-prims 产物')
    ap.add_argument('--out', required=True, help='输出 JSON 路径')
    ap.add_argument('--min-step', type=int, default=0)
    ap.add_argument('--max-frames', type=int, default=0)
    a = ap.parse_args(argv)

    for p in (a.hash, a.text):
        if not os.path.isfile(p):
            print('frame-map: missing %s' % p)
            return 1

    hashes = load_hashes(a.hash)
    texts = load_texts(a.text)
    steps = sorted(set(hashes) & set(texts))
    steps = [s for s in steps if s >= a.min_step]
    if a.max_frames > 0:
        steps = steps[:a.max_frames]

    frames = []
    for s in steps:
        frames.append({'step': s, 'fnv': hashes[s], 'texts': texts[s]})

    total_text_frames = sum(1 for f in frames
                            if any(t['lines'] > 0 and t['alpha'] > 0
                                   for t in f['texts']))
    doc = {
        'note': '帧对照表：画面指纹 + 文本图元几何（只含几何/计数，不含素材内容）；'
                '由 scripts/frame-map.py 生成',
        'frames': frames,
        'summary': {'frames': len(frames),
                    'frames_with_visible_text': total_text_frames},
    }
    io.open(a.out, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
    print('frame-map: %d frames (%d with visible text) -> %s'
          % (len(frames), total_text_frames, a.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())