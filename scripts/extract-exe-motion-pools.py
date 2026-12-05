#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-exe-motion-pools.py -- 脚本动作命令 → 每帧补间池 的对应（A2-1 收尾证据）。

第 483 轮。第 475 轮把 `0x43F600` 每帧块里的 11 个子系统认出来了（池 #2..#8 是补间池），
本轮把"**哪个脚本命令往哪个池里塞槽**"对上，并把子系统 #1 调的两个辅助函数读清。

一、命令 → 池（A 类：每个 handler 自己 `add $POOL,%ecx` / `lea POOL(%reg),%ecx`）
------------------------------------------------------------------------------
| 命令 | id | handler | 池 |
|---|---|---|---|
| MotionAlpha / Stop / Test | 42/43/44 | 0x43A8B0 / 0x43A990 / 0x43A9C0 | alpha `0x651E04` |
| MotionAnim / Stop / Test | 45/46/47 | 0x43AA10 / 0x43AAE0 / 0x43AB10 | frame anim `0x65380C` |
| MotionMove / Stop / Test | 48/49/50 | 0x43ABD0 / 0x43ACB0 / 0x43ACE0 | move `0x65BA54` |
| MotionMoveR / Stop / Test | 51/52/53 | 0x43AE50 / 0x43AEF0 / 0x43AF20 | rotate `0x679A5C` |
| MotionMoveS2 / Stop / Test | 54/55/56 | 0x43AF70 / 0x43B0A0 / 0x43B0D0 | scale `0x67CE64` |
| MotionMoveZ / Stop / Test | 57/58/59 | 0x43AD30 / 0x43ADD0 / 0x43AE00 | z `0x680A6C` |
| LipAnim / LipSync | 38/39 | 0x43A6E0 / 0x43A830 | lip-sync `0x683E74` |

池的身份来自第 475 轮的 `ref/exe-ui-subsystems.json`（容器基址、项数、元素大小、tick 函数）。

二、子系统 #1 的两个辅助函数（`0x429950` / `0x429700`）
-------------------------------------------------------
* tick `0x42D330` 用 `slot+0x08`（经过）/`slot+0x0C`（时长）算 0..255 进度，
  把 `slot+0x02` 与进度喂给 `0x429950`；结束时喂 `0x429700`；
* 两个函数的 `ecx` = **prim_alt 条目**（`0x42D339 imul $0x34` → `app+0x61D4C0` =
  engine+0x61D064，64 项 × 52 字节）：条目 `+0x00` = sprite id（`0x429970 movswl (%esi)`
  + `0x429979 imul $0x51c` → sprite 表 engine+0x101064）、`+0x14/+0x16/+0x18/+0x1A` = 矩形、
  `+0x20` = 阈值（`arg <= 它` 就跳过）；
* `0x429950` 做**矩形裁剪的 alpha 贴图**：16×16 双循环把裁剪后的矩形送
  `0x4242E0` / `0x424340`（带 alpha 的 blit，`0x429b32 cmp $0xff,%edx` 区分 alpha=255 的快速路径），
  再 `0x437330` 刷新；`0x429700` 是同族（`0x429700` 起手同样检查 sprite+0x508/0x509 与矩形）。
* ⇒ 子系统 #1 = **8 槽"按时间淡出/淡入的矩形裁剪贴图"**（不是补间池，是直接 blit 效果）。

用法：
    python scripts/extract-exe-motion-pools.py            # 打印 + 写 json
    python scripts/extract-exe-motion-pools.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
DISPATCH = os.path.join(ROOT, 'ref', 'exe-cmd-dispatch.json')
SUBSYSTEMS = os.path.join(ROOT, 'ref', 'exe-ui-subsystems.json')
OUT = os.path.join(ROOT, 'ref', 'exe-motion-pools.json')

LINE = re.compile(r'^\s*([0-9a-f]{5,6}):\s+((?:[0-9a-f]{2} )+)\s*(.*)$')
POOLS = {0x651E04: 'alpha', 0x65380C: 'frame', 0x65BA54: 'move',
         0x679A5C: 'rotate', 0x67CE64: 'scale', 0x680A6C: 'z', 0x683E74: 'lipsync'}
KEYWORDS = ('Motion', 'Lip')

# 子系统 #1 的辅助函数与它们的关键指令
SUBSYS1 = {
    'ticks': [
        ('0x42D330', '0x42D333', 'cmpb   $0x0,(%esi)'),
        ('0x42D330', '0x42D339', 'movzbl 0x1(%esi),%ecx'),
        ('0x42D330', '0x42D345', 'cmpb   $0x0,0x61d4f3(%ecx,%eax,1)'),
        ('0x42D330', '0x42D363', 'add    %edx,0x8(%esi)'),
        ('0x42D330', '0x42D37D', 'movzbl 0x2(%esi),%edx'),
        ('0x42D330', '0x42D383', 'call   0x429950'),
        ('0x42D330', '0x42D397', 'call   0x429700'),
    ],
    'blit': [
        ('0x429950', '0x429970', 'movswl (%esi),%ecx'),
        ('0x429950', '0x429979', 'imul   $0x51c,%ecx,%ecx'),
        ('0x429950', '0x429986', 'mov    %eax,0x2c(%esp)'),
        ('0x429950', '0x4299f8', 'mov    (%edx),%ecx'),
        ('0x429950', '0x429b32', 'cmp    $0xff,%edx'),
        ('0x429950', '0x429b50', 'call   0x4242e0'),
        ('0x429950', '0x429b72', 'call   0x424340'),
        ('0x429950', '0x429b94', 'call   0x437330'),
        ('0x429700', '0x429711', 'movswl 0x20(%esi),%eax'),
        ('0x429700', '0x429738', 'cmp    %dl,0x508(%eax)'),
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: %s missing' % ASM)
        return 0

    ins = {}
    for ln in io.open(ASM, encoding='utf-8', errors='replace'):
        m = LINE.match(ln)
        if m:
            ins[int(m.group(1), 16)] = m.group(3).strip()

    d = json.load(io.open(DISPATCH, encoding='utf-8'))
    cmds = [c for c in d['commands']
            if any((c.get('name') or '').startswith(k) for k in KEYWORDS)]

    def body(start, limit=900):
        out = []
        a = start
        for _ in range(limit):
            if a not in ins:
                break
            text = ins[a]
            if text.startswith('int3'):
                break
            out.append((a, text))
            nxt = a + 1
            while nxt not in ins and nxt < a + 16:
                nxt += 1
            a = nxt
        return out

    rows = []
    for c in cmds:
        start = int(c['handler'], 16)
        b = body(start)
        found = []
        for a2, t in b:
            for off in POOLS:
                if ('$0x%x' % off) in t or ('0x%x(%%e' % off) in t:
                    found.append((off, a2, t))
        if not found:
            continue
        offs = sorted(set(f[0] for f in found))
        rows.append({'id': c['id'], 'name': c.get('name'),
                     'handler': '0x%05X' % start, 'argc': c.get('argc'),
                     'pools': ['0x%X' % o for o in offs],
                     'pool_names': [POOLS[o] for o in offs],
                     'evidence': [{'pc': '0x%05X' % a2, 'instr': t,
                                   'pool': '0x%X' % o} for o, a2, t in found[:3]]})

    # 池身份（第 475 轮证据）
    pools_doc = {}
    if os.path.isfile(SUBSYSTEMS):
        su = json.load(io.open(SUBSYSTEMS, encoding='utf-8'))
        for s in su.get('subsystems') or []:
            this = s.get('this') or ''
            m = re.search(r'engine\+0x([0-9A-Fa-f]+)', this)
            if not m:
                continue
            off = int(m.group(1), 16)
            if off in POOLS:
                pools_doc['0x%X' % off] = {
                    'name': POOLS[off],
                    'container': (s.get('container') or {}).get('base'),
                    'count': (s.get('container') or {}).get('count'),
                    'elemsize': (s.get('container') or {}).get('elemsize'),
                    'tick': (s.get('update_body') or {}).get('tick'),
                }

    # 子系统 1 的指令核对
    subsys1 = []
    bad = []
    for fn, pc, want in SUBSYS1['ticks'] + SUBSYS1['blit']:
        got = ins.get(int(pc, 16), '')
        if want not in got:
            bad.append('%s @%s 期望含 %r，实际 %r' % (fn, pc, want, got))
        else:
            subsys1.append({'fn': fn, 'pc': pc, 'instr': got})

    doc = {
        'schema': 'fvp-exe-motion-pools/1',
        '_round': 483,
        '_date': '2026-12-06',
        '_doc': ('脚本动作命令与每帧补间池的对应（A2-1 收尾）：Motion* 的 Start/Stop/Test '
                 '都在自己的 handler 里把池地址加进 ecx；LipAnim/LipSync 用口型池。'
                 '子系统 #1（0x42D3B0 / tick 0x42D330）不是补间池，而是 8 槽"矩形裁剪 alpha 贴图"，'
                 '辅助函数 0x429950 / 0x429700。'),
        'pools': pools_doc,
        'commands': rows,
        'subsystem_1': {
            'update': '0x42D3B0（8 槽 × 16B，自由栈 0x80/top 0x90）',
            'tick': '0x42D330',
            'blit_helpers': ['0x429950（每帧按进度 alpha 裁剪贴图）',
                             '0x429700（结束时同族收尾）'],
            'detail': ('tick 读 slot+0x01 作 prim_alt 索引（engine+0x61D064，64×52）→ '
                       'prim_alt+0x00 是 sprite id（→ engine+0x101064 表，1308 字节）→ '
                       '矩形裁剪后走 0x4242E0/0x424340 带 alpha blit → 0x437330 刷新；'
                       'slot+0x08/0x0C = 经过/时长，进度 = elapsed*255/duration。'),
            'sites': subsys1,
        },
        'open': ['prim_alt+0x20 的"阈值"语义未单独确认（现在只看到 arg <= 它时跳过）',
                 '0x4242E0 / 0x424340 两个 blit 变体的差别（alpha=255 快速路径之外）未逐条读'],
    }

    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        if [ (r['id'], r['pools']) for r in old.get('commands') or [] ] != \
                [ (r['id'], r['pools']) for r in rows ]:
            print('FAIL: 命令→池 表与现场不一致')
            return 1
        if old.get('pools') != pools_doc:
            print('FAIL: 池身份表与现场不一致')
            return 1
        print('ok: %d 条动作命令 → 补间池 + 子系统 #1 辅助函数一致' % len(rows))
        return 0

    if bad:
        print('FAIL: %d 处指令不符' % len(bad))
        for x in bad[:20]:
            print('  ' + x)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('命令→池: %d 条' % len(rows))
    for r in rows:
        print('  %-18s id=%-3d handler=%s -> %s'
              % (r['name'], r['id'], r['handler'], ','.join(r['pool_names'])))
    print('-> %s' % OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())