#!/usr/bin/env python3
"""fitcheck.py <file> [file...]: simulate en_label wrapping (engine/font.h widths, 256 px lines)
and list translated strings whose English needs more lines than the Japanese had, or whose last
line is wider than the Japanese last line. Labels only; dialogue windows wrap differently."""
import json, re, sys, os
G = os.path.dirname(os.path.abspath(__file__)) + '/..'
W = [int(x) for x in re.search(r'FONTW\[95\]=\{([^}]*)\}', open(G + '/engine/font.h').read()).group(1).split(',')]
def cw(c): o = ord(c); return W[o - 0x20] if 0x20 <= o < 0x7F else 8
def lines(t, LW=256):
    out = []; 
    for para in t.split('<br>'):
        x = 0; cur = ''
        for word in para.split(' '):
            ww = sum(cw(c) for c in word); sp = cw(' ') if cur else 0
            if cur and x + sp + ww > LW + 1: out.append(x); cur = word; x = ww
            else: cur = (cur + ' ' + word) if cur else word; x += sp + ww
        out.append(x)
    return out
def check(e):
    jp = re.sub(r'<[^>]*>|\{[^}]*\}', 'X', e['jp']).rstrip('　 ')
    cells = len(jp); maxl = max(1, (cells + 15) // 16)
    en = re.sub(r'\{name\}|<name>', 'Ichiro', e['en']); en = re.sub(r'\{[^}]*\}', '00', en)
    ls = lines(en)
    lastcap = (cells - 16 * (maxl - 1)) * 16
    if len(ls) > maxl: return 'needs %d lines, has %d (%d cells)' % (len(ls), maxl, cells)
    if len(ls) == maxl and ls[-1] > lastcap and maxl > 1: return 'last line %dpx > %dpx' % (ls[-1], lastcap)
    if maxl == 1 and ls[0] > cells * 16: return 'width %dpx > %d cells (%dpx)' % (ls[0], cells, cells * 16)
    return None
for f in sys.argv[1:]:
    d = json.load(open(f if f.endswith('.json') else G + '/script/%s.json' % f))
    for e in d['entries']:
        if e.get('en') and not e['notes'].startswith('SKIP'):
            r = check(e)
            if r: print(e['id'], r, '|', e['en'])
