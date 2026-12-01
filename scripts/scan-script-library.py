#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scan-script-library.py —— 把脚本「运行库层」按**可验证的形状**批量定名。

第 143 轮：FVP 脚本的引擎交互集中在低地址的小函数里，而章体只是 `call` 它们。
这三族都能用「形状 + 字符串」机检，不需要猜：

  1. **立绘差分包装族**（732 个）：`initstack[6,0]` → `global[1669]=true` → `call 0x0E4ED`
     （清场）→ `pushstring '<素材名>'` → 7 个实参 + `call 0x3E64F`（装载/建 prim）→
     `call 0x0E514`（显示/等待）→ `ret`。素材名就在字节码里，所以每个函数都能说清「显示哪张图」。
  2. **背景装载族**（61 个）：体重第一串是**地名**（食堂/廊下/加奈の部屋…），随后把默认
     BG 素材 ID 写进 `global[62]`。
  3. **说话者名族**（11 个）：`global[222] = <角色 id>`，体内带该角色的默认名字串。

输出：
  ref/script-asset-wrappers.json   立绘差分包装族
  ref/script-scenes.json           背景装载族
  ref/script-speakers.json         说话者名族
  ref/script-purposes-generated.json  由上述机检结果生成的三族用途（confidence=G）

用法：python scripts/scan-script-library.py [--json]
"""
import argparse
import bisect
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'ref'))
import fvm_ref  # noqa: E402

GAME = os.path.join(r'C:\Users\Mechrevo\Downloads', '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
HCB = os.path.join(GAME, 'iroseka.hcb')

BG_RE = re.compile(r'^BG\d{3}_\d{3}$')
ASSET_RE = re.compile(r'^[A-Za-z][A-Za-z0-9_]{2,}$')

# 说话者名族：不硬编码，按入口形状自动识别
#   入口 4 条指令 = pushint8 <id> / popglobal 222 / pushglobal 222 / call 0x01476
SPEAKER_PREFIX = ('pushint8', 'popglobal', 'pushglobal', 'call')
COLOR_FN = 0x01476
CLEAR_FN = 0x0E4ED
LOAD_FN = 0x3E64F
SHOW_FN = 0x0E514
TEMPLATE = 0x01A1E


def speaker_name(strings):
    """从体内字符串里取名：跳过「　 ？？？ 　」，去掉全角空格与问号。"""
    for s in strings:
        if '？？？' in s:
            continue
        t = s.replace('\u3000', '').replace('？', '').strip()
        if t:
            return t
    return ''


def body_shape(ins, pcs, lo, hi):
    """把函数体归一成形状：字符串/字面量抹平成 S/I，全局 id 抹平（每个素材包装器写的是
    自己的一个 flag 全局），call 目标保留（形状判定的关键）。"""
    toks = []
    for pc in pcs[bisect.bisect_left(pcs, lo):bisect.bisect_left(pcs, hi)]:
        n, a = ins[pc][1], ins[pc][2]
        if n == 'initstack':
            toks.append('init')
        elif n == 'pushstring':
            toks.append('S')
        elif n in ('pushint8', 'pushint16', 'pushint32', 'pushfloat',
                   'pushfalse', 'pushtrue'):
            toks.append('I')
        elif n == 'call':
            toks.append('call:0x%05X' % a[0])
        elif n in ('pushglobal', 'popglobal'):
            toks.append('rg' if n == 'pushglobal' else 'wg')
        elif n == 'pushstack':
            toks.append('s%d' % a[0])
        else:
            toks.append(n)
    return tuple(toks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if not os.path.isfile(HCB):
        print('SKIP: iroseka.hcb not found')
        return 0

    ins = fvm_ref.Code(io.open(HCB, 'rb').read(), 'cp932').instr
    pcs = sorted(ins)
    inits = [pc for pc in pcs if ins[pc][1] == 'initstack']
    bounds = inits[1:] + [pcs[-1] + 1]
    idx = {f: i for i, f in enumerate(inits)}
    index = {r['fn']: r for r in
             json.load(io.open(os.path.join(ROOT, 'ref', 'script-functions.json'),
                               encoding='utf-8'))['functions']}

    def fn_body(f):
        return pcs[bisect.bisect_left(pcs, f):bisect.bisect_left(pcs, bounds[idx[f]])]

    def strings_of(f):
        return [ins[pc][2][0] for pc in fn_body(f) if ins[pc][1] == 'pushstring' and ins[pc][2]]

    todo = [(int(k, 16), v) for k, v in index.items()]
    todo.sort()

    # ---- 1. 立绘差分包装族：按形状分组，取含 0x3E64F 且恰一个字符串的那组
    groups = defaultdict(list)
    for f, _ in todo:
        groups[body_shape(ins, pcs, f, bounds[idx[f]])].append(f)
    wrappers, tmpl_tokens = [], None
    for shape, fns in groups.items():
        if len(fns) < 20 or ('call:0x%05X' % LOAD_FN) not in shape:
            continue
        if shape.count('S') != 1:
            continue
        if TEMPLATE in fns:
            tmpl_tokens = shape
            wrappers = sorted(fns)
            break
    if not wrappers:
        print('ERROR: wrapper family not found')
        return 2

    wrows, bad = [], []
    for f in wrappers:
        ss = strings_of(f)
        if len(ss) != 1 or not ASSET_RE.match(ss[0]):
            bad.append('0x%05X' % f)
            continue
        body = fn_body(f)
        flag = next((ins[body[i + 1]][2][0] for i, p in enumerate(body)
                     if ins[p][1] == 'pushtrue' and i + 1 < len(body)
                     and ins[body[i + 1]][1] == 'popglobal'), None)
        wrows.append({'fn': '0x%05X' % f, 'asset': ss[0], 'flag_global': flag,
                      'instr': index['0x%05X' % f]['instr'],
                      'callers': index['0x%05X' % f]['callers']})
    print('wrapper family: %d fn (template 0x%05X, %d tokens), asset-name check failed: %s'
          % (len(wrows), TEMPLATE, len(tmpl_tokens), bad or 'none'))

    # ---- 2. 背景装载族：体内有 BGxxx_NNN 素材串，且**结构**是标准场景装载器
    srows, sexc = [], []
    for f, _ in todo:
        ss = strings_of(f)
        bgs = [s for s in ss if BG_RE.match(s)]
        if not bgs:
            continue
        place = [s for s in ss if not BG_RE.match(s) and not s.startswith('b')]
        # 结构核对：必须写 global[62]（当前背景 ID）且 call 0x3AAEF（地名/场景入口）
        body = fn_body(f)
        writes62 = any(ins[p][1] == 'popglobal' and ins[p][2][0] == 62 for p in body)
        calls_place = any(ins[p][1] == 'call' and ins[p][2][0] == 0x3AAEF for p in body)
        if not (writes62 and calls_place):
            sexc.append({'fn': '0x%05X' % f, 'bg': bgs[0],
                         'note': '体内有 BG 串但不是标准场景装载器（不写 global[62]/不调 0x3AAEF）'})
            print('  exception: 0x%05X %s' % (f, sexc[-1]['note']))
            continue
        srows.append({'fn': '0x%05X' % f,
                      'place': place[0] if place else '',
                      'bg': bgs[0],
                      'variants': sorted(set(bgs)),
                      'instr': index['0x%05X' % f]['instr'],
                      'callers': index['0x%05X' % f]['callers']})
    print('background-scene family: %d fn (+%d exception)' % (len(srows), len(sexc)))

    # ---- 3. 说话者名族：入口形状 pushint8 <id> / popglobal 222 / pushglobal 222 / call 0x01476
    krows = []
    for f, _ in todo:
        b = fn_body(f)
        if len(b) < 6:
            continue
        ops = [ins[p][1] for p in b[1:5]]
        if (ops[0] == 'pushint8' and ops[1] == 'popglobal' and ins[b[2]][2][0] == 222
                and ops[2] == 'pushglobal' and ins[b[3]][2][0] == 222
                and ops[3] == 'call' and ins[b[4]][2][0] == COLOR_FN):
            cid = ins[b[1]][2][0]
            strs = strings_of(f)
            krows.append({'fn': '0x%05X' % f, 'id': cid, 'name': speaker_name(strs),
                          'strings': strs,
                          'instr': index['0x%05X' % f]['instr'],
                          'callers': index['0x%05X' % f]['callers']})
    krows.sort(key=lambda r: r['id'])
    print('speaker family: %d fn (ids %s) + colour fn 0x%05X'
          % (len(krows), [r['id'] for r in krows], COLOR_FN))

    # ---- 4. 生成用途（confidence=G：形状 + 字符串机检，不猜语义外的内容）
    gen = {}
    for r in wrows:
        f = int(r['fn'], 16)
        pcs_str = [p for p in fn_body(f) if ins[p][1] == 'pushstring'][0]
        gen[r['fn']] = {
            'purpose': '立绘差分显示包装：显示素材 `%s`（6 个形参原样转发）' % r['asset'],
            'evidence': '0x%05X pushstring \'%s\'；形状与模板 0x%05X 完全一致：'
                        'global[1669]=true → 0x0E4ED 清场 → 0x3E64F 装载/建 prim → 0x0E514 显示'
                        % (pcs_str, r['asset'], TEMPLATE),
            'confidence': 'G',
            'next': None,
        }
    for r in srows:
        f = int(r['fn'], 16)
        pcs_str = [p for p in fn_body(f) if ins[p][1] == 'pushstring'][0]
        gen[r['fn']] = {
            'purpose': '背景装载：%s（默认素材 `%s`%s）'
                       % (r['place'] or '(无名)', r['bg'],
                          '，变体 ' + '/'.join(r['variants']) if len(r['variants']) > 1 else ''),
            'evidence': '0x%05X pushstring \'%s\' → call 0x3AAEF；默认背景写 global[62]；'
                        '体内 BG 串 %s' % (pcs_str, r['place'] or r['bg'], '/'.join(r['variants'])),
            'confidence': 'G',
            'next': None,
        }
    for r in krows:
        f = int(r['fn'], 16)
        body = fn_body(f)
        strpcs = [(p, ins[p][2][0]) for p in body if ins[p][1] == 'pushstring' and ins[p][2]]
        sel = next((p for p in body if ins[p][1] == 'pushstack'), None)
        gen[r['fn']] = {
            'purpose': '说话者「%s」名前面板（global[222]=%d）：按名字变体选串，'
                       '默认「%s」' % (r['name'], r['id'],
                                      r['strings'][1] if len(r['strings']) > 1 else r['strings'][0]),
            'evidence': '%s；%s 起 pushstack 逐值 eq 选变体；随后 call 0x%05X（TextColor 配色）'
                        '与 0x3A0A0（名前打印）'
                        % ('、'.join('0x%05X \'%s\'' % (p, s) for p, s in strpcs[:3]),
                           '0x%05X' % sel if sel else '?', COLOR_FN),
            'confidence': 'G',
            'next': None,
        }
    gen['0x%05X' % COLOR_FN] = {
        'purpose': '说话者文本配色：按角色 id 逐值分支，调 TextColor 设一组颜色（29 条分支）',
        'evidence': '0x01479 pushstack[254] 起对 arg 逐值 eq 分支，每支 pushint8 若干 + syscall 112'
                    '（TextColor，argc=4，例：0x0148D 分支 (0,10,11,100)）；共 29 条 TextColor',
        'confidence': 'G',
        'next': None,
    }
    print('generated purposes: %d' % len(gen))

    if a.json:
        base = os.path.join(ROOT, 'ref')
        io.open(os.path.join(base, 'script-asset-wrappers.json'), 'w',
                encoding='utf-8', newline='\n').write(json.dumps(
                    {'schema': 'fvp-script-asset-wrappers/1', 'template': '0x%05X' % TEMPLATE,
                     'shape': list(tmpl_tokens), 'count': len(wrows), 'functions': wrows},
                    ensure_ascii=False, indent=1))
        io.open(os.path.join(base, 'script-scenes.json'), 'w',
                encoding='utf-8', newline='\n').write(json.dumps(
                    {'schema': 'fvp-script-scenes/1', 'count': len(srows),
                     'exceptions': sexc, 'functions': srows},
                    ensure_ascii=False, indent=1))
        io.open(os.path.join(base, 'script-speakers.json'), 'w',
                encoding='utf-8', newline='\n').write(json.dumps(
                    {'schema': 'fvp-script-speakers/1', 'count': len(krows),
                     'colour_fn': '0x%05X' % COLOR_FN, 'functions': krows},
                    ensure_ascii=False, indent=1))
        io.open(os.path.join(base, 'script-purposes-generated.json'), 'w',
                encoding='utf-8', newline='\n').write(json.dumps(
                    {'schema': 'fvp-script-purposes-generated/1',
                     'note': '由 scripts/scan-script-library.py 机检生成：同一形状模板 + 函数体内的字符串常量。'
                             'confidence=G 表示「用途 = 素材/地名/角色名，可由体内字符串直接读出」，不是猜。',
                     'purposes': gen}, ensure_ascii=False, indent=1))
        print('wrote 4 files under ref/')
    return 0


if __name__ == '__main__':
    sys.exit(main())