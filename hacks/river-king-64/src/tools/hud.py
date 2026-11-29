"""HUD / menu graphics: the 25 LZSS-compressed 64x64 4bpp tiles behind the field status
panel, command menus, aquarium, shop receipts and so on (table at RAM 0x800A192C).

Each tile is drawn on screen by "items" {x, y, w, h, texel offset = t*64+s, ...} from the
screen tables at 0x800B0DA4.., so a word can sit anywhere in its tile.  This module redraws
the Japanese words in English (Terminus 12, normal or condensed), recompresses the tiles,
and returns ROM patches: new tile data (placed after the text engine), the tile headers,
item-list edits, and the location-name table for the engine's hud_loc().

  python3 tools/hud.py            -> build/hud/*.png previews (original | English)
"""
import os, sys, json, struct
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

RAM_DELTA = 0x7FFFF400
TILE_TAB = 0x800A192C
NTILES = 25
INK, BG = 9, 4

# ---------------------------------------------------------------- LZSS (game format)
def lzdec(src):
    out = bytearray(); i = 0; flags = 0
    while True:
        flags >>= 1
        if not flags & 0x100:
            if i >= len(src): break
            flags = src[i] | 0xFF00; i += 1
        if flags & 1:
            if i >= len(src): break
            out.append(src[i]); i += 1
        else:
            if i + 1 >= len(src): break
            b0, b1 = src[i], src[i + 1]; i += 2
            pos = b0 | ((b1 & 0xF0) << 4); ln = (b1 & 0xF) + 3
            s = len(out) - ((len(out) - pos) & 0xFFF)
            for k in range(ln):
                out.append(out[s + k] if 0 <= s + k < len(out) else 0)
    return bytes(out)


def lzenc(data):
    out = bytearray(); i = 0; n = len(data); heads = {}

    def add(k):
        if k + 3 <= n:
            heads.setdefault(data[k:k + 3], []).append(k)
    while i < n:
        flagpos = len(out); out.append(0); flags = 0
        for bit in range(8):
            if i >= n: break
            best_len, best_j = 0, 0
            maxlen = min(18, n - i)
            for j in reversed(heads.get(data[i:i + 3], [])):
                if i - j > 4095: break
                l = 3
                while l < maxlen and data[j + l] == data[i + l]:
                    l += 1
                if l > best_len:
                    best_len, best_j = l, j
                    if l == maxlen: break
            if best_len >= 3:
                pos = best_j & 0xFFF
                out.append(pos & 0xFF); out.append(((pos >> 8) << 4) | (best_len - 3))
                for k in range(i, i + best_len): add(k)
                i += best_len
            else:
                flags |= 1 << bit; out.append(data[i]); add(i); i += 1
        out[flagpos] = flags
    return bytes(out)


# ---------------------------------------------------------------- fonts
FONT_CACHE = os.path.join(HERE, 'hud_font.json')
TER = '/usr/share/fonts/X11/misc/ter-u12n_iso-8859-1.pcf.gz'


def fonts():
    """hand-drawn lettering (tools/hud_letters.py) plus an auto-condensed variant for 16 px cells"""
    from hud_letters import font, cond_overrides
    from hudfont import condense
    f = font()
    fc = condense(f); fc.update(cond_overrides())
    return f, fc


NORMAL, COND = fonts()
from hud_letters import short_font
SHORT = short_font()   # location list and place names: 10 px pitch / 11 px window
from hudfont import condense as _condense
SCOND = _condense(SHORT)
GLYPH_H = 12          # Terminus 12: rows 0..11 hold ascenders and descenders


def measure(font, text, gap=1, space=3):
    w = 0
    for i, c in enumerate(text):
        w += space if c == ' ' else len(font[c][0])
        if i < len(text) - 1 and c != ' ' and text[i + 1] != ' ':
            w += gap
    return w


def render(font, text, gap=1, space=3):
    W = measure(font, text, gap, space)
    rows = [[0] * W for _ in range(GLYPH_H)]; x = 0
    for i, c in enumerate(text):
        if c == ' ':
            x += space; continue
        g = font[c]
        for y in range(GLYPH_H):
            for k, v in enumerate(g[y]):
                if v: rows[y][x + k] = 1
        x += len(g[0])
        if i < len(text) - 1 and text[i + 1] != ' ':
            x += gap
    return rows


def squeeze(rows, w):
    W = len(rows[0])
    if W <= w: return rows
    keep = [int(k * W / w) for k in range(w)]
    return [[r[k] for k in keep] for r in rows]


def text_bitmap(text, w, font=None):
    """best fit: normal, then condensed, then condensed squeezed"""
    if font == 's':                    # place names: short letters, ink rows 1..10
        r = render(SHORT, text)
        if len(r[0]) > w - 1:
            for sp in (3, 2):
                rc = render(SCOND, text, space=sp)
                if len(rc[0]) < len(r[0]): r = rc
                if len(r[0]) <= w: break
    elif font == 'c':
        r = render(COND, text)
    elif font == 'n':
        r = render(NORMAL, text)
    else:
        r = render(NORMAL, text)
        if len(r[0]) > w - 2:          # keep two pixels of air before the next word
            rc = render(COND, text)
            if len(rc[0]) < len(r[0]): r = rc
    if len(r[0]) > w:
        print('  squeeze %r %d->%d' % (text, len(r[0]), w))
        r = squeeze(r, w)
    return r

# ---------------------------------------------------------------- tile pixels
def load_tiles(rom):
    tiles, heads = [], []
    for i in range(NTILES):
        h = struct.unpack('>I', rom[TILE_TAB - RAM_DELTA + i * 4:][:4])[0] - RAM_DELTA
        ln, = struct.unpack('>H', rom[h:h + 2]); src = struct.unpack('>I', rom[h + 4:h + 8])[0] - RAM_DELTA
        raw = lzdec(rom[src:src + ln])
        px = [[0] * 64 for _ in range(64)]
        for k, b in enumerate(raw[:0x800]):
            px[k // 32][(k % 32) * 2] = b >> 4; px[k // 32][(k % 32) * 2 + 1] = b & 15
        tiles.append(px); heads.append(h)
    return tiles, heads


def pack(px):
    return bytes((px[y][x] << 4) | px[y][x + 1] for y in range(64) for x in range(0, 64, 2))


def clear(px, x, y, w, h):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            px[yy][xx] = BG


def blit(px, bm, x, y):
    for yy, row in enumerate(bm):
        for xx, v in enumerate(row):
            if v and 0 <= y + yy < len(px) and 0 <= x + xx < len(px[0]):
                px[y + yy][x + xx] = INK


def place(px, x, y, w, text, align='l', h=16, font=None, top=None):
    """clear the rect and draw text in it; returns (x0, width) of the ink"""
    clear(px, x, y, w, h)
    if not text: return (x, 0)
    bm = text_bitmap(text, w - (1 if align == 'l' else 0), font)
    bw = len(bm[0])
    if align == 'l': x0 = x + 1
    elif align == 'r': x0 = x + w - bw
    else: x0 = x + (w - bw) // 2
    if top is None: top = 0 if font == 's' else (h - GLYPH_H) // 2
    blit(px, bm, x0, y + top)
    return (x0, bw)

# ---------------------------------------------------------------- the English layout
# ('t', tile, x, y, w, text[, align[, font]])   one word in its Japanese rect (16 px high)
# ('s', [(tile, x, y, w), ...], text, align)       one phrase drawn across pieces that the
#                                                  game places side by side on screen
T = [
    # status panel: stamina / money / exp, seasons, times of day (season/time are 16 px cells
    # picked by code, so they stay 16 px)
    ('t', 1, 0, 0, 32, 'HP'), ('t', 1, 32, 0, 32, 'Money'), ('t', 1, 0, 16, 48, 'EXP'),
    ('t', 1, 0, 32, 16, 'Spr', 'c', 'c'), ('t', 1, 16, 32, 16, 'Sum', 'c', 'c'),
    ('t', 1, 32, 32, 16, 'Fall', 'c', 'c'), ('t', 1, 48, 32, 16, 'Win', 'c', 'c'),
    ('t', 1, 0, 48, 16, 'Mrn', 'c', 'c'), ('t', 1, 16, 48, 16, 'Day', 'c', 'c'),
    ('t', 1, 32, 48, 16, 'Eve', 'c', 'c'), ('t', 1, 48, 48, 16, 'Ngt', 'c', 'c'),
    # field commands
    ('t', 3, 0, 0, 32, 'Eat'), ('t', 3, 32, 0, 32, 'Items'),
    ('t', 3, 0, 16, 32, 'Fish'), ('t', 3, 32, 16, 32, 'Move'),
    ('t', 3, 0, 32, 32, 'Creel'), ('t', 3, 32, 32, 32, 'Orders'),
    ('t', 3, 0, 48, 32, 'Cooler'), ('t', 3, 32, 48, 32, 'Action'),
    # tackle / containers
    ('t', 4, 0, 0, 32, 'Bait'), ('s', [(4, 32, 0, 32), (4, 48, 16, 16)], 'Flowers', 'l'),
    ('t', 4, 0, 16, 48, 'Lures'), ('t', 4, 0, 32, 48, 'Flies'),
    ('t', 4, 48, 32, 16, 'Gem', 'c', 'c'), ('t', 4, 48, 48, 16, 'Itm', 'c', 'c'),
    ('t', 4, 0, 48, 16, 'Bug', 'r', 'c'), ('t', 4, 16, 48, 32, ' Cage'),
    ('t', 5, 0, 0, 48, 'Bugs'), ('t', 5, 0, 16, 48, 'Flowers'),
    ('t', 5, 0, 32, 48, 'Tackle'), ('t', 5, 0, 48, 48, 'Storage', 'l', 'c'),
    ('t', 6, 0, 0, 32, 'Fight'), ('t', 6, 32, 0, 32, 'Gather'),
    ('t', 6, 0, 16, 32, 'Water'), ('t', 6, 0, 32, 48, 'Run'), ('t', 6, 0, 48, 48, 'Feed'),
    # t6 (32,16) Stream and all of t7: see LOC below
    ('t', 8, 32, 32, 32, 'Total'), ('t', 8, 0, 48, 16, ''),
    # fishing styles
    ('t', 9, 0, 0, 64, 'Float Fishing'),
    ('t', 9, 0, 16, 32, 'Lure'), ('t', 9, 32, 16, 32, 'Octo'),
    ('t', 9, 0, 32, 32, 'Fly'), ('t', 9, 32, 32, 32, 'Decoy'),
    ('t', 9, 0, 48, 64, 'Tenkara'),
    ('t', 10, 0, 0, 32, 'Myaku'), ('t', 10, 32, 0, 32, 'Cast'),
    ('t', 10, 0, 16, 32, 'Hechi'), ('t', 10, 32, 16, 32, 'Sabiki'),
    ('t', 10, 0, 32, 64, 'Ledgering'), ('t', 10, 0, 48, 64, 'Smelt Fishing'),
    ('t', 11, 0, 0, 32, 'Rod'), ('t', 11, 32, 0, 32, 'Hook'),
    ('t', 11, 0, 16, 64, 'Basket/Boom'), ('t', 11, 0, 32, 48, 'Sinker'), ('t', 11, 0, 48, 48, 'Food'),
    # boat / yes-no / float-sinker
    ('t', 12, 0, 0, 48, 'Get Off'),
    # yes/no: the Japanese row is は い い え and the game showed cells 0-1 for yes and 1-3 for no
    # (sharing い).  English gets 32 px each; EDITS points the "no" item at the second half.
    ('t', 12, 0, 16, 32, 'Yes'), ('t', 12, 32, 16, 32, 'No'),
    ('t', 12, 16, 48, 48, 'Float/Wt'),
    # shop receipts
    ('t', 13, 0, 0, 32, 'Name'), ('t', 13, 32, 0, 32, 'Length'),
    ('t', 13, 0, 16, 32, 'Total'), ('t', 13, 32, 16, 32, 'Amount'),
    ('t', 13, 0, 32, 16, 'Qty', 'l', 'c'), ('t', 13, 16, 32, 16, ''), ('t', 13, 32, 32, 32, 'Price'),
    ('t', 13, 0, 48, 16, 'yen', 'l', 'c'), ('t', 13, 32, 48, 32, 'Mark'),
    # places
    ('t', 14, 0, 0, 32, 'Cave', 'l', 's'), ('t', 14, 32, 0, 32, 'House', 'l', 's'),
    ('t', 14, 0, 16, 32, 'Fishery', 'c', 's'), ('t', 14, 32, 16, 32, 'Shrine', 'l', 's'),
    ('t', 14, 0, 32, 32, 'Hut', 'l', 's'), ('t', 14, 32, 32, 32, 'Boats', 'l', 's'),
    # row 48 is 隠し宿屋: the game shows x 0-47 (隠し宿, hidden inn) or x 32-63 (宿屋, inn), so "Inn"
    # sits in the 16 px both windows share
    ('t', 14, 0, 48, 64, ''), ('t', 14, 0, 48, 30, 'Hidden', 'r', 's'), ('t', 14, 32, 48, 16, 'Inn', 'l', 's'),
    ('t', 15, 0, 0, 64, 'Cooking Club', 'l', 's'), ('t', 15, 0, 16, 32, 'Falls', 'l', 's'), ('t', 15, 32, 16, 32, 'Well', 'l', 's'),
    ('t', 15, 0, 32, 64, 'Tackle Shop', 'l', 's'), ('t', 15, 0, 48, 64, ''), ('t', 15, 0, 48, 48, 'Dango Shop', 'l', 's'),   # 48 px window
    ('t', 16, 0, 0, 64, 'Pay Pond', 'l', 's'), ('t', 16, 0, 16, 64, 'Grocer', 'l', 's'),
    ('t', 16, 0, 32, 64, 'Souvenirs', 'l', 's'), ('t', 16, 0, 48, 64, 'Sushi Bar', 'l', 's'),
    ('t', 17, 0, 0, 64, "Mayor's House", 'l', 's'), ('t', 17, 0, 16, 64, 'Home', 'l', 's'),
    ('t', 17, 0, 32, 64, "Shigesato's", 'l', 's'),
    # aquarium
    ('t', 18, 0, 0, 32, 'Tank'), ('t', 18, 0, 16, 32, 'View'), ('t', 18, 32, 16, 32, 'Orders'),
    ('t', 18, 0, 32, 32, 'Take'), ('t', 18, 32, 32, 32, 'Exit'), ('t', 18, 0, 48, 48, 'Put In'),
    ('t', 18, 48, 48, 16, 'RIP', 'c', 'c'),
    ('t', 19, 0, 0, 48, 'Goldfish', 'r'), ('s', [(19, 48, 0, 16), (19, 48, 16, 16)], ' Food', 'l'),
    ('t', 19, 0, 16, 48, 'Plant', 'r'), ('t', 19, 0, 32, 48, 'Animal', 'r'),
    ('t', 19, 0, 48, 48, 'Frog'), ('t', 19, 48, 32, 16, 'Sea', 'c', 'c'),
    ('t', 19, 48, 48, 16, 'Riv', 'c', 'c'),
    ('t', 20, 0, 0, 48, 'Light'), ('t', 20, 0, 16, 16, 'ON', 'c'), ('t', 20, 16, 16, 16, 'OFF', 'c', 'c'),
    ('t', 20, 32, 16, 32, 'Water'), ('t', 20, 32, 32, 32, 'inch'),
    ('t', 20, 0, 48, 32, 'Fresh'), ('t', 20, 32, 48, 32, 'Salt'),
    ('t', 21, 0, 0, 48, 'Size'),
    ('s', [(21, 0, 16, 64), (21, 48, 0, 16)], 'Clean Tank', 'l'),
    ('s', [(21, 0, 32, 64), (21, 0, 48, 32)], 'Change Decor', 'l'),
    ('t', 21, 32, 48, 32, 'Creel'),
    ('t', 22, 0, 0, 48, 'Bug Cage'), ('t', 22, 32, 16, 16, 'Riv', 'c', 'c'), ('t', 22, 48, 16, 16, 'Sea', 'c', 'c'),
    ('t', 23, 0, 0, 64, 'Fish Life'), ('t', 23, 0, 16, 64, 'Wildlife'),
    ('t', 23, 0, 32, 64, 'Plant Life'), ('t', 23, 0, 48, 64, 'Insect Life'),
    ('t', 24, 0, 0, 64, 'Stone Bag'), ('t', 24, 0, 16, 64, 'Ladybug Cage'), ('t', 24, 0, 32, 64, 'Herb Basket'),
]

# location names (status panel), packed on 10 px rows and drawn 11 px high.
# id: (text, row, font); 'Lake' (id 6) is the tail of 'Alpine Lake'; id 9 is in tile 6.
LOC_ROWS = [['Breakwater'], ['Midstream'], ['Coast', 'Plains'], ['Marsh', 'Creek'], ['Pond'], ['Alpine Lake']]
LOC_IDS = ['Coast', 'Breakwater', 'Plains', 'Marsh', 'Pond', 'Midstream', 'Lake', 'Creek', 'Alpine Lake', 'Stream']
LOC_AREA = (32, 64)   # status panel: x 32..96 for the name

# item-list edits: (RAM address of item, field, value); fields x y w h off
ITEM = {'x': 0, 'y': 2, 'w': 4, 'h': 6, 'off': 8}


def off(s, t): return t * 64 + s


EDITS = [
    # flower basket (花 + shared かご): 'Flowers' across tile 4 (32,0) 32 px and the free (48,16)
    # 16 px, so the pair keeps its original 48 px (the shared ' Box' overran the window)
    *[(a, 'w', 32) for a in (0x800AE0E4, 0x800AE114, 0x800B0A04, 0x800AF444)],
    *[(a, 'x', x + 16) for a, x in ((0x800AE0F4, 270), (0x800AE124, 216), (0x800B0A14, 84), (0x800AF454, 208))],
    *[(a, 'w', 16) for a in (0x800AE0F4, 0x800AE124, 0x800B0A14, 0x800AF454)],
    *[(a, 'off', off(48, 16)) for a in (0x800AE0F4, 0x800AE124, 0x800B0A14, 0x800AF454)],
    # receipt header: 'Name' in one 32 px item, the second half blank
    *[(a, 'w', 32) for a in (0x800AE5A4, 0x800AE694, 0x800AE844)],
    *[(a, 'off', off(16, 32)) for a in (0x800AE5B4, 0x800AE6A4, 0x800AE854)],
    # aquarium: ON/OFF in 16 px each, 'Water' label in the freed (32,16)
    *[(a, 'w', 16) for a in (0x800B0934, 0x800B0944, 0x800B0864, 0x800B0874)],
    *[(a, 'off', off(16, 16)) for a in (0x800B0944, 0x800B0874)],
    (0x800B09A4, 'w', 32), (0x800B09A4, 'off', off(32, 16)),
    # yes/no box: "No" from its own 32 px (was 48 px starting inside "Yes")
    (0x800ADC64, 'w', 32), (0x800ADC64, 'off', off(32, 16)),
    # fish sale receipt: the row is  10 yen(+- 0)  and the Japanese half-width yen sign left the
    # bracket 12 px after it, which cut "yen" to "ye(".  Bracket group moved right (4, then 3).
    *[(a, 'x', 248) for a in (0x800AEC04, 0x800AEC24, 0x800AEC44, 0x800AEC64)],
    *[(a, 'x', 253) for a in (0x800AEC14, 0x800AEC34, 0x800AEC54, 0x800AEC74)],
    *[(a, 'x', 277) for a in (0x800AEC84, 0x800AEC94, 0x800AECA4, 0x800AECB4)],
    *[(a, 'x', 261) for a in (0x800AECC4, 0x800AECE4, 0x800AED04, 0x800AED24)],
    *[(a, 'x', 269) for a in (0x800AECD4, 0x800AECF4, 0x800AED14, 0x800AED34)],
    # tank menu: エサ means feeding here, not bait, but the game took the word from the tackle tile
    # (4), where it has to read 'Bait'.  The menu's third record (0x800B0E94: tile 4, slot 5, one
    # item) now loads tile 6 instead and its item shows that tile's 'Feed' (餌付け, 0,48).
    # ('x' is the u16 at offset 0 = the record's tile.)
    (0x800B0E94, 'x', 6), (0x800ADF34, 'off', off(0, 48)),
    # status panel location name: 12 px high
    (0x800ADA24, 'h', 11), (0x800ADA24, 'y', 18), (0x800ADA34, 'h', 11), (0x800ADA34, 'y', 21),
]


def build(rom):
    """returns (tiles(list of 0x800-byte), loc table [(off,x,w)]*10, edits)"""
    tiles, heads = load_tiles(rom)
    for e in T:
        if e[0] == 't':
            _, t, x, y, w, text, *rest = e
            align = rest[0] if rest else 'l'; font = rest[1] if len(rest) > 1 else None
            place(tiles[t], x, y, w, text, align, font=font)
        else:
            _, pieces, text, align = e
            W = sum(p[3] for p in pieces)
            strip = [[BG] * W for _ in range(16)]
            place(strip, 0, 0, W, text, align)  # place() works on any 2-D list
            sx = 0
            for t, x, y, w in pieces:
                for yy in range(16):
                    tiles[t][y + yy][x:x + w] = strip[yy][sx:sx + w]
                sx += w
    # locations: windows 11 px high at a 10 px pitch (ink rows 1..9 of the glyph cell);
    # 'Alpine Lake' has a descender, so it goes last with its ink starting at the window top
    loc = {}
    px = tiles[7]
    clear(px, 0, 0, 64, 64)
    for r, words in enumerate(LOC_ROWS):
        y = r * 10 if r < 5 else 51 - 1
        x = 0
        gap = 2 if sum(measure(SHORT, w) for w in words) + 2 * (len(words) - 1) <= 64 else 1
        for wd in words:
            bm = render(SHORT, wd); bw = len(bm[0])
            blit(px, bm, x, y)
            loc[wd] = (off(x, y if r < 5 else y + 1), bw)
            if wd == 'Alpine Lake':
                lx = measure(SHORT, 'Alpine ')
                loc['Lake'] = (off(x + lx, y + 1), bw - lx)
            x = (x + bw + gap + 1) & ~1
        assert x - gap <= 65, words
    # Stream (id 9, tile 6 at (32,16)): ink rows 18..29 so it also works as a 16 px item
    x0, bw = place(tiles[6], 32, 16, 32, 'Stream')
    loc['Stream'] = (off(x0 & ~1, 18), bw + (x0 & 1))
    table = []
    for wd in LOC_IDS:
        o, w = loc[wd]
        w = (w + 1) & ~1
        x = LOC_AREA[0] + (LOC_AREA[1] - w) // 2
        table.append((o, x, w))
    return [pack(p) for p in tiles], table, EDITS


def preview(rom, outdir):
    from PIL import Image
    orig, _ = load_tiles(rom)
    new, table, _ = build(rom)
    os.makedirs(outdir, exist_ok=True)
    S = 3
    im = Image.new('RGB', ((64 * 2 + 8) * S * 5, 72 * S * 5), (60, 0, 0))
    for i in range(NTILES):
        for k, px in enumerate((orig[i], [[(b >> (4 if (x % 2 == 0) else 0)) & 15 for x in range(64) for b in [new[i][y * 32 + x // 2]]] for y in range(64)])):
            t = Image.new('RGB', (64, 64))
            t.putdata([(230, 240, 220) if v == INK else (0, 60, 0) for row in px for v in row])
            t = t.resize((64 * S, 64 * S), Image.NEAREST)
            im.paste(t, (((i % 5) * (136) + k * 68) * S, (i // 5) * 72 * S))
    im.save(os.path.join(outdir, 'hud_tiles.png'))
    print('loc table', table)


if __name__ == '__main__':
    ROOT = os.path.dirname(HERE)
    rom = open(os.path.join(ROOT, 'rom', 'original.z64'), 'rb').read()
    preview(rom, os.path.join(ROOT, 'build', 'hud'))
