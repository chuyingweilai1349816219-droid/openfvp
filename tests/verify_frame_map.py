#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_frame_map.py —— `scripts/frame-map.py` 的门禁（6 项）。

工具本身只做"两份 sidecar 按 step 合并"，但合并错了会让帧对照表（后续像素回归的索引）
整体失真，所以用合成 sidecar 钉住行为：

  1. 只保留两边都有的 step（交集）；
  2. 每帧的 fnv 与文本几何来自正确的输入；
  3. `summary.frames` / `summary.frames_with_visible_text` 计数正确
     （可见 = 该帧有 `lines>0 且 alpha>0` 的文本图元）；
  4. `--min-step` 过滤生效；
  5. `--max-frames` 截断生效；
  6. 输出是合法 JSON 且 `note` 字段存在（可追溯）。

不需要游戏数据。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(ROOT, 'scripts', 'frame-map.py')
PY = sys.executable

fails = []
passes = 0


def check(cond, msg):
    global passes
    if cond:
        passes += 1
    else:
        fails.append(msg)


def write(path, text):
    io.open(path, 'w', encoding='utf-8', newline='\n').write(text)


def run(hash_path, text_path, out_path, extra=()):
    cmd = [PY, '-X', 'utf8', TOOL, '--hash', hash_path, '--text', text_path,
           '--out', out_path] + list(extra)
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def main():
    # 沙箱只允许写工作区：临时目录放在 out/ 下，不用系统 temp。
    tmp = os.path.join(ROOT, 'out', 'framemap-test')
    if os.path.isdir(tmp):
        for f in os.listdir(tmp):
            os.unlink(os.path.join(tmp, f))
    else:
        os.makedirs(tmp)
    hash_path = os.path.join(tmp, 'h.txt')
    text_path = os.path.join(tmp, 't.txt')
    out_path = os.path.join(tmp, 'm.json')

    # step 1000 / 2000 两边都有；3000 只在 hash；4000 只在 text
    write(hash_path,
          'step=1000 fnv=00000000000000aa\n'
          'step=2000 fnv=00000000000000bb\n'
          'step=3000 fnv=00000000000000cc\n')
    write(text_path,
          'step=1000\n'
          'prim=551 tw=0 abs=431,880 draw=1 alpha=255 lines=1 size=64x32\n'
          'step=2000\n'
          'prim=551 tw=0 abs=431,906 draw=1 alpha=0 lines=0 size=64x32\n'
          'step=4000\n'
          'prim=551 tw=0 abs=1,2 draw=1 alpha=255 lines=2 size=64x32\n')

    rc, log = run(hash_path, text_path, out_path)
    check(rc == 0, '工具应成功退出：%s' % log[-300:])
    doc = json.load(io.open(out_path, encoding='utf-8'))
    steps = [f['step'] for f in doc['frames']]
    check(steps == [1000, 2000], '应只保留两边都有的 step（实际 %r）' % steps)
    check(doc['frames'][0]['fnv'] == '00000000000000aa' and
          doc['frames'][0]['texts'][0]['abs'] == [431, 880],
          '第 1000 步的 fnv/几何应来自正确输入')
    check(doc['summary']['frames'] == 2 and
          doc['summary']['frames_with_visible_text'] == 1,
          'summary 计数错：%r' % doc['summary'])
    check('note' in doc and doc['note'], '输出应带 note 字段（可追溯）')

    rc, log = run(hash_path, text_path, out_path, ['--min-step', '1500'])
    doc = json.load(io.open(out_path, encoding='utf-8'))
    check([f['step'] for f in doc['frames']] == [2000],
          '--min-step 1500 应只剩 2000（实际 %r）'
          % [f['step'] for f in doc['frames']])

    rc, log = run(hash_path, text_path, out_path, ['--max-frames', '1'])
    doc = json.load(io.open(out_path, encoding='utf-8'))
    check(len(doc['frames']) == 1, '--max-frames 1 应只输出 1 帧（实际 %d）'
          % len(doc['frames']))

    print('verify_frame_map: %d passed, %d failed' % (passes, len(fails)))
    for f in fails:
        print('  FAIL:', f)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())