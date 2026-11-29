#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FVPS 场景文件的最小解析器（门禁共用）。

格式见 `src/gfx.c` 的 `gfx_scene_export()`：header "FVPS" + u32 版本，
v1..v4；v3 起按**绘制顺序**写图元（含根组 0），v4 起文本记录多 6 个
`TextFormat` 参数（`fmt[]`，其中 `fmt[3]` 是行首缩进）。

移植自 `tests/verify_narration_scene.py`（第 14 轮写的），第 18 轮抽出来给
"正文常规对话框帧"的门禁复用，避免两份解析器漂移。
"""
import struct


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
    if ver < 1 or ver > 5:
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
        # v5：size_h_set 在行数据之后
        rec['size_h_set'] = r.i32() if ver >= 5 else None
        out['texts'][idx] = rec
    if not r.bad:
        n = r.i32()
        for _ in range(n):
            idx = r.i32()
            out['layouts'][idx] = (r.i32(), r.i32(), r.i32(), r.i32(),
                                   r.i32())
    return None if r.bad else out


def prim_abs_xy(scene, prim_id):
    """图元沿父链累加的绝对坐标；父链断了就用已累加的值。"""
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