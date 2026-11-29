"""Title logo: ぬし釣り64 -> "RIVER / KING" + the original ladybug 64 ("River King 64").

  python3 tools/logo.py            previews and editable layers in gfx/logo/ and build/title/

How the game draws the logo (title overlay, ROM 0x2BEE50 = RAM 0x801E1DF0):
  * nine 64x64 CI4 pieces, images 9..17 of set 3, loaded by 0x8037D000(idx, 3, dst, pal) into
    0x80326200 + i*0x800; one shared 16-colour palette at 0x8037B110 (colour 0 clear). Rows bottom-up.
  * each piece is a textured quad: 4 vertices at RAM 0x8022BCC0 + i*0x40 (ROM 0x308D20), all nine on one
    tilted plane in 3D; the camera flies over the plane and then pulls back. Piece 8 (the ladybug) has
    its own fade-in, so it stays piece 8.
  * 64x64 CI4 is the largest texture the N64 can load with a palette, so the logo is 9 x 64x64 texels.

What this tool does: draws the English logo on a flat canvas (same texel scale as the original), covers
the art with the eight free quads, writes the quad vertices into the overlay and the textures to
LOGO_ROM, where the engine's title_tex() reads them instead of the game's loader.

Lettering is drawn here stroke by stroke (no fonts, the project lead's rule) as cut-paper capitals in the fabrics of
the original pieces: leaf prints, the red flower print, the cross print, check, plain red/orange/blue,
each piece with the original's white rim and navy edge. The ladybug is the untouched original piece.

The project lead's own logo: save the lettering as gfx/logo/title_edit.png (transparent background, same scale as
gfx/logo/english_layer.png, up to about 225x125; no ladybug, the game adds it). The build then uses it
instead of the drawn lettering: colours snap to the logo palette (gfx/logo/palette.png) and the picture
is cut into the eight pieces automatically (it says so if it needs more than eight).
"""
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, '..')
GFX = os.path.join(GAME, 'gfx', 'logo')
OVL_DELTA = 0x7FF22FA0
VTX_ROM = 0x8022BCC0 - OVL_DELTA
CALL0 = 0x801E2CAC                      # jal 0x8037D000 for image 9; the next eight follow every 0x20
LOGO_ROM = 0xEE0000                     # 9 x 0x800 texture bytes, then the 16-colour palette
SS = 4                                  # supersampling of the stroke rasteriser


def original():
    b = open(os.path.join(GFX, 'orig_pieces.bin'), 'rb').read()
    pal = struct.unpack('>16H', b[:32])
    pcs = []
    for i in range(9):
        t = b[32 + i * 0x800: 32 + (i + 1) * 0x800]
        px = [[(t[y * 32 + x // 2] >> 4) if x % 2 == 0 else t[y * 32 + x // 2] & 15 for x in range(64)]
              for y in range(64)]
        pcs.append(np.array(px[::-1], dtype=np.uint8))
    return pal, pcs


def rgba_of(pal):
    return [(((v >> 11) & 31) * 255 // 31, ((v >> 6) & 31) * 255 // 31, ((v >> 1) & 31) * 255 // 31,
             255 if v & 1 else 0) for v in pal]


# ---------------------------------------------------------------- plane geometry
def plane(rom):
    """affine map canvas (x right, y down, texels) -> 3D, fitted to the nine original quads.
    Returns (M, positions): M is 3x3 [[ox, ex, ey] per axis], positions the original canvas corners."""
    V = [[struct.unpack('>hhh', rom[VTX_ROM + i * 64 + k * 16: VTX_ROM + i * 64 + k * 16 + 6])
          for k in range(4)] for i in range(9)]
    u = np.mean([np.subtract(q[1], q[0]) for q in V], axis=0)
    v = np.mean([np.subtract(q[3], q[0]) for q in V], axis=0)
    uh, vh = u / np.linalg.norm(u), v / np.linalg.norm(v)
    k = 64 / ((np.linalg.norm(u) + np.linalg.norm(v)) / 2)
    pos = [(np.dot(q[0], uh) * k, np.dot(q[0], vh) * k) for q in V]
    x0 = min(p[0] for p in pos)
    y1 = max(p[1] for p in pos) + 64
    cpos = [(round(p[0] - x0), round(y1 - p[1] - 64)) for p in pos]       # top-left of each piece
    A, B = [], []
    for q, (cx, cy) in zip(V, cpos):
        for vert, (dx, dy) in zip(q, ((0, 64), (64, 64), (64, 0), (0, 0))):
            A.append((1, cx + dx, cy + dy))
            B.append(vert)
    M, *_ = np.linalg.lstsq(np.array(A, float), np.array(B, float), rcond=None)
    return M.T, cpos


def quad_vertices(M, cx, cy, size=64.0):
    out = []
    for dx, dy in ((0, size), (size, size), (size, 0), (0, 0)):
        p = M @ np.array((1, cx + dx, cy + dy), float)
        out.append(tuple(int(round(c)) for c in p))
    return out


# ---------------------------------------------------------------- stroke rasteriser
def catmull(pts, n=10):
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = (np.array(P[i + j], float) for j in (-1, 0, 1, 2))
        for s in range(n):
            t = s / n
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                                    + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)))
    out.append(tuple(np.array(pts[-1], float)))
    return out


def stroke_mask(size, strokes, xf):
    """strokes: list of (kind, [(x, y, halfwidth)...]); kind 'l' straight, 'c' curved.
    Ends are cut flat, joints are round. xf maps local (x, y) to canvas texels."""
    W, H = size
    im = Image.new('L', (W * SS, H * SS), 0)
    dr = ImageDraw.Draw(im)
    for kind, pts in strokes:
        pts = [(p[0], p[1], p[2]) for p in pts]
        if kind == 'c':
            pts = catmull(pts)
        T = [xf(p[0], p[1]) + (p[2] * xf.scale,) for p in pts]
        for a, b in zip(T, T[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L, dx / L
            poly = [(a[0] + nx * a[2], a[1] + ny * a[2]), (b[0] + nx * b[2], b[1] + ny * b[2]),
                    (b[0] - nx * b[2], b[1] - ny * b[2]), (a[0] - nx * a[2], a[1] - ny * a[2])]
            dr.polygon([(x * SS, y * SS) for x, y in poly], fill=255)
        for p in T[1:-1]:
            dr.ellipse([(p[0] - p[2]) * SS, (p[1] - p[2]) * SS, (p[0] + p[2]) * SS, (p[1] + p[2]) * SS], fill=255)
    a = np.asarray(im, dtype=np.float32).reshape(H, SS, W, SS).mean(axis=(1, 3))
    return a >= 128


class XF:
    def __init__(self, ox, oy, rot=0.0, scale=1.0, cx=19, cy=23):
        self.ox, self.oy, self.scale = ox, oy, scale
        self.c, self.s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        self.cx, self.cy = cx, cy

    def __call__(self, x, y):
        x, y = (x - self.cx) * self.scale, (y - self.cy) * self.scale
        return (self.ox + self.cx + x * self.c - y * self.s, self.oy + self.cy + x * self.s + y * self.c)


# ---------------------------------------------------------------- fabrics (palette indices of the original)
def _motif(rows, px, py, x, y, base):
    """staggered print: motif `rows` every (px, py), odd rows shifted half a period"""
    j = y // py
    xx = (x + (px // 2 if j & 1 else 0)) % px
    yy = y % py
    if yy < len(rows) and xx < len(rows[0]):
        ch = rows[yy][xx]
        if ch != '.':
            return int(ch, 16)
    return base


FABRIC = {
    # name: (colour function(x, y), rim colour just inside the white edge or None)
    'leaf_o': (lambda x, y: _motif(["..7.", "7767", "7677", "677."], 9, 7, x, y, 8), None),   # ぬ, left half
    'leaf_g': (lambda x, y: _motif([".bba", "bbab", "babb", "abb."], 10, 8, x, y, 8), None),  # 金 roof
    'flower': (lambda x, y: _motif(["8555.", "86665", "85556"], 11, 8, x, y, 7), 8),          # 勹
    'cross':  (lambda x, y: _motif(["7.7", ".8.", "6.7"], 7, 6, x, y, 5), 7),                 # り, right stroke
    'check':  (lambda x, y: 9 if (x + y) & 1 else 10, 13),                                    # り, left stroke
    'check_b': (lambda x, y: 12 if (x + y) & 1 else 11, 9),                                   # 金 dot
    'orange': (lambda x, y: 6, 7),
    'red':    (lambda x, y: 5, 7),
    'maroon': (lambda x, y: 4, 5),
    'blue':   (lambda x, y: 12, 14),
    'green':  (lambda x, y: 10, 11),
    'olive':  (lambda x, y: 11, 8),
    'white':  (lambda x, y: 15, None),
}
RING_FULL = ((1.0, 15), (2.0, 14), (4.0, 3), (5.0, 2), (5.9, 1))     # white rim, navy edge, soft blue
RING_IN = ((1.0, 15), (3.0, 3))                                       # where a patch lies on its own letter


def paint_letter(cv, parts, ring=RING_FULL):
    """parts: [(fabric, mask)], drawn in order; every patch has a white rim and a navy edge."""
    H, W = cv.shape
    union = np.zeros((H, W), bool)
    for _, m in parts:
        union |= m
    d = ndimage.distance_transform_edt(~union)
    for lim, col in reversed(ring):
        cv[(d > 0) & (d <= lim)] = col
    done = np.zeros((H, W), bool)
    for name, m in parts:
        fn, rim = FABRIC[name]
        if done.any():
            dd = ndimage.distance_transform_edt(~m)
            for lim, col in reversed(RING_IN):
                cv[(dd > 0) & (dd <= lim) & done] = col
        ys, xs = np.nonzero(m)
        inner = ndimage.binary_erosion(m, structure=np.ones((3, 3), bool))
        for y, x in zip(ys, xs):
            cv[y, x] = fn(int(x), int(y)) if (inner[y, x] or rim is None) else rim
        done |= m


# ---------------------------------------------------------------- the lettering
# Local box about 38 x 46 (cap height 46), x right, y down; (x, y, half width of the stroke).
# Stems bow a little and strokes swell or thin toward their ends, as scissors-cut paper does.
def L_R(stem, bowl):
    return [(stem, [('c', [(9, 0, 6), (7.5, 23, 6.6), (8.5, 46, 7.2)])]),
            (bowl, [('c', [(5, 6.5, 5), (18, 4.5, 5.2), (29, 8, 5.6), (32.5, 15.5, 5.8), (28, 23, 5.6), (14, 27.5, 5)]),
                    ('c', [(15, 25, 5.4), (21, 33, 6), (27, 40, 6.5), (34, 46, 7)])])]


def L_I(fab):
    return [(fab, [('c', [(9, 0, 7.2), (7, 22, 6.6), (8.5, 46, 6)])])]


def L_V(fab):
    return [(fab, [('l', [(5, 0, 6.4), (11.5, 22, 6.4), (19, 41, 6.4), (26, 21, 6), (33, 0, 5.6)])])]


def L_E(stem, a, b, c):
    return [(stem, [('c', [(8, 0, 6.2), (6.5, 23, 6.5), (7.5, 46, 6.8)])]),
            (a, [('l', [(8, 6, 5.5), (30, 4, 4.8)])]),
            (b, [('l', [(9, 23, 5), (25, 22, 4.4)])]),
            (c, [('l', [(8, 40, 5.4), (31, 41.5, 5.6)])])]


def L_K(stem, arms):
    return [(stem, [('c', [(7, 0, 6.6), (8.5, 23, 6.8), (7.5, 46, 7)])]),
            (arms, [('c', [(10, 28, 5.2), (21, 15, 5.8), (32, 1, 6.2)]),
                    ('c', [(16, 19, 5.6), (24, 31, 6.2), (34, 46, 6.8)])])]


def L_N(stems, diag):
    return [(stems, [('c', [(7.5, 46, 6.6), (6.5, 23, 6.4), (7.5, 0, 6.2)]),
                     ('c', [(31, 0, 6.2), (32, 23, 6.4), (31, 46, 6.6)])]),
            (diag, [('l', [(6, 4, 6.2), (32, 42, 6.6)])])]


def L_G(arc, bar):
    return [(arc, [('c', [(31, 11, 5.2), (24, 4, 5.8), (14, 4, 6.2), (7, 13, 6.4), (5, 24, 6.8), (8, 35, 6.4),
                          (16, 42, 6.4), (25, 42, 6), (31, 36, 5.8), (32, 28, 5.8)])]),
            (bar, [('l', [(19, 25.5, 5.4), (38, 24, 5)])])]


# big letters: (parts, x, y, rotation, scale)
ROW1 = [
    (L_R('leaf_o', 'orange'), 4, 6, -7, 0.92),
    (L_I('red'), 45, 10, 6, 0.88),
    (L_V('leaf_g'), 58, 7, -4, 0.92),
    (L_E('maroon', 'blue', 'green', 'olive'), 96, 9, 5, 0.9),
    (L_R('flower', 'flower'), 126, 6, -6, 0.92),
]
ROW2 = [
    (L_K('check', 'cross'), 46, 64, -6, 0.92),
    (L_I('blue'), 86, 68, 7, 0.88),
    (L_N('red', 'leaf_o'), 102, 65, -4, 0.92),
    (L_G('orange', 'olive'), 142, 64, 5, 0.92),
]
W, H = 224, 120
BUG_AT = (147, -14)                     # the ladybug "64" piece: its ink is x+19..x+63, y+14..y+62, so it
                                        # sits at the top right and just laps over the last R
# Where the canvas sits on the logo plane, in texels of the Japanese logo's canvas (japanese_layer.png).
# On screen one plane texel is about 1.05 px and plane y 13 is screen row 20; the Japanese logo covers
# screen rows 21..140 and the Start button begins at row 158.  "River King 64" (the project lead, 2026-11-24: no
# "Legend of the" line) is two rows of letters, drawn at full size.
SCALE = 1.0
ORIGIN = (7, 13)


def draw_rows():
    """-> [layer per row of letters], each an HxW index array (0 clear)"""
    layers = []
    for row in (ROW1, ROW2):
        cv = np.zeros((H, W), np.uint8)
        for parts, ox, oy, rot, sc in row:
            xf = XF(ox, oy, rot, sc)
            paint_letter(cv, [(f, stroke_mask((W, H), st, xf)) for f, st in parts])
        layers.append(cv)
    return layers


# ---------------------------------------------------------------- quads
def cover(layer, overlap=2):
    """sweep left to right: 64x64 boxes over one layer; neighbours share `overlap` columns"""
    out = []
    ys, xs = np.nonzero(layer)
    if not len(xs):
        return out
    x = int(xs.min())
    xmax = int(xs.max())
    while x <= xmax:
        cols = layer[:, x:x + 64]
        rows = np.nonzero(cols.any(axis=1))[0]
        if not len(rows):
            nxt = xs[xs > x + 63]
            if not len(nxt):
                break
            x = int(nxt.min())
            continue
        y0, y1 = int(rows.min()), int(rows.max())
        if y1 - y0 >= 64:
            raise ValueError('art taller than one 64-texel piece at x=%d (rows %d..%d)' % (x, y0, y1))
        y0 = max(0, min(y0 - (64 - (y1 - y0 + 1)) // 2, layer.shape[0] - 64))
        out.append((x, y0))
        if x + 64 > xmax:
            break
        x += 64 - overlap
    return out


def cover_any(img):
    """one flat picture (the project lead's PNG): split into bands of rows, then sweep each band"""
    rows = np.nonzero(img.any(axis=1))[0]
    out, y = [], int(rows.min())
    while y <= rows.max():
        band = np.zeros_like(img)
        band[y:y + 64] = img[y:y + 64]
        out += [(q, band) for q in cover(band, 2)]
        rest = rows[rows >= y + 64]
        if not len(rest):
            break
        y = int(rest.min())
    return out


def compose():
    """-> (pieces [9 x 64x64 index arrays], quad canvas positions, flat picture, canvas size)"""
    pal, orig = original()
    bug = orig[8]
    edit = os.path.join(GFX, 'title_edit.png')
    quads = []
    if os.path.exists(edit):
        rgba = rgba_of(pal)
        im = Image.open(edit).convert('RGBA')
        a = np.asarray(im)
        cols = np.array([c[:3] for c in rgba[1:]], float)
        dist = ((a[:, :, None, :3].astype(float) - cols[None, None]) ** 2).sum(axis=3)
        img = (dist.argmin(axis=2) + 1).astype(np.uint8)
        img[a[:, :, 3] < 128] = 0
        hh, ww = img.shape
        pad = np.zeros((max(hh, H), max(ww, W)), np.uint8)
        pad[:hh, :ww] = img
        for q, band in cover_any(pad):
            quads.append((q, band))
        size = (pad.shape[1], pad.shape[0])
        flat = pad
    else:
        flat = np.zeros((H, W), np.uint8)
        for layer in draw_rows():
            for q in cover(layer):
                quads.append((q, layer))
            flat[layer > 0] = layer[layer > 0]
        size = (W, H)
    if len(quads) > 8:
        raise ValueError('the logo needs %d pieces, the game has 8 (plus the ladybug)' % len(quads))
    pieces, pos = [], []
    for (x, y), layer in quads:
        p = np.zeros((64, 64), np.uint8)
        part = layer[y:y + 64, x:x + 64]
        p[:part.shape[0], :part.shape[1]] = part
        pieces.append(p)
        pos.append((x, y))
    while len(pieces) < 8:                           # unused pieces: clear, parked under the first one
        pieces.append(np.zeros((64, 64), np.uint8))
        pos.append(pos[0])
    pieces.append(bug)
    pos.append(BUG_AT)
    return pal, pieces, pos, flat, size


def render(pal, pieces, pos, size, bg=None):
    rgba = rgba_of(pal)
    im = Image.new('RGBA', size, bg or (0, 0, 0, 0))
    for p, (x, y) in zip(pieces, pos):
        t = Image.new('RGBA', (64, 64))
        t.putdata([rgba[v] for v in p.reshape(-1)])
        im.paste(t, (x, y), t)
    return im


def tex_bytes(p):
    rows = p[::-1]
    return bytes(int(r[i]) << 4 | int(r[i + 1]) for r in rows for i in range(0, 64, 2))


def patch(rom, sym):
    pal, pieces, pos, flat, size = compose()
    M, cpos = plane(bytes(rom))
    for i, (x, y) in enumerate(pos):
        sz = 64.0 if i == 8 else 64.0 * SCALE                   # the ladybug keeps its size
        for k, v in enumerate(quad_vertices(M, ORIGIN[0] + x * SCALE, ORIGIN[1] + y * SCALE, sz)):
            o = VTX_ROM + i * 64 + k * 16
            rom[o:o + 6] = struct.pack('>hhh', *v)
    blob = b''.join(tex_bytes(p) for p in pieces) + struct.pack('>16H', *pal)
    assert set(rom[LOGO_ROM:LOGO_ROM + len(blob)]) == {0xFF}, 'logo area in use'
    rom[LOGO_ROM:LOGO_ROM + len(blob)] = blob
    jal_old = struct.pack('>I', 0x0C000000 | ((0x8037D000 >> 2) & 0x3FFFFFF))
    jal_new = struct.pack('>I', 0x0C000000 | ((sym['title_tex'] >> 2) & 0x3FFFFFF))
    for i in range(9):
        o = CALL0 + i * 0x20 - OVL_DELTA
        assert rom[o:o + 4] == jal_old, hex(o)
        rom[o:o + 4] = jal_new
    return len([p for p in pieces[:8] if p.any()])


def preview():
    rom = open(os.path.join(GAME, 'rom', 'original.z64'), 'rb').read()
    pal, orig = original()
    M, cpos = plane(rom)
    ow = max(x for x, _ in cpos) + 64
    oh = max(y for _, y in cpos) + 64
    os.makedirs(GFX, exist_ok=True)
    out = os.path.join(GAME, 'build', 'title')
    os.makedirs(out, exist_ok=True)
    jp = render(pal, orig, cpos, (ow, oh))
    jp.save(os.path.join(GFX, 'japanese_layer.png'))
    pal2, pieces, pos, flat, size = compose()
    en = render(pal2, pieces, pos, size)
    en.save(os.path.join(GFX, 'english_full.png'))
    render(pal2, pieces[:8], pos[:8], size).save(os.path.join(GFX, 'english_layer.png'))
    sw = Image.new('RGB', (16 * 16, 16))
    for i, c in enumerate(rgba_of(pal)):
        sw.paste(c[:3], (i * 16, 0, i * 16 + 16, 16))
    sw.save(os.path.join(GFX, 'palette.png'))
    sky = (106, 189, 230, 255)
    sheet = Image.new('RGBA', (max(ow, size[0]) * 2 + 12, max(oh, size[1]) + 8), (40, 40, 40, 255))
    a = Image.new('RGBA', (ow, oh), sky); a.alpha_composite(jp)
    b = Image.new('RGBA', size, sky); b.alpha_composite(en)
    sheet.paste(a, (4, 4)); sheet.paste(b, (max(ow, size[0]) + 8, 4))
    sheet = sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST)
    sheet.save(os.path.join(out, 'logo_before_after.png'))
    boxes = b.copy()
    dr = ImageDraw.Draw(boxes)
    for x, y in pos:
        dr.rectangle([x, y, x + 63, y + 63], outline=(255, 255, 255, 255))
    boxes.resize((size[0] * 3, size[1] * 3), Image.NEAREST).save(os.path.join(out, 'logo_pieces_en.png'))
    print('pieces used:', len([p for p in pieces[:8] if p.any()]), 'positions:', pos)


if __name__ == '__main__':
    preview()
