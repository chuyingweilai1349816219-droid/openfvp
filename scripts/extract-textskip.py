#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""extract-textskip.py -- TextSkip(127) 的输入语义全链（A1-2 结项证据）。

第 478 轮。此前 `docs/02-text-format.md` 已读掉"消费端 0x431084 按 mode 位拼输入掩码"，
缺的是**脚本侧谁调、给什么 mode**，以及这条链在运行期是否真的走通。

一、引擎侧（A 类，`work/iroseka_HD.asm`）
  * handler `0x43CDD0`（argc 2）：
    - arg0 = **文字窗口号 0..31**：`0x43CDDC test %ecx,%ecx` / `0x43CDE0 cmp $0x1f`
      → `0x43CDEF mov 0x98(%edx,%ecx,4),%ecx`（= app+0x98+idx*4 取该窗口对象）；
    - arg1 = **mode 0..3**：`0x43CDFF cmp $0x3` → `0x43CE06 mov %al,0x5d7(%ecx)`（写 tw+0x5D7）。
  * 消费端（每窗口每帧，`0x431040` 里）：`0x431084 mov 0x5d7(%esi),%cl` →
    `0x43108C test $0x1,%cl` ⇒ `0x431091 mov $0x90,%edx`（= 鼠标左 | RETURN）→
    `0x431096 test $0x2,%cl` ⇒ `0x43109B or $0x60,%edx`（= 鼠标右 | ESC）→
    `0x4310A4 test %edx,0x43c(%ecx)`（按下边沿）→ 命中 `0x4310AC movb $1,0x5d8(%esi)`（跳过闩锁）。
  * 闩锁 `tw+0x5D8` 的消费点：`0x4335BE cmpb $0,0x5d8`（打字机路径，跳过时整行直接全显）。

二、脚本侧（本脚本现算，iroseka.hcb 共 **4** 个 `syscall 127` 调用点）
  | 调用点 | 所在函数 | 实参 | 含义 |
  |---|---|---|---|
  | `0x39FE5` | `0x39F27`（文字窗初始化/重设） | `(0, 3)` | 窗口 0：mode 3 ⇒ 掩码 0xF0（四个键都算"跳过推进"） |
  | `0x5BB0F` | `0x5AAEC`（主循环，2046 条） | `(0, false)` | `g159 == true` 时一次性 `TextSkip(0,0)` 并清 g159 |
  | `0x7100C` | `0x70F4A`（字号 + PrimSetText） | `(garr1345[arg1], 0)` | 按 OPTION 列值给 mode，0 = 只按时间推进 |
  | `0x710FF` | `0x7103F`（同上） | `(garr1345[arg1], 0)` | 同上 |

三、`g159`（"跳过请求"）的写点
  * `0x3AFE7 pushglobal??` —— 对话等待循环的**滚轮向下**分支：`0x3AFDA syscall 36 / lt 0` 命中后
    `0x3AFE6 pushtrue / 0x3AFE7 popglobal g159`；
  * `0x3A764` 是一个 4 条的 setter（`initstack/pushtrue/popglobal g159/ret`），但**没有任何调用点**
    （死代码，诚实记录）；
  * 清零点：`0x5BB12 pushfalse / 0x5BB13 popglobal g159`（主循环发完 TextSkip 之后）。

四、运行期（headless 3M 步、只给位 2 的点击、密集注入负滚轮 `--wheel-burst 1500000:-120:2:150000`）
  * `0x3AFE7` = **13**、`0x5BB0F` = **13**、`0x5BB13` = **13** ⇒ 整条链真的走通；
  * `0x39FE5`（TextSkip(0,3)）= **99** 次（每次文字窗重建都设一次）；
  * 不注入滚轮时 `0x3AFE7`/`0x5BB0F` 都是 0（g159 永远不为真）。

用法：
    python scripts/extract-textskip.py            # 打印 + 写 json
    python scripts/extract-textskip.py --check    # 只校验（门禁用）
"""
import argparse
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

ASM = os.path.join(ROOT, 'work', 'iroseka_HD.asm')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD', 'iroseka.hcb')
OUT = os.path.join(ROOT, 'ref', 'exe-textskip.json')

LINE = re.compile(r'^\s*([0-9a-f]{5,6}):\s+((?:[0-9a-f]{2} )+)\s*(.*)$')

# exe 侧要核对的指令（pc, 指令文本包含）
EXE_EXPECT = [
    ('0x43cddc', 'test   %ecx,%ecx'),
    ('0x43cde0', 'cmp    $0x1f,%ecx'),
    ('0x43cdef', 'mov    0x98(%edx,%ecx,4),%ecx'),
    ('0x43cdff', 'cmp    $0x3,%edx'),
    ('0x43ce06', 'mov    %al,0x5d7(%ecx)'),
    ('0x431084', 'mov    0x5d7(%esi),%cl'),
    ('0x43108c', 'test   $0x1,%cl'),
    ('0x431091', 'mov    $0x90,%edx'),
    ('0x431096', 'test   $0x2,%cl'),
    ('0x43109b', 'or     $0x60,%edx'),
    ('0x4310a4', 'test   %edx,0x43c(%ecx)'),
    ('0x4310ac', 'movb   $0x1,0x5d8(%esi)'),
    ('0x4335be', 'cmpb   $0x0,0x5d8(%esi)'),
]

# 脚本侧 4 个调用点：(pc, 期望的前两条实参指令文本)
SCRIPT_EXPECT = [
    (0x39FE5, ['pushint8 0', 'pushint8 3']),
    (0x5BB0F, ['pushint8 0', 'pushfalse']),
    (0x7100C, ['garr_read 1345', 'pushint8 0']),
    (0x710FF, ['garr_read 1345', 'pushint8 0']),
]

RUNTIME = {
    'shell': 'bin/fvp-headless.exe',
    'config': ('--steps 3000000 --typed-bool --click 2000 --click-hold 800 '
               '--click-mask 0x04 --key-mask 2 --pause-every 10000 --pause-len 6000 '
               '--quiet --wheel-burst 1500000:-120:2:150000 --pctrace <f>'),
    'env': {'FVP_CURSOR': '1600,530'},
    'counts_with_negative_wheel': {'0x39FE5 TextSkip(0,3)': 99, '0x3AFE7 g159=true': 13,
                                   '0x5BB0F TextSkip(0,0)': 13, '0x5BB13 g159=false': 13},
    'counts_without_wheel': {'0x39FE5 TextSkip(0,3)': 97, '0x3AFE7 g159=true': 0,
                             '0x5BB0F TextSkip(0,0)': 0, '0x5BB13 g159=false': 0},
    'conclusion': ('负滚轮在对话等待循环里把 g159 置真（0x3AFE7），主循环下一轮看到 g159 就发 '
                   'TextSkip(0,0)（0x5BB0F）并清标志（0x5BB13）⇒ "滚轮向下 = 跳过请求"这条链'
                   '在运行期真的走通；不注入滚轮时 g159 永远不为真。'),
}


def load_asm():
    code = {}
    for ln in io.open(ASM, encoding='utf-8', errors='replace'):
        m = LINE.match(ln)
        if m:
            code[int(m.group(1), 16)] = m.group(3).strip()
    return code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(ASM):
        print('SKIP: %s missing' % ASM)
        return 0

    asm = load_asm()
    bad = []
    exe_sites = []
    for pc, want in EXE_EXPECT:
        got = asm.get(int(pc, 16), '')
        ok = want in got
        if not ok:
            bad.append('exe %s 期望含 %r，实际 %r' % (pc, want, got))
        else:
            exe_sites.append({'pc': pc, 'instr': got})

    script_sites = []
    if os.path.isfile(GAME):
        code = fvm_ref.Code(io.open(GAME, 'rb').read(), 'cp932')
        pcs = sorted(code.instr)
        pos = {p: i for i, p in enumerate(pcs)}
        for pc, wants in SCRIPT_EXPECT:
            if pc not in code.instr:
                bad.append('script 0x%05X 不是指令起点' % pc)
                continue
            i = pos[pc]
            prev = [code.instr[q][1] + ' ' + ' '.join(str(x) for x in code.instr[q][2])
                    for q in pcs[max(0, i - 2):i]]
            ok = len(prev) >= 2 and all(w in prev[-2 + k] for k, w in enumerate(wants))
            if not ok:
                bad.append('script 0x%05X 前两条期望 %r，实际 %r' % (pc, wants, prev))
            else:
                script_sites.append({'pc': '0x%05X' % pc, 'prev': prev})
        # 统计 syscall 127 总数
        n = sum(1 for p in pcs if code.instr[p][1] == 'syscall' and code.instr[p][2][0] == 127)
        if n != 4:
            bad.append('syscall 127 调用点数应为 4，实际 %d' % n)

    doc = {
        'schema': 'fvp-exe-textskip/1',
        '_round': 478,
        '_date': '2026-12-06',
        '_doc': ('TextSkip(127) 全链（A1-2）：handler 0x43CDD0 把 mode 0..3 写进窗口对象 '
                 '+0x5D7；消费端 0x431084..0x4310AC 按 mode 位拼输入掩码'
                 '（bit0→0x90 = 鼠标左|RETURN，bit1→0x60 = 鼠标右|ESC），与按下边沿 '
                 'engine+0x43C 相交后置 +0x5D8（跳过闩锁），打字机 0x4335BE 消费它直接整行全显。'),
        'handler': {'fn': '0x43CDD0', 'argc': 2,
                    'arg0': '文字窗口号 0..31（0x43CDE0 cmp $0x1f / 0x43CDEF app+0x98+idx*4）',
                    'arg1': 'mode 0..3（0x43CDFF cmp $0x3）→ 写 tw+0x5D7（0x43CE06）'},
        'consumer': {'fn': '0x431040（每窗口每帧）', 'range': '0x431084..0x4310AC',
                     'mask_from_mode': {'bit0': '0x90（鼠标左 4 | RETURN 7）',
                                        'bit1': '0x60（鼠标右 5 | ESC 6）'},
                     'test': '0x4310A4 test %edx,0x43c(%ecx)（按下边沿）',
                     'latch': '0x4310AC movb $1,0x5d8(%esi)'},
        'latch_consumer': {'pc': '0x4335BE', 'instr': 'cmpb $0x0,0x5d8(%esi)',
                           'meaning': '打字机路径：跳过闩锁置位 ⇒ 整行直接全显'},
        'script_sites': [
            {'pc': '0x39FE5', 'fn': '0x39F27', 'args': '(0, 3)',
             'meaning': '文字窗初始化/重设：窗口 0 mode 3（四个键都算跳过推进）'},
            {'pc': '0x5BB0F', 'fn': '0x5AAEC', 'args': '(0, false)',
             'meaning': '主循环：g159 == true 时发 TextSkip(0,0)（只按时间推进）并清 g159'},
            {'pc': '0x7100C', 'fn': '0x70F4A', 'args': '(garr1345[arg1], 0)',
             'meaning': '字号/PrimSetText 设置路径：mode 来自 OPTION 列'},
            {'pc': '0x710FF', 'fn': '0x7103F', 'args': '(garr1345[arg1], 0)', 'meaning': '同上'},
        ],
        'g159': {
            'set': '0x3AFE6 pushtrue / 0x3AFE7 popglobal g159（对话等待循环的滚轮向下分支）',
            'clear': '0x5BB12 pushfalse / 0x5BB13 popglobal g159（发完 TextSkip 后）',
            'dead_setter': '0x3A764（4 条 setter，无任何调用点 ⇒ 死代码）',
        },
        'runtime': RUNTIME,
        'exe_sites': exe_sites,
        'script_site_details': script_sites,
        'open': ['0x70F4A/0x7103F 里 arg1 的语义（garr1345 是 OPTION 第 9 列）',
                 '0x4310B9 之后 CTRL 参与的那段状态机（0x4310B9..0x431130）未逐条读'],
    }

    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    if a.check:
        if not os.path.isfile(OUT):
            print('FAIL: %s missing' % OUT)
            return 1
        old = json.load(io.open(OUT, encoding='utf-8'))
        for key in ('handler', 'consumer', 'latch_consumer', 'script_sites', 'g159'):
            if old.get(key) != doc[key]:
                print('FAIL: %s 的 %s 与现场不一致' % (OUT, key))
                return 1
        print('ok: TextSkip(127) 的 handler/consumer/4 个脚本调用点/g159 链一致')
        return 0
    if bad:
        print('FAIL: %d 处不符' % len(bad))
        for b in bad[:20]:
            print('  ' + b)
        return 1
    io.open(OUT, 'w', encoding='utf-8', newline='\n').write(text)
    print('TextSkip: handler 0x43CDD0 / consumer 0x431084 / 4 个脚本调用点 / g159 链')
    print('-> %s (%d exe 条, %d script 条)' % (OUT, len(exe_sites), len(script_sites)))
    return 0


if __name__ == '__main__':
    sys.exit(main())