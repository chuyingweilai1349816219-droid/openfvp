#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""脚本侧文本属性命令的冻结门禁：`ref/script-text-calls.json` 必须能重新抄出来。

为什么：正文的**颜色**与**字号**都是脚本给的原值（`syscall 112/126` 前的 push 实参），
不需要原版抓帧。这个 JSON 就是"文本外观的脚本真值"基线；脚本换了版本、或者提取器
改坏了，这条门禁立刻红。

本门禁只做一件事：重跑 `scripts/extract-script-text-calls.py --check`，要求与
`ref/script-text-calls.json` **逐字节一致**。缺游戏脚本时脚本自己 SKIP（返回 0）。

用法：python tests/verify_script_text_calls.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, 'scripts', 'extract-script-text-calls.py')
REF = os.path.join(ROOT, 'ref', 'script-text-calls.json')


def main():
    if not os.path.isfile(REF):
        print('FAIL: 缺基线 %s' % REF)
        return 1
    proc = subprocess.run([sys.executable, '-X', 'utf8', SCRIPT, '--check'],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=900)
    out = proc.stdout.decode('utf-8', 'replace')
    print(out.rstrip())
    if proc.returncode != 0:
        print('FAIL: 提取器与冻结基线不一致（rc=%d）' % proc.returncode)
        return 1
    if 'SKIP' in out:
        print('SKIP: 缺游戏脚本')
        return 0
    print('OK: 脚本侧文本属性（TextColor/TextSize/TextBuff/TextOutSize/TextFont/'
          'TextSpeed）的调用点与实参可重新抄出且与基线一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())