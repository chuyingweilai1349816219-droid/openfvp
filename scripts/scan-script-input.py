#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把脚本的**输入面**冻结成基线：哪些图元被 `PrimHit`、哪些输入位被 `test`。

为什么需要（2026-12-01，第 49 轮）：系统菜单查了三轮才发现——正文对话循环
（`0x36000..0x3A000`）里 **只有 11 个 `PrimHit`**，全是 `fc_*` 快捷条
（图元 52/55/…/82，步长 3）的 hover 高亮；系统菜单的 8 项 `sys_*`
（图元 141..164）在整个对话循环里**一次都没被 `PrimHit` 检查**。冻结这张表，
以后讨论"正文里能点什么"就有据可查，不用再靠 pctrace 反推。

输出 `ref/script-input-surface.json`：

    {
      "schema": 1, "generated_by": "...", "games": {
        "iroseka": {
          "primhit": [{"pc": 147864, "id": 52, "flag": 1}, ...],
          "input_state": [{"pc": 233712, "bit": 1, "op": "InputGetState"}],
          "input_down":  [{"pc": ..., "bit": 1}]
        }, ...
      }
    }

用法：
    python scripts/scan-script-input.py            # 写 ref/script-input-surface.json
    python scripts/scan-script-input.py --check    # 只比对，不写（退出码 1 = 漂移）
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

OUT = os.path.join(ROOT, 'ref', 'script-input-surface.json')
GAMES = {
    'iroseka': os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                            'iroseka.hcb'),
    'hoshimemo': os.path.join(r'C:\Users\Mechrevo\Downloads', 'hoshimemo_installed',
                              'Hoshimemo_HD.hcb'),
}
PRIMHIT = 76
INPUT_STATE = 34
INPUT_DOWN = 31


def prev_int(code, pcs, pc, skip=0):
    """往回找第 skip+1 个整数立即数（跳过指令流的非 pushint）。"""
    seen = 0
    j = pc
    while True:
        below = [k for k in pcs if k < j]
        if not below:
            return None
        j = below[-1]
        ins = code.instr[j]
        if ins[1] in ('pushint8', 'pushint16', 'pushint32'):
            if seen == skip:
                return ins[2][0]
            seen += 1
    return None


def scan(path):
    code = fvm_ref.Code(open(path, 'rb').read(), 'cp932')
    pcs = sorted(code.instr)
    primhit = []
    state = []
    down = []
    for pc in pcs:
        op, name, args = code.instr[pc]
        if name != 'syscall':
            continue
        cid = args[0]
        if cid == PRIMHIT:
            pid = prev_int(code, pcs, pc, 0)
            flag = prev_int(code, pcs, pc, 1)
            if pid is not None:
                primhit.append({'pc': pc, 'id': int(pid),
                                'flag': int(flag) if flag is not None else None})
        elif cid in (INPUT_STATE, INPUT_DOWN):
            # 脚本惯例：syscall 34; pushtemp; pushint8 N; test
            j = pc + code.size[pc]
            got = None
            for _ in range(6):
                ins = code.instr.get(j)
                if ins is None:
                    break
                if ins[1] == 'pushint8' or ins[1] == 'pushint16':
                    got = ins[2][0]
                    break
                j += code.size[j]
            rec = {'pc': pc, 'bit': int(got) if got is not None else None,
                   'op': 'InputGetState' if cid == INPUT_STATE
                   else 'InputGetDown'}
            (state if cid == INPUT_STATE else down).append(rec)
    return {'primhit': primhit, 'input_state': state, 'input_down': down}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    opt = ap.parse_args(argv)

    result = {
        'schema': 1,
        'generated_by': 'scripts/scan-script-input.py',
        'note': '脚本的输入面：PrimHit 的图元号、InputGetState/Down 之后被 test 的位。'
                '正文对话循环（0x36000..0x3A000）只检查 fc_* 的 11 个图元，'
                '系统菜单 8 项（141..164）不在其中。',
        'games': {},
    }
    for name, path in sorted(GAMES.items()):
        if not os.path.isfile(path):
            print('SKIP: 缺 %s（%s）' % (name, path))
            continue
        result['games'][name] = scan(path)

    text = json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True) + '\n'
    if opt.check:
        if not os.path.isfile(OUT):
            print('FAIL: 缺基线 %s' % OUT)
            return 1
        old = io.open(OUT, encoding='utf-8').read()
        if old != text:
            print('FAIL: 与 ref/script-input-surface.json 不一致（脚本/扫描逻辑变了？）')
            return 1
        print('OK: 与 ref/script-input-surface.json 一致')
        return 0
    with io.open(OUT, 'w', encoding='utf-8', newline='\n') as fp:
        fp.write(text)
    print('写入 %s' % OUT)
    for name, data in sorted(result['games'].items()):
        ids = sorted({r['id'] for r in data['primhit']})
        print('  %s: primhit=%d（图元 %s），input_state=%d，input_down=%d'
              % (name, len(data['primhit']), ids, len(data['input_state']),
                 len(data['input_down'])))
    return 0


if __name__ == '__main__':
    sys.exit(main())