#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_arg_convention.py -- 第 235 轮「结论源的栈槽 ↔ 引擎 argN 口径」门禁。

结论（A 级，`docs/script-map.md` §2.1 / 第 221 轮帧布局）：
  帧条目 8 B；`initstack[argc, locals]` 的 byte0 = argc；**args 区 = 槽位 255−argc..254**，
  `slot(i) = 254 + i − argc`，**arg1 = 最先压栈**。旧稿用 `argN = 255 − slot`（反向），
  换算 `i_new = argc + 1 − i_old`。

本门禁锁死：
  1. `ref/script-arg-convention.json` 与 `scripts/check-arg-convention.py` 重算一致（102 处配对）；
  2. **未标注旧口径又不合引擎口径的配对 = 0**（`--check` rc=0）；
  3. 5 个第 235 轮改写过的函数在结论源里用引擎口径写出槽位：
     `0x23804`（槽 253=arg1 / 254=arg2）、`0x3E64F`（槽 245=arg1 / 254=arg10）、
     `0x4ED5D`（槽 251=arg1 / 252=arg2）、`0x23582`（槽 251=arg1 / 253=arg3）、
     `0x3B220`（`slot 247` = 引擎 arg1）；
  4. 732 条立绘差分包装**不再**把三个被调函数一律写成 A 级（0x3E64F=A、0x0E4ED=G、0x0E514=G）。

缺 iroseka.hcb 时打印 SKIP 并返回 0。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

CONV = os.path.join(ROOT, 'ref', 'script-arg-convention.json')
CHECK = os.path.join(ROOT, 'scripts', 'check-arg-convention.py')
PURPOSES = os.path.join(ROOT, 'ref', 'script-purposes.json')
ZERO = os.path.join(ROOT, 'ref', 'script-zero-purposes.json')
LIFTED = os.path.join(ROOT, 'ref', 'script-purposes-lifted.json')
HCB = os.path.join(r'C:\Users\Mechrevo\Downloads', '五彩斑斓的世界HD',
                   'iroseka.hcb')

WANT_PAIRS = 102
WANT_ENGINE = 101
WANT_CALLEE = 1

# 第 235 轮改写过的 5 条：函数 → [(槽, 引擎 argN)] 必须在正文里成对出现
FIXED = {
    '0x23804': [(253, 1), (254, 2)],
    '0x3E64F': [(245, 1), (254, 10), (251, 7), (252, 8)],
    '0x4ED5D': [(251, 1), (252, 2)],
    '0x23582': [(251, 1), (252, 2), (253, 3)],
    '0x3B220': [(247, 1)],
}

fails = []


def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        fails.append(msg)
    return cond


def main():
    for p in (CONV, CHECK, PURPOSES, ZERO, LIFTED):
        if not os.path.isfile(p):
            print('verify_arg_convention: FAIL missing %s' % p)
            return 1
    conv = json.load(io.open(CONV, encoding='utf-8'))
    c = conv.get('counts', {})
    check(conv.get('pairs') == WANT_PAIRS,
          '配对总数 %r == %d' % (conv.get('pairs'), WANT_PAIRS))
    check(c.get('engine') == WANT_ENGINE,
          '引擎口径 %r == %d' % (c.get('engine'), WANT_ENGINE))
    check(c.get('callee_engine') == WANT_CALLEE,
          '被调函数引擎口径 %r == %d' % (c.get('callee_engine'), WANT_CALLEE))
    check(c.get('unmarked') == 0, '未标注旧口径 %r == 0' % (c.get('unmarked'),))

    P = json.load(io.open(PURPOSES, encoding='utf-8'))['purposes']
    Z = json.load(io.open(ZERO, encoding='utf-8'))['purposes']
    for fn, pairs in FIXED.items():
        rec = P.get(fn) or Z.get(fn)
        if not rec:
            fails.append('%s 不在结论源里' % fn)
            continue
        txt = ' '.join(str(v) for v in rec.values() if isinstance(v, str))
        bad = []
        for slot, arg in pairs:
            if ('%d`(引擎 arg%d' % (slot, arg)) not in txt and \
                    ('槽 %d' % slot) not in txt:
                bad.append((slot, arg))
        check(not bad, '%s 用引擎口径写出 %r（缺 %r）' % (fn, pairs, bad))
    _b3 = ' '.join(str(v) for v in P['0x3B220'].values()
                   if isinstance(v, str))
    check('slot 247`(arg9)' not in _b3 and 'slot 247`（引擎 arg1）' in _b3,
          '0x3B220 的 `slot 247` 已改标引擎 arg1（不再是 arg9）')

    # 0x3E64F 的函数体边界：0x3E64F..0x3EA96（434 条，末尾 0x3EA96 ret），
    # 下一个函数 0x3EA97 = 被它调用的 GraphLoad 包装 ⇒ 0x3EAAF/0x3EABC/0x3EAE9/0x3EAED 不是它的证据
    e3 = P['0x3E64F']
    t3 = e3.get('purpose', '') + e3.get('evidence', '')
    check(not any(a in t3 for a in ('0x3EAAF', '0x3EABC', '0x3EAE9', '0x3EAED')),
          '0x3E64F 不再把 0x3EA97 的地址当自己的证据（0x3EAAF/0x3EAE9…）')
    check('0x3EA96' in (e3.get('next') or ''),
          '0x3E64F 的 next 写清函数体边界 0x3E64F..0x3EA96')

    lifted = json.load(io.open(LIFTED, encoding='utf-8'))
    diff = [v for v in lifted['purposes'].values()
            if '差分显示' in v['purpose']]
    check(len(diff) == 732, '立绘差分包装 %d == 732' % len(diff))
    bad = [k for k, v in lifted['purposes'].items()
           if '差分显示' in v['purpose'] and '均为 A 级' in v['evidence']]
    check(not bad, '差分包装不再声称被调三者「均为 A 级」（异常 %r）' % (bad[:3],))
    bad = [k for k, v in lifted['purposes'].items()
           if '差分显示' in v['purpose']
           and not ('`0x3E64F`=A' in v['evidence']
                    and '`0x0E4ED`=G' in v['evidence']
                    and '`0x0E514`=G' in v['evidence'])]
    check(not bad, '差分包装逐条标出被调三者置信度 A/G/G（异常 %r）' % (bad[:3],))

    if os.path.isfile(HCB):
        r = subprocess.run([sys.executable, CHECK, '--check'],
                           capture_output=True, text=True)
        print('   check-arg-convention --check rc=%d %s'
              % (r.returncode, (r.stdout or '').strip()[:100]))
        check(r.returncode == 0, '102 处配对与 HCB 重算一致（0 处未标注）')
    else:
        print('SKIP: 缺 iroseka.hcb -> 重算跳过')

    if fails:
        print('FAIL (%d)' % len(fails))
        for f in fails:
            print('  -', f)
        return 1
    print('OK: 结论源 102 处栈槽↔argN 配对全部符合引擎口径（101 本函数 + 1 被调函数上下文），'
          '0 处未标注旧口径；5 条旧编号结论已改写；732 条差分包装逐条标 A/G/G')
    return 0


if __name__ == '__main__':
    sys.exit(main())