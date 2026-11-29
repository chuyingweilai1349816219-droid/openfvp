#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_narration_scene.py -- 正文「浮游旁白」那一帧的离线验收。

用户要求（2026-11-26，正文渲染要求 #2/#3）：部分正文是浮游旁白——没有可见对话框，
文字直接浮在 CG 上，位置取自脚本 `PrimSetText` 的显式几何；文本按图元绝对坐标绘制。

以前的链路只能验**标题/开场帧**（30k 步，没有文本）；正文那一帧 headless 的输入
序列到不了。这一轮给桌面外壳加了 `--dump-scene FILE --dump-scene-at MS`：
窗口把"此刻渲染的这一帧"导出成 FVPS（v4），于是正文帧可以离线验了。

本门禁做三件事：

  1. 窗口跑到旁白出现（`--dump-scene-prim 551:255 --dump-scene-xy 461,435`
     **按状态触发**：等到图元 551 是 type-5、绑定的文本层有字、alpha>=255、
     且自身 xy 正好是脚本的浮游旁白落点 (461,435) 的那一帧才导出，并在同一帧
     截图）。为什么不用 `--dump-scene-at 27000`：墙钟在负载下会抖，"27 s 时
     旁白一定已经淡入"不是确定事实 —— 套件里第一次跑就因此翻车（alpha=0、
     0 行文本）；改成"alpha=255"后又发现在旁白之前，这个图元先以**常规对话框**
     位置 (431,880)/面板 1024×202 淡入过一次，所以还要钉住 xy。
  2. 解 FVPS：断言旁白图元 `551` 是 type-5、绑定文本层 0、`alpha=255`（在画）、
     `xy=(461,435)` —— 就是脚本 `PrimSetText` 的显式面板原点
     (246×1.875, 258×1.6875) = (461.25, 435.375) 截断到整数像素；
     断言该窗口的 `TextFormat` 行首缩进 `fmt[3]=27`（v4 才带，丢了会把整行画左
     27 px，实测差 268 px）；面板 `TextBuff = 1024x540`、字号 `39x19`。
  3. 用 `bin/fvp.exe --scene` 回放同一帧，和窗口截图逐字节比对 —— 必须完全一致。

要求 #1（章节标题层 9 不画）的现状也钉在这里：图元 `553` 绑定层 9（文字「空」）
`draw=1` 但 `alpha=0`，所以不上屏。若哪天 alpha 真的升上去（或渲染改成不看 alpha），
这条会变红。

缺 exe / 游戏数据时 SKIP 并返回 0。
"""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'out', 'c')
GAME = os.path.join(r'C:\Users\Mechrevo\Downloads',
                    '\u4e94\u5f69\u6591\u6593\u7684\u4e16\u754cHD')
SCRIPT = os.path.join(GAME, 'iroseka.hcb')
SHELL = os.path.join(ROOT, 'bin', 'fvp.exe')

AT_MS = 0          # 0 = 不等墙钟，完全按图元状态触发
RUN_S = 60         # 状态触发，所以只是"最多等多久"；负载高时脚本走得慢

fails = []


def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok:
        fails.append(msg)
    return ok


class Reader(object):
    def __init__(self, data):
        self.d = data
        self.o = 0
        self.bad = False

    def i32(self):
        if self.o + 4 > len(self.d):
            self.bad = True
            return 0
        v = struct.unpack_from('<i', self.d, self.o)[0]
        self.o += 4
        return v

    def s(self):
        n = self.i32()
        if n < 0 or self.o + n > len(self.d):
            self.bad = True
            return ''
        v = self.d[self.o:self.o + n].decode('utf-8', 'replace')
        self.o += n
        return v


def parse_scene(path):
    """解 FVPS（1..4），返回 dict；解不动返回 None。"""
    with open(path, 'rb') as f:
        data = f.read()
    if data[:4] != b'FVPS':
        return None
    r = Reader(data)
    r.o = 4
    ver = r.i32()
    if ver < 1 or ver > 4:
        return None
    cw = r.i32()
    ch = r.i32()
    bg = [r.i32() for _ in range(4)]
    out = {'version': ver, 'w': cw, 'h': ch, 'bg': bg,
           'graphs': [], 'prims': [], 'texts': {}, 'layouts': {}}
    n = r.i32()
    for _ in range(n):
        slot = r.i32()
        name = r.s()
        gw = r.i32()
        gh = r.i32()
        r.i32()
        r.i32()
        frames = r.i32()
        frame = r.i32()
        out['graphs'].append((slot, name, gw, gh, frames, frame))
    n = r.i32()
    fields = ('id type draw alpha blend z x y w h u v op1 op2 angle sx sy '
              'graph tw parent').split()
    for _ in range(n):
        rec = {}
        for k in fields:
            rec[k] = r.i32()
        out['prims'].append(rec)
    n = r.i32()
    for _ in range(n):
        idx = r.i32()
        rec = {'idx': idx}
        for k in ('r g b s0 s1 o0 o1 pw ph haspos px py').split():
            rec[k] = r.i32()
        fmt = [r.i32() for _ in range(6)] if ver >= 4 else [0] * 6
        rec['fmt'] = fmt
        nlines = r.i32()
        rec['lines'] = [r.s() for _ in range(max(0, nlines))]
        out['texts'][idx] = rec
    if not r.bad:
        n = r.i32()
        for _ in range(n):
            idx = r.i32()
            out['layouts'][idx] = (r.i32(), r.i32(), r.i32(), r.i32(), r.i32())
    return None if r.bad else out


def prim_abs_xy(scene, prim_id):
    by = {p['id']: p for p in scene['prims']}
    p = by.get(prim_id)
    if p is None:
        return None
    x = y = 0
    guard = 0
    while p is not None and guard < 256:
        x += p['x']
        y += p['y']
        if p['parent'] <= 0:
            break
        p = by.get(p['parent'])
        guard += 1
    return x, y


def read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def main():
    if not os.path.isfile(SHELL):
        print('SKIP: 缺 bin/fvp.exe（先 make win32）')
        return 0
    if not os.path.isfile(SCRIPT):
        print('SKIP: 缺游戏数据 %s' % SCRIPT)
        return 0
    os.makedirs(OUT, exist_ok=True)
    scene = os.path.join(OUT, 'narration.fvps')
    shot = os.path.join(OUT, 'narration-live.bmp')
    shot2 = os.path.join(OUT, 'narration-replay.bmp')
    log = os.path.join(OUT, 'narration-live.log')
    log2 = os.path.join(OUT, 'narration-replay.log')
    for p in (scene, shot, shot2, log, log2):
        if os.path.isfile(p):
            os.remove(p)

    argv = [SHELL, '--game', GAME, '--script', 'iroseka.hcb',
            '--title-menu', '--title-hover', '0', '--auto-click', '1500',
            '--run-seconds', str(RUN_S), '--no-audio',
            '--screenshot', shot,
            '--dump-scene', scene, '--dump-scene-prim', '551',
            '--dump-scene-xy', '461,435',
            '--log', log]
    if AT_MS > 0:
        argv += ['--dump-scene-at', str(AT_MS)]
    try:
        proc = subprocess.run(argv, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=180)
    except subprocess.TimeoutExpired:
        print('FAIL: 窗口 180 s 没有退出')
        return 1
    if proc.returncode != 0:
        print('FAIL: 窗口退出码 %d' % proc.returncode)
        return 1
    if not os.path.isfile(scene) or not os.path.isfile(shot):
        print('FAIL: 没有产出场景/截图（--dump-scene 没生效？）')
        return 1

    sc = parse_scene(scene)
    if sc is None:
        print('FAIL: 场景文件解不动')
        return 1
    print('scene v%d %dx%d, graphs %d, prims %d, texts %d'
          % (sc['version'], sc['w'], sc['h'], len(sc['graphs']),
             len(sc['prims']), len(sc['texts'])))
    check(sc['version'] == 4, 'FVPS v4（文本带 TextFormat 参数）')

    by = {p['id']: p for p in sc['prims']}
    p551 = by.get(551)
    ok = check(p551 is not None, '旁白图元 551 在场景里')
    if ok:
        check(p551['type'] == 5, '551 是文本图元（type=5）')
        check(p551['tw'] == 0, '551 绑定正文层 0（tw=0）')
        check(p551['draw'] == 1, '551 draw=1')
        check(p551['alpha'] == 255,
              '551 alpha=255（在画面上，实际 %d）' % p551['alpha'])
        xy = prim_abs_xy(sc, 551)
        print('  551 xy=%d,%d abs=%s（脚本 PrimSetText 面板原点 461.25,435.375）'
              % (p551['x'], p551['y'], xy))
        check(xy == (461, 435), '551 绝对坐标 = (461,435)')

    tw0 = sc['texts'].get(0)
    ok = check(tw0 is not None, '正文文本层 0 在场景里')
    if ok:
        check(tw0['lines'], '正文层 0 有文字（%d 行）' % len(tw0['lines']))
        check(tw0['s0'] == 39 and tw0['s1'] == 19,
              'TextSize = 39x19（实际 %dx%d）' % (tw0['s0'], tw0['s1']))
        check(tw0['pw'] == 1024 and tw0['ph'] == 540,
              'TextBuff 面板 = 1024x540（实际 %dx%d）' % (tw0['pw'], tw0['ph']))
        check(tw0['fmt'][3] == 27,
              'TextFormat 行首缩进 fmt[3]=27（实际 %d）' % tw0['fmt'][3])

    # 要求 #1：层 9（章节标题「空」）的图元存在但不该上屏。
    p553 = by.get(553)
    ok = check(p553 is not None, '章节标题图元 553（层 9）在场景里')
    if ok:
        check(p553['tw'] == 9, '553 绑定层 9（tw=9）')
        check(p553['draw'] == 1, '553 draw=1')
        check(p553['alpha'] == 0,
              '553 alpha=0（不上屏 —— 用户要求层 9 不画；若变红说明它开始被画）')

    # 回放同一帧：逐字节比较（write_bmp32 同一路径，尺寸已一致时可直接比字节）。
    argv2 = [SHELL, '--game', GAME, '--script', 'iroseka.hcb', '--no-audio',
             '--scale', '1', '--scene', scene, '--run-seconds', '1.5',
             '--screenshot', shot2, '--log', log2]
    try:
        proc = subprocess.run(argv2, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=120)
    except subprocess.TimeoutExpired:
        print('FAIL: --scene 回放没有退出')
        return 1
    if proc.returncode != 0 or not os.path.isfile(shot2):
        print('FAIL: --scene 回放失败（rc=%s）' % proc.returncode)
        return 1
    a = read_bytes(shot)
    b = read_bytes(shot2)
    same = a == b
    if not same and len(a) == len(b) and a[:54] == b[:54]:
        diff = sum(1 for x, y in zip(a[54:], b[54:]) if x != y)
        print('  pixels bytes differ: %d / %d' % (diff, len(a) - 54))
    check(same, '--scene 回放与窗口实时帧逐字节一致（正文旁白帧）')

    if fails:
        print('\nFAIL: %d 项不满足' % len(fails))
        return 1
    print('\nOK: 正文浮游旁白帧可离线验：图元 551 @ (461,435)/层 0/alpha 255，'
          'TextFormat 缩进 27，回放与窗口逐像素一致')
    return 0


if __name__ == '__main__':
    sys.exit(main())