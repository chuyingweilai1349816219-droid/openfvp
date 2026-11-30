# -*- coding: utf-8 -*-
"""在 PE（exe/dll）里搜字符串：ASCII 与 UTF-16LE 两种编码都查，用于找 GDI 字体名。

用法：python scripts/find-pe-strings.py <binary> [pattern ...]
不给 pattern 时打印所有长度 >= 6 的字符串。
"""
import re
import sys


def strings(data, minlen=6):
    out = []
    # ASCII
    for m in re.finditer(rb'[\x20-\x7e]{%d,}' % minlen, data):
        out.append(('ascii', m.start(), m.group().decode('ascii', 'replace')))
    # UTF-16LE（GDI 的 LogFontW 用 WCHAR）
    for m in re.finditer(rb'(?:[\x20-\x7e]\x00){%d,}' % minlen, data):
        out.append(('utf16', m.start(), m.group().decode('utf-16le', 'replace')))
    return out


def main(argv):
    path = argv[1]
    pats = argv[2:]
    data = open(path, 'rb').read()
    rows = strings(data)
    sel = []
    for enc, off, s in rows:
        if pats and not any(re.search(p, s, re.I) for p in pats):
            continue
        sel.append((enc, off, s))
    for enc, off, s in sel[:200]:
        print('%s 0x%06x %s' % (enc, off, s))
    print('# total %d (matched %d)' % (len(rows), len(sel)))


if __name__ == '__main__':
    main(sys.argv)