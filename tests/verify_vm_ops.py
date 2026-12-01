#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VM 指令表 + 变体比较矩阵门禁（ref/exe-vm-ops.json）。

这条门禁钉的是 ① 那个循环 `0x59264..0x5928C` 背后的**语义**：

  * 栈槽 = 8 字节：+0 类型字节、+4 载荷；**类型字节本身就是布尔值**
    （0 = false，同时是 null；1 = true），所以 `pushfalse`(0x08) 只写 0、
    `pushtrue`(0x09) 只写 1 —— 以前 `ref/fvm_ref.py` 和 `src/vm.c` 把这两个
    操作码的名字/语义写反了，本门禁要求它们与 exe 一致；
  * `jmpcond` 只看类型字节是否为 0（`int 0` 也算真）；
  * `test` 只在两个操作数都是 type 2 时做位测；
  * `eq` 通过 7×7 矩阵分派，矩阵里 type 1 参与的 9 个组合全部"恒真"，
    于是 `eq(DissolveWait 的返回类型, true)` 在状态非 0 时为真、状态为 0 时为假。

任何一条与 exe 字节对不上就算 FAIL（不 SKIP）。
"""
import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FVP = os.path.dirname(HERE)
REF = os.path.join(FVP, 'ref', 'exe-vm-ops.json')
EXTRACTOR = os.path.join(FVP, 'scripts', 'extract-exe-vm-ops.py')


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default=REF)
    a = ap.parse_args()
    fails = []

    def check(cond, msg):
        print(('  ok    ' if cond else '  FAIL  ') + msg)
        if not cond:
            fails.append(msg)

    if not os.path.isfile(a.json):
        print('verify_vm_ops: FAIL missing %s' % a.json)
        return 1
    with open(a.json, encoding='utf-8') as f:
        ref = json.load(f)

    print('== 指令表')
    check(ref.get('schema') == 'fvp-exe-vm-ops/1', 'schema fvp-exe-vm-ops/1')
    d = ref.get('dispatch', {})
    check(d.get('table_base') == '0x4815e0', '指令表基址 0x4815E0')
    check(d.get('site') == '0x4454c7', '唯一派发点 0x4454C7')
    check(d.get('bytes') == '8b0495e0154800', '派发指令字节（mov 0x4815e0(,%edx,4),%eax）')
    ops = ref.get('opcodes', [])
    check(len(ops) == 40, '40 条指令（0x00..0x27，实际 %d）' % len(ops))
    check([o['op'] for o in ops] == list(range(40)), '指令号连续')
    by_op = {o['op']: o['handler'] for o in ops}
    check(by_op[0x08] == '0x444940', 'op 0x08 -> 0x444940')
    check(by_op[0x09] == '0x444960', 'op 0x09 -> 0x444960')
    check(by_op[0x22] == '0x444f10', 'op 0x22 (eq) -> 0x444F10')
    check(by_op[0x07] == '0x445a30', 'op 0x07 (jmpcond) -> 0x445A30')
    check(by_op[0x14] == '0x4449f0', 'op 0x14 (pushtemp) -> 0x4449F0')

    print('== 类型字节 = 布尔值')
    pc = ref.get('push_constants', {})
    check(pc.get('0x08', {}).get('type_byte') == 0 and
          pc.get('0x08', {}).get('name') == 'pushfalse',
          '0x08 = pushfalse，类型字节 0')
    check(pc.get('0x09', {}).get('type_byte') == 1 and
          pc.get('0x09', {}).get('name') == 'pushtrue',
          '0x09 = pushtrue，类型字节 1')
    tn = ref.get('type_names', {})
    check(tn.get('0', '').startswith('null') or 'false' in tn.get('0', ''),
          'type 0 = null / false')
    check(tn.get('1') == 'bool true', 'type 1 = bool true')
    check(tn.get('3') == 'float', 'type 3 = float（pushfloat 写 3）')
    heads = {h['op']: h for h in ref.get('handler_heads', [])}
    check(heads.get(0x08, {}).get('bytes', '').endswith('c644c10800c3'),
          '0x444940 整段只写类型字节 0')
    check(heads.get(0x09, {}).get('bytes', '').endswith('c644c10801c3'),
          '0x444960 整段只写类型字节 1')

    print('== 比较矩阵')
    mats = {m['name']: m for m in ref.get('matrices', [])}
    # 2026-12-02 第 162 轮：0x481388 的 int 切片是 0x445200（cmp + setl = a<b），
    # 所以这张表叫 lt；旧名字 le 是猜的（op 0x25 查完这张表还要 sete，见下一节）。
    check(set(mats) == {'lt', 'gt', 'eq/neq'},
          '三张矩阵（实际 %s）' % ','.join(sorted(mats)))
    for name in ('lt', 'gt', 'eq/neq'):
        m = mats.get(name, {})
        check('7*type' in m.get('index_rule', ''), '%s 索引规则 7*typeA+typeB' % name)
        check(m.get('default') == '0x444f50', '%s 默认恒返回 0' % name)
        check(len(m.get('entries', [])) == 49, '%s 49 项（实际 %d）'
              % (name, len(m.get('entries', []))))
        check(len(m.get('overrides', [])) == m.get('override_count'),
              '%s 覆盖计数自洽' % name)
    eq = mats.get('eq/neq', {})
    ov = {tuple(o['pair']): o['fn'] for o in eq.get('overrides', [])}
    check(ov.get((0, 0)) == '0x444f70', 'eq(null,null) 恒真')
    check(ov.get((2, 2)) == '0x444fa0', 'eq(int,int) = 载荷比较（sete）')
    check(ov.get((3, 3)) == '0x444fc0', 'eq(float,float) = fucompp')
    check((0, 1) not in ov and (1, 0) not in ov,
          'eq(false,true) / eq(true,false) 落默认 → 假')
    bool_pairs = [(1, 1), (1, 2), (1, 3), (1, 4), (1, 6),
                  (2, 1), (3, 1), (4, 1), (5, 1), (6, 1)]
    check(all(ov.get(p) == '0x444f70' for p in bool_pairs),
          '与 true 比较的 10 个组合全部恒真（原版行为）')
    check((1, 5) not in ov, 'eq(true, 动态字符串) 不在覆盖里 → 假（不对称，原版如此）')

    print('== 比较 opcode 的极性（0x24/0x25/0x26/0x27）')
    # 四个 handler 形状一样：pop 两个槽（left 先压、right 后压）→
    # `mov 0xT(,%edi,4),%eax`（T 是 7×7 表）→ call *%eax → sete/setne 写回 left。
    # 表本身的 int 切片：0x481450 = 0x4450A0（cmp R,L; setg = a>b）、
    #                   0x481388 = 0x445200（cmp R,L; setl = a<b）。
    pol = {p['op']: p for p in ref.get('cmp_polarity', [])}
    check(set(pol) == {0x24, 0x25, 0x26, 0x27},
          'cmp_polarity 覆盖 4 条比较指令（实际 %s）'
          % ','.join('0x%02x' % k for k in sorted(pol)))
    want = {
        0x24: ('0x445060', '0x481450', 'setne', 'a > b'),
        0x25: ('0x445180', '0x481388', 'sete', '!(a < b) = a >= b'),
        0x26: ('0x4451c0', '0x481388', 'setne', 'a < b'),
        0x27: ('0x4452e0', '0x481450', 'sete', '!(a > b) = a <= b'),
    }
    for op, (h, t, fold, means) in want.items():
        p = pol.get(op, {})
        check((p.get('handler'), p.get('table'), p.get('fold'), p.get('means'))
              == (h, t, fold, means),
              'op 0x%02X: %s 查 %s + %s ⇒ %s' % (op, h, t, fold, means))
    by_h = {o['op']: o['handler'] for o in ops}
    check(all(by_h.get(op) == want[op][0] for op in want),
          '指令表里的 handler 与 cmp_polarity 一致')
    for name, pair in (('lt', (2, 2)), ('gt', (2, 2))):
        m = mats.get(name, {})
        ov = {tuple(o['pair']): o['fn'] for o in m.get('overrides', [])}
        check(ov.get(pair) == ('0x445200' if name == 'lt' else '0x4450a0'),
              '%s 的 (int,int) 切片 = %s' % (name, ov.get(pair)))

    print('== 语义说明不撒谎')
    sem = ref.get('semantics', {})
    check('int 0' in sem.get('truthiness', ''), 'truthiness 指出 int 0 也被判真')
    check('(1 << b) & a' in sem.get('test', ''), 'test = 位测 (1<<b)&a')
    check('+0x814' in sem.get('pushtemp', '') and '清 0' in sem.get('pushtemp', ''),
          'pushtemp 会先清 +0x814')
    check('0x444F10' in sem.get('eq_matrix_read', '') or '0x444f10' in
          sem.get('eq_matrix_read', '').lower(), 'eq 读取点写在语义里')

    print('== 与解码器/实现一致')
    fm = load_module('fvm_ref_gate', os.path.join(FVP, 'ref', 'fvm_ref.py'))
    opdef = getattr(fm, 'OPDEF', {})
    check(opdef.get(0x08, ('',))[0] == 'pushfalse', 'ref/fvm_ref.py: 0x08 = pushfalse')
    check(opdef.get(0x09, ('',))[0] == 'pushtrue', 'ref/fvm_ref.py: 0x09 = pushtrue')
    # 第 162 轮：Python 侧的名字与求和语义一起改正（exe: 0x25 = !(a<b)、0x27 = !(a>b)）
    check(opdef.get(0x24, ('',))[0] == 'gt', 'ref/fvm_ref.py: 0x24 = gt')
    check(opdef.get(0x25, ('',))[0] == 'ge', 'ref/fvm_ref.py: 0x25 = ge（不是 le）')
    check(opdef.get(0x26, ('',))[0] == 'lt', 'ref/fvm_ref.py: 0x26 = lt')
    check(opdef.get(0x27, ('',))[0] == 'le', 'ref/fvm_ref.py: 0x27 = le（不是 ge）')
    _bin_src = open(os.path.join(FVP, 'ref', 'fvm_ref.py'),
                    encoding='utf-8').read()
    _i25 = _bin_src.find('elif op == 0x25:')
    _i26 = _bin_src.find('elif op == 0x26:', _i25 + 1)
    check(_i25 > 0 and 'a >= b' in _bin_src[_i25:_i26],
          'ref/fvm_ref.py: binop(0x25) 算的是 a >= b')
    vm_c = os.path.join(FVP, 'src', 'vm.c')
    if os.path.isfile(vm_c):
        txt = open(vm_c, encoding='utf-8', errors='replace').read()
        i8 = txt.find('case 0x08:')
        i9 = txt.find('case 0x09:')
        check(i8 > 0 and i9 > i8, 'src/vm.c 有 case 0x08 / 0x09')
        blk8 = txt[i8:i9]
        blk9 = txt[i9:i9 + 900]
        # 2026-11-27 第 326 轮：0x08/0x09 不再分「历史/忠实」两套 —— exe 字节
        # （0x444940 写 type 0 / 0x444960 写 type 1）就是唯一语义，而且冻结文本
        # 基线在这套语义下逐字节不变（compare.py PASS）。
        check('fvp_make_null' in blk8 and 'faithful_ops' not in blk8,
              'src/vm.c: case 0x08 无条件压 null（= false，0x444940）')
        check('fvp_value_bool' in blk9 and 'faithful_ops' not in blk9,
              'src/vm.c: case 0x09 无条件压 bool true（= 0x444960）')
        i14 = txt.find('case 0x14:')
        check(i14 > 0 and 'faithful_ops' in txt[i14:i14 + 900] and
              'fvp_make_null' in txt[i14:i14 + 900],
              'src/vm.c: --faithful-ops 下 pushtemp 后清返回槽')
    for front in ('src/main.c', 'src/platform/portable/main_headless.c'):
        p = os.path.join(FVP, front)
        if not os.path.isfile(p):
            continue
        t = open(p, encoding='utf-8', errors='replace').read()
        check('--faithful-ops' in t and 'vm.faithful_ops' in t,
              '%s 接上了 --faithful-ops' % front)
    sys_c = os.path.join(FVP, 'src', 'syscall.c')
    if os.path.isfile(sys_c):
        t = open(sys_c, encoding='utf-8', errors='replace').read()
        check('faithful_ops' in t, 'src/syscall.c 读 faithful_ops')
        # 2026-11-27 第 327 轮：DissolveWait / *Test 的"写不写返回槽"改成按
        # legacy_frames（回归口径 vs exe 字节）分叉，faithful_ops 只留 59/62/145。
        check(t.count('legacy_frames') >= 4,
              'syscall.c 至少 4 处 legacy_frames 分支（DissolveWait / *Test / '
              'Motion*Test 的 bool 与 int 两种返回）')

    print('== 正文构建函数 0x3A11F 的实参')
    tb = ref.get('text_builder', {})
    if tb:
        check(tb.get('fn') == '0x3a11f', '构建函数 0x3A11F')
        check(tb.get('initstack') == [4, 0], 'initstack 4|0（4 个实参）')
        check(tb.get('forwarder') == '0x3a2ee', '转发器 0x3A2EE')
        args = tb.get('args') or {}
        check('正文' in args.get('arg1', ''), 'arg1 = 正文（0x3A27F 的 add）')
        check('模式位' in args.get('arg4', ''), 'arg4 = 模式位')
        check('bool' in tb.get('observed_args', ''), '记下两种语义下实参类型的差异')
        af = tb.get('add_fallback') or {}
        check(af.get('va') == '0x444c36', 'add 兜底 0x444C36')
        check('null' in af.get('what', ''), '兜底写的是 null（不是 int 0）')
        check('193' in af.get('site_status', ''), '记下"暂不改"的实测理由')

    print('== 文本模板的引号装饰（HCB 0x3A21D）')
    tc = ref.get('eq_table_c', {})
    if tc:
        one = {tuple(p) for p in tc.get('const_one_pairs', [])}
        pay = {tuple(p) for p in tc.get('payload_pairs', [])}
        check((0, 0) in one, 'eq 表 C：(0,0) 是"恒返回 1"的谓词（null == null）')
        check((0, 2) not in one and (0, 2) not in pay,
              'eq 表 C：(0,2)（null vs int 0）没覆盖 → 恒假')
        check((2, 2) in pay and (3, 3) in pay,
              'eq 表 C：(int,int)/(float,float) 走载荷比较')
        check(len(one) == 11 and len(pay) == 6,
              'eq 表 C：11 项恒真 + 6 项载荷比较（实际 %d / %d）'
              % (len(one), len(pay)))
    tpl = ref.get('text_template', {})
    if tpl:
        check(tpl.get('mode_flag_op') == 0x08,
              '模板的模式位来自 op 0x08（pushfalse）')
        check(tpl.get('mode_flag_type') == 0,
              '模式位的类型是 0（null/false）')
        check(tpl.get('cmp_right_type') == 2,
              '模板拿它和 int 0/1 比（右侧 type 2）')
        check(tpl.get('eq_matrix_result') is False,
              'exe 矩阵里 (type 0, type 2) 没被覆盖 → 比较恒假')
        check('」' in tpl.get('appended_when', ''),
              '记录"不相等时才不追加 \\u300d"的因果')

    print('== 两种语义的实测差异（bin/fvm.exe）')
    fvm = os.path.join(FVP, 'bin', 'fvm.exe')
    hcb = (r'C:\Users\Mechrevo\Downloads\五彩斑斓的世界HD\iroseka.hcb')
    if not (os.path.isfile(fvm) and os.path.isfile(hcb)):
        print('  skip  bin/fvm.exe 或 iroseka.hcb 不存在')
    else:
        import subprocess
        import tempfile
        outs = {}
        raw = {}
        for tag, extra in (('legacy', []),
                           ('faithful', ['--faithful-ops']),
                           ('matrix', ['--cmp-matrix']),
                           ('matrix_faithful', ['--faithful-ops', '--cmp-matrix'])):
            fd, path = tempfile.mkstemp(suffix='.txt')
            os.close(fd)
            cmd = [fvm, hcb, '--steps', '900000', '--click', '600',
                   '--quiet', '--text-out', path] + extra
            subprocess.run(cmd, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=600)
            outs[tag] = open(path, encoding='utf-8', errors='replace').read()
            # 字节副本：文本模式读入会把 CRLF 折成 LF，字节数就对不上了。
            raw[tag] = open(path, 'rb').read()
            os.unlink(path)
        ref_raw = open(os.path.join(FVP, 'ref', 'ref-900k.txt'), 'rb').read()
        # 2026-11-27 第 330 轮：默认口径比基线**走得更远**（少空转），
        # 判据改成"冻结基线是 C 输出的字节前缀"（前缀必须一行不差、停在行边界）。
        _ref_b = ref_raw
        _got_b = raw['legacy']
        check(_got_b.startswith(_ref_b) and
              _got_b[:len(_ref_b)].endswith(b'\r\n'),
              '默认路径以 ref/ref-900k.txt 为字节前缀（%d / %d B）'
              % (len(_ref_b), len(_got_b)))
        check(outs['faithful'] != outs['legacy'], '--faithful-ops 的输出与默认不同')
        n_legacy = len(outs['legacy'].splitlines())
        n_faithful = len(outs['faithful'].splitlines())
        check(n_faithful >= 100,
              '--faithful-ops 走过等待环（%d 行文本，默认 %d 行）'
              % (n_faithful, n_legacy))
        # 2026-11-27 第 327 轮：帧模型切成 exe 口径后，模板的模式位 arg4 真的读到了
# `pushfalse`（null），于是 `eq(null, int 0)` 的宽松数值比较成立 → 仍然多一个
# 「」」。这条症状现在**只**由 eq 语义决定（`--cmp-matrix` 一开就消失），
# 与帧模型无关 —— 实测：exe 帧 32 行/27 个「」」，faithful 187 行/76 个，
# matrix 146 行/0 个，faithful+matrix 220 行/73 个。
        check('」' in outs['faithful'],
              '--faithful-ops 仍有「」」（宽松 eq 的 (type0,int) 格，%d 行）'
              % n_faithful)
        check('」' not in outs['matrix'],
              '--cmp-matrix 之后「」」消失（eq 走类型对矩阵：(type0,type2) 恒假）')
        check(len(outs['matrix'].splitlines()) >= 100,
              '--cmp-matrix 单独开**不卡**（%d 行）'
              % len(outs['matrix'].splitlines()))
        check(len(outs['matrix_faithful'].splitlines()) >= 150,
              '--faithful-ops --cmp-matrix 文本流最长（%d 行）'
              % len(outs['matrix_faithful'].splitlines()))

    print('== 重新抽取 exe 对账')
    mod = load_module('extract_exe_vm_ops', EXTRACTOR)
    if not os.path.isfile(mod.EXE):
        print('  skip  %s 不存在' % mod.EXE)
    else:
        got = mod.build()
        check(got['opcodes'] == ops, '指令表逐字段相等')
        check(got['matrices'] == ref.get('matrices'), '矩阵逐字段相等')
        check(got['cmp_polarity'] == ref.get('cmp_polarity'),
              '比较极性逐字段相等')
        check(got['handler_heads'] == ref.get('handler_heads'), 'handler 指纹相等')
        check(got['helpers'] == ref.get('helpers'), 'helper 指纹相等')
        check(got['dispatch'] == d, '派发点相等')

    if fails:
        print('verify_vm_ops: %d check(s) FAILED' % len(fails))
        return 1
    print('verify_vm_ops: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())