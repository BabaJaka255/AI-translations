"""English lettering for event illustrations, shop fixtures and ending panels.

The input is always the player's TIM. Coordinates are in the source texture,
not the scaled screen. Only changed pixels get new palette indices. No
palette, alpha, dimensions, offsets or product pictures are replaced.
"""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

import c3tex

FONT = str(Path(__file__).resolve().parent / 'fonts' / 'Inter-ExtraBold.otf')
RED = '#e83336'
BLUE = '#29409b'
INK = '#27262e'
WHITE = '#ffffff'
PAPER = '#fbfaf5'


@lru_cache(maxsize=192)
def letters(text, w, h, color, stroke=None, turn=0):
    """Fit the ink of a short label, including signs running down the page."""
    if turn:
        return letters(text, h, w, color, stroke).transpose(
            Image.Transpose.ROTATE_270 if turn > 0 else Image.Transpose.ROTATE_90)
    size = max(32, h * 4)
    font = ImageFont.truetype(FONT, size)
    pen = max(2, size // 18) if stroke else 0
    x, y, r, b = font.getbbox(text, stroke_width=pen)
    im = Image.new('RGBA', (r - x + 2, b - y + 2))
    ImageDraw.Draw(im).text((1 - x, 1 - y), text, font=font, fill=color,
                            stroke_width=pen, stroke_fill=stroke)
    return im.crop(im.getbbox()).resize((w, h), Image.Resampling.LANCZOS)


def label(im, box, text, color=INK, bg=None, inset=0, stroke=None, turn=0):
    x, y, r, b = box
    if bg is not None:
        im.paste(bg, box)
    img = letters(text, r - x - 2 * inset, b - y - 2 * inset, color, stroke, turn)
    if im.mode == 'RGBA':
        im.alpha_composite(img, (x + inset, y + inset))
    else:
        im.paste(img, (x + inset, y + inset), img)


def plane(im, img, corners):
    """Map a rectangular label to four corners, clockwise from the top left."""
    # Solve the inverse map (eight perspective coefficients) in local pixels.
    left, top = map(min, zip(*corners))
    right, bottom = map(max, zip(*corners))
    a = []
    for (x, y), (u, v) in zip(corners, [(0, 0), (img.width, 0), img.size, (0, img.height)]):
        x, y = x - left, y - top
        a.extend([[x, y, 1, 0, 0, 0, -u*x, -u*y, u],
                  [0, 0, 0, x, y, 1, -v*x, -v*y, v]])
    for k in range(8):
        p = max(range(k, 8), key=lambda j: abs(a[j][k]))
        a[k], a[p] = a[p], a[k]
        a[k] = [t / a[k][k] for t in a[k]]
        for j in range(8):
            if j != k:
                a[j] = [t - a[j][k] * z for t, z in zip(a[j], a[k])]
    mask = img.convert('RGBA').transform((right - left, bottom - top),
            Image.Transform.PERSPECTIVE, [row[-1] for row in a], Image.Resampling.BICUBIC)
    im.paste(mask, (left, top), mask)


def skew(im, corners, text, color=INK, bg=None, stroke=None, turn=0):
    """Typeset at double resolution before mapping onto an angled surface."""
    w = 2 * max(abs(corners[1][i]-corners[0][i]) for i in (0, 1))
    h = 2 * max(abs(corners[3][i]-corners[0][i]) for i in (0, 1))
    pad = max(2, min(w, h) // 9) if bg else 0
    panel = Image.new('RGBA', (w, h), bg or (0, 0, 0, 0))
    label(panel, (0, 0, w, h), text, color, inset=pad, stroke=stroke, turn=turn)
    plane(im, panel, corners)


def preserve(im, original, polygons):
    """Put fingers, confetti and other objects in front of the printed words."""
    mask = Image.new('1', im.size)
    for points in polygons:
        ImageDraw.Draw(mask).polygon(points, 1)
    im.paste(original, mask=mask)


def repaint(data, at, draw, *args):
    """Edit an opaque indexed TIM in place, preserving all untouched indices."""
    t = c3tex.tim_parse(data, at)
    pal = t['clut']['colors']
    if t['bpp'] != 8 or not 1 <= len(pal) <= 256 or any(c[3] != 255 for c in pal):
        raise ValueError('Unexpected sign palette')
    original = c3tex.tim_image(data, at)
    before = original.convert('RGB')
    after = before.copy()
    draw(after, *args)
    diff = ImageChops.difference(before, after)
    box = diff.getbbox()
    if not box:
        raise ValueError(f'No changed pixels for {draw.__name__} {args}')
    r, g, b = diff.crop(box).split()
    mask = ImageChops.lighter(r, ImageChops.lighter(g, b)).point(lambda p: 255 if p else 0)
    table = Image.new('P', (1, 1))
    table.putpalette(bytes(v for c in pal for v in c[:3]))
    pixels = after.crop(box).quantize(palette=table, dither=Image.Dither.NONE)
    if pixels.getextrema()[1] >= len(pal):
        raise ValueError('Sign uses an undefined palette entry')
    original.paste(pixels, box, mask)
    pos = t['img_off']
    if original.width * original.height != t['img_len']:
        raise ValueError('Unexpected TIM size')
    data[pos:pos + t['img_len']] = original.tobytes()


def welcome(im, box, lawson=False):
    text = 'Your neighborhood stop' if lawson else 'Welcome!'
    x, y, r, b = box
    # Extend the gradient at the edge of the sign.
    strip = im.crop((x, y, x + 1, b)).resize((r-x, b-y))
    im.paste(strip, (x, y))
    pad = 1 if b-y < 12 else 2
    dx = pad if lawson else min(14, (r-x)//9)
    label(im, (x+dx, y+pad, r-dx, b-pad), text, WHITE)


def ribbon(im, star=False, sepia=False):
    # Lay the letters along the centreline of the curling prize ribbon.
    t = 'STAR EARNED!' if star else 'No. 1 in Service'
    fg = '#a55450' if sepia else '#ec3c37'
    kx, ky = (2/3, 196/288) if sepia else (1, 1)
    top, bottom = round(24*ky), round(150*ky)
    w = round(18*kx)
    ink = letters(t, w, bottom-top, fg, None, 1)
    guide = [(21, 326), (36, 325), (54, 326), (73, 330), (85, 328),
             (100, 318), (113, 314), (132, 315), (153, 310)]
    for y in range(top-1, bottom+1):
        for (a, x), (b, u) in zip(guide, guide[1:]):
            v = y/ky
            if a <= v <= b:
                cx = round(kx*(x+(v-a)*(u-x)/(b-a)))
                break
        half = round((12 if v < 33 else 14)*kx)
        shade = max(0, min(1, (v-48)/15, (79-v)/7))
        shade += max(0, min(1, (v-113)/11, (144-v)/12))
        bg = (255, 241, 236) if sepia else (255, 255, 252)
        for xx in range(cx-half, cx+half+1):
            ratio = 1 - .20*shade - .09*max(0, (xx-cx)/half)
            im.putpixel((xx, y), tuple(int(c*ratio) for c in bg))
        if top <= y < bottom:
            row = ink.crop((0, y-top, w, y-top+1))
            im.paste(row, (cx-w//2, y), row)


def magazine(im, lawson, hot):
    # The printed photo, title strip, article box and two columns are
    # independent quadrilaterals. Leave the shop and all body ruling in place.
    head = ((19, 176), (90, 136), (101, 151), (39, 210))
    ImageDraw.Draw(im).polygon(((19, 176), (90, 136), (101, 151), (46, 218), (36, 212)), WHITE)
    skew(im, head, 'Hot Now!' if hot else 'Top Stores!', '#f93339', WHITE)
    ImageDraw.Draw(im).polygon(((36, 207), (99, 152), (41, 214)), '#ef3838')
    skew(im, ((96, 272), (151, 253), (160, 269), (104, 289)), 'Our review', '#423126', '#db9b70')
    skew(im, ((202, 239), (211, 234), (235, 273), (224, 276)), 'REPORT', WHITE, '#953b28', turn=1)
    skew(im, ((270, 168), (282, 162), (320, 227), (306, 237)), 'SPECIAL', PAPER, '#b15454', turn=1)
    if not lawson:
        skew(im, ((103, 203), (131, 192), (135, 198), (106, 208)), 'Welcome!', WHITE, RED)
    else:
        skew(im, ((101, 207), (129, 197), (132, 201), (104, 212)), 'Your local stop', WHITE, BLUE)


def product(im, lawson, tilted=False):
    if tilted:
        card = Image.new('RGB', (172, 292), PAPER)
        label(card, (6, 22, 127, 124), 'JUST', RED)
        label(card, (9, 143, 126, 268), 'IN!', RED)
        label(card, (135, 14, 160, 280), 'Our exclusive', INK, turn=1)
        plane(im, card, ((279, 62), (346, 119), (229, 252), (164, 199)))
        # Only the text to the left of the slanted board remains visible.
        skew(im, ((178, 117), (204, 112), (204, 125), (178, 130)), 'NEW!', BLUE, WHITE)
        label(im, (177, 143, 193, 150), 'Here', INK, WHITE, 1)
        skew(im, ((181, 89), (239, 89), (229, 100), (181, 100)), 'Welcome!', WHITE, '#da3730')
        ImageDraw.Draw(im).polygon(((143,131), (158,117), (158,142), (144,142)), WHITE)
        for y in range(134,141,3):
            ImageDraw.Draw(im).line((146,y,156,y),'#aaa79f')
        return
    # Exactly the top 75 px of the foreground poster vary with the product.
    # Start below the last row of its picture, in the white margin.
    im.paste(PAPER, (15, 127, 99, 226))
    label(im, (17, 136, 79, 170), 'JUST', '#fa3738')
    label(im, (19, 173, 76, 216), 'IN!', '#fa3738')
    label(im, (83, 132, 96, 222), 'LAWSON only' if lawson else 'Our exclusive', INK, turn=1)
    if lawson:
        welcome(im, (172, 80, 256, 91), True)
    else:
        welcome(im, (181, 89, 248, 100))
    # Smaller signs on the window and door.
    y = 112 if lawson else 109
    im.paste(WHITE, (131, y, 158, y + 32))
    label(im, (132, y+2, 157, y+9), 'Notice', '#48403f')
    for t in range(y+13, y+30, 3):
        ImageDraw.Draw(im).line((134, t, 153 - (t%3), t), '#a49a90')
    skew(im, ((174, 128), (202, 123), (202, 136), (174, 141)), 'NEW!', BLUE, WHITE)
    label(im, (175, 149, 202, 157), 'In store', INK, WHITE, 1)


def sold_out(im, lawson):
    old = im.copy()
    label(im, (20, 132, 127, 182), 'SOLD', RED, WHITE, 3)
    label(im, (19, 182, 127, 214), 'OUT', RED, WHITE, 2)
    preserve(im, old, [[(122, 144), (127, 137), (145, 136), (147, 194),
                         (133, 183), (134, 166), (122, 160)]])
    if lawson:
        welcome(im, (225, 49, 315, 61), True)
    else:
        welcome(im, (233, 54, 307, 66))
    # The notice in the window is partly hidden by the clerks' caps.
    im.paste(WHITE, (236, 98, 305, 144))
    label(im, (239, 100, 300, 112), 'SOLD OUT', '#de4845')
    label(im, (250, 115, 299, 125), 'for today', '#de4845')
    label(im, (258, 129, 283, 138), 'Sorry!', '#de4845')
    preserve(im, old, [[(196, 106), (232, 108), (241, 113), (251, 136),
                         (257, 151), (226, 150)],
                        [(275, 149), (278, 139), (292, 129), (305, 121),
                         (338, 117), (331, 147)]])


def grand_open(im, front):
    if front:
        welcome(im, (108, 115, 204, 132))
        label(im, (25, 192, 58, 209), 'NOW', RED, '#ebe5e7', 2)
        label(im, (25, 209, 58, 249), 'OPEN', BLUE, '#ebe5e7', 4, turn=1)
        return
    old = im.copy()
    skew(im, ((98, 192), (117, 186), (119, 237), (98, 242)), 'OPEN!', BLUE, PAPER, turn=1)
    label(im, (177, 180, 209, 199), 'NOW', '#ab3239', '#d5c4c2', 2)
    label(im, (176, 199, 208, 235), 'OPEN', '#48447c', '#d5c4c2', 5, turn=1)
    preserve(im, old, [[(191, 243), (193, 232), (207, 216), (223, 206), (225, 247)]])


def shop(im, n):
    if n == 21:  # smoke and the water jet hide part of the greeting
        old = im.copy()
        label(im, (109, 147, 179, 159), 'Welcome!', '#feeee2', '#b6463a', 2)
        preserve(im, old, [[(129, 159), (152, 146), (187, 145), (180, 149),
                            (157, 154), (149, 160)]])
    elif n in (22, 23):
        label(im, (1, 148, 36, 202), 'CLOSED', INK, PAPER, 4, turn=1)
        skew(im, ((94, 173), (110, 166), (111, 192), (94, 199)), 'Closed', INK, PAPER, turn=1)
    elif n in (24, 25, 166):
        ribbon(im, n == 166)
    elif 26 <= n <= 37:
        magazine(im, (n-26) % 3 != 0, (n-26) % 3 == 1)
    elif n in (38, 39, 168):
        if n == 39:
            welcome(im, (111, 94, 244, 112), True)
        else:
            welcome(im, (125, 105, 231, 122))
    elif 47 <= n <= 121:
        product(im, 77 <= n <= 91)
    elif n == 122:
        # Interpolate across each stroke in the swirling blue background.
        px = im.load()
        for y in range(134, 231):
            runs = [x for x in range(163, 360) if px[x, y][0] > px[x, y][2]]
            for start in runs:
                if start - 1 in runs:
                    continue
                a, b = start - 1, start + 1
                while b in runs:
                    b += 1
                for x in range(a+1, b):
                    px[x, y] = tuple((p*(b-x)+q*(x-a))//(b-a)
                                     for p, q in zip(px[a, y], px[b, y]))
        skew(im, ((178, 163), (345, 139), (351, 201), (184, 223)), 'DUD!', '#db3332')
        label(im, (2, 114, 17, 144), 'Notice', '#5d564d', WHITE, 1, turn=1)
    elif n in (123, 167):
        grand_open(im, n == 167)
    elif 158 <= n <= 163:
        sold_out(im, n % 2 == 1)
    elif n == 169:
        product(im, False, True)
    elif n == 170:
        label(im, (161, 127, 247, 143), 'FIRE STATION', '#514936', '#c7bda0', 2)


def monopoly(im, lawson):
    # Restore the sunburst behind the original two characters and the thin
    # strip along the rooftop, then typeset the single word across both.
    original = im.copy()
    dr = ImageDraw.Draw(im)
    for y in range(3, 97):
        for a, b, src in ((58, 154, 165), (246, 327, 228)):
            if y < (78 if lawson else 76):
                dr.line((a, y, b, y), '#ffcc66')
                if a == 58:
                    dr.line((a, y, 79 + .44*y, y), '#ff6666')
                    dr.line((138 + .20*y, y, b, y), '#ff6666')
                else:
                    dr.line((a, y, 288 - .32*y, y), '#ff6666')
            else:
                dr.line((a, y, b, y), original.getpixel((src, y)))
    # The hat touches the left character.
    dr.polygon([(61, 105), (77, 91), (103, 82), (132, 82), (150, 97),
                (145, 103), (71, 105)], '#363e66', '#11132b')
    dr.polygon([(67, 101), (80, 92), (100, 85), (119, 85), (106, 96)], '#f2f6ff')
    dr.polygon([(108, 96), (123, 85), (138, 89), (131, 97), (119, 106)], '#96ace3')
    logo = Image.new('RGBA', (1710, 240))
    dr = ImageDraw.Draw(logo)
    font = ImageFont.truetype(FONT, 221)
    for thickness, edge in [(18, WHITE), (12, '#141018')]:
        dr.text((23, -11), 'MONOPOLY!', fill='#ff1515', font=font,
                stroke_width=thickness, stroke_fill=edge)
    logo = logo.crop(logo.getbbox()).resize((301, 71), Image.Resampling.LANCZOS)
    im.paste(logo, (42, 10), logo)
    if lawson:
        welcome(im, (153, 133, 237, 144), True)
    else:
        im.paste('#cd352c', (155, 163, 243, 177))
        label(im, (186, 164, 238, 175), 'Welcome!', WHITE)
        preserve(im, original, [[(155, 174), (157, 167), (164, 169), (172, 179),
                                 (182, 165), (187, 165), (182, 176), (195, 177),
                                 (193, 189), (155, 187)]])


def strike(im):
    old = im.copy()
    skew(im, ((136, -3), (192, -3), (199, 32), (148, 42)), 'PAY', '#ffe9e5', '#e27072')
    # Follow the fold in the middle of the banner. Its text runs off screen.
    dr = ImageDraw.Draw(im)
    dr.polygon([(0, 243), (57, 243), (98, 239), (149, 223), (182, 213),
                (210, 291), (0, 291)], '#efe9ec')
    dr.polygon([(175, 215), (223, 205), (252, 222), (290, 236),
                (384, 263), (384, 288), (178, 289)], '#e2dfe1')
    skew(im, ((2, 253), (159, 229), (166, 263), (6, 289)), 'FAIR PAY!', RED)
    skew(im, ((191, 222), (380, 266), (379, 292), (186, 251)), 'FAIR RULES!', RED)
    skew(im, ((91, 289), (226, 260), (232, 289), (95, 310)), 'THIS SPRING', '#504e56')
    preserve(im, old, [[(138, 225), (141, 200), (176, 189), (172, 211), (161, 217), (151, 220)],
                       [(218, 211), (226, 186), (263, 197), (265, 213), (248, 218),
                        (230, 213), (226, 207)], [(156, 55), (185, 28), (213, 32), (209, 72)]])


def broadcast(im, lawson):
    # Copy clean scan lines from the same part of the TV.
    for y in range(18, 57):
        end = 167
        for x in range(48, end):
            src = 177 if lawson or y < 35 or x >= 60 else 47
            im.putpixel((x, y), im.getpixel((src, y)))
    label(im, (49, 19, 165, 37), 'Top Stores', WHITE, stroke='#221623')
    label(im, (50, 38, 141, 55), 'LIVE!', WHITE, stroke='#221623')
    if lawson:
        welcome(im, (169, 95, 236, 106), True)
    else:
        welcome(im, (158, 108, 227, 118))


def future(im):
    old = im.copy()
    # The two hands and cuffs cross the face of the sign.
    bg = [(159, 153), (257, 169), (262, 201), (260, 226), (250, 247),
          (238, 250), (231, 255), (226, 260), (141, 237), (139, 197)]
    dr = ImageDraw.Draw(im)
    dr.polygon(bg, '#eeedeb')
    dr.polygon([(141, 213), (220, 183), *bg[1:-1]], '#d8d6d0')
    skew(im, ((197, 169), (257, 178), (258, 202), (194, 195)), 'CONVENI', '#464548')
    skew(im, ((171, 205), (229, 215), (224, 246), (160, 232)), 'SITE', '#464548')
    preserve(im, old, [
        [(129, 187), (141, 195), (155, 186), (158, 184), (157, 175), (154, 171),
         (157, 168), (165, 177), (172, 173), (180, 165), (186, 164), (186, 168),
         (179, 178), (191, 176), (194, 179), (192, 181), (182, 185), (191, 185),
         (193, 188), (190, 190), (181, 190), (181, 192), (188, 195), (189, 199),
         (179, 198), (169, 201), (169, 205), (158, 212), (155, 216), (128, 235)],
        [(229, 218), (232, 216), (231, 212), (236, 212), (235, 208), (238, 207),
         (246, 214), (251, 209), (253, 212), (251, 220), (265, 226), (266, 254),
         (250, 247), (249, 241), (242, 236), (243, 232), (241, 230), (235, 227),
         (230, 227), (229, 224), (233, 222)]
    ])


def parade(im):
    old = im.copy()
    # The ribbon bends twice. Clear the lettering within its borders.
    dr = ImageDraw.Draw(im)
    dr.polygon([(42, -1), (120, -1), (156, 17), (212, 50), (256, 77),
                (223, 112), (203, 96), (182, 95), (170, 91), (100, 67),
                (63, 56), (27, 52)], '#f4f1f2')
    dr.polygon([(211, 53), (252, 76), (303, 100), (340, 111), (384, 115),
                (384, 178), (289, 175), (255, 145), (209, 109)], '#dedadc')
    skew(im, ((66, 8), (213, 62), (198, 93), (52, 43)), 'GAIJANTS', '#484450')
    skew(im, ((223, 76), (327, 113), (309, 148), (216, 104)), 'WIN!!', '#4b4650')
    preserve(im, old, [
        [(169, 98), (177, 85), (188, 82), (197, 84), (204, 106), (211, 135), (192, 123)],
        [(248, 166), (257, 165), (266, 154), (295, 132), (314, 132), (325, 133), (338, 150),
         (369, 177), (371, 166), (382, 151), (384, 146), (384, 196), (253, 186)],
        [(49, 14), (62, 16), (66, 28), (54, 29)],
        [(182, 53), (198, 55), (201, 66), (188, 67)],
        [(283, 89), (310, 80), (305, 104), (290, 105)],
        [(227, 113), (244, 110), (240, 127), (226, 125)],
        [(307, 122), (322, 123), (326, 137), (311, 136)]
    ])


def guest_manager(im):
    # Clear the ink on the three folds without covering the microphone,
    # glove or the hem. The sash curves upward at the right-hand edge.
    draw = ImageDraw.Draw(im)
    draw.polygon([(160, 82), (176, 77), (176, 80), (163, 86), (161, 85)], '#fff29b')
    draw.polygon([(170, 106), (173, 104), (176, 110), (174, 115)], '#e6ca59')
    draw.polygon([(178, 116), (184, 109), (186, 105), (193, 111), (204, 116),
                  (211, 119), (221, 121), (232, 120), (234, 135), (231, 138),
                  (219, 139), (208, 137), (197, 132), (187, 126)], '#fff3aa')
    draw.polygon([(179, 117), (189, 112), (207, 120), (204, 135),
                  (194, 130), (186, 125)], '#fff8db')
    draw.polygon([(213, 121), (224, 121), (232, 120), (234, 135),
                  (231, 138), (218, 139), (210, 137)], '#f4e37f')
    draw.polygon([(231, 123), (234, 135), (230, 138), (222, 138)], '#dec761')
    skew(im, ((186, 108), (210, 120), (205, 133), (179, 118)), 'MAN', '#22180c')
    skew(im, ((211, 120), (232, 122), (233, 136), (209, 134)), 'AGER', '#22180c')


def news(im, n):
    if n in (171, 172):
        monopoly(im, n == 172)
    elif n == 173:
        strike(im)
    elif n in (176, 177):
        guest_manager(im)
    elif n in (178, 179):
        broadcast(im, n == 179)
    elif n in (182, 183):
        future(im)
    elif n in (184, 185, 186):
        if n == 184:
            welcome(im, (275, 41, 347, 53))
        elif n == 185:
            welcome(im, (271, 48, 346, 58), True)
        else:
            welcome(im, (154, 67, 231, 81))
        if n != 186:
            skew(im, ((204, 181), (225, 169), (225, 177), (205, 189)), 'POLICE', INK, '#d5d6d7')
    elif n in (187, 188):
        parade(im)
    elif n == 191:
        old = im.copy()
        skew(im, ((0, 94), (99, 121), (103, 160), (0, 138)), 'SPORTS DAY', '#474343', PAPER)
        preserve(im, old, [[(84, 115), (101, 108), (113, 133), (102, 143), (96, 140)]])


def games(im, cards):
    old = im.copy()
    # Preserve the original series logo on the posters, boxes and packs.
    for x in (0, 195 if not cards else 205):
        y = 16 if cards else 4
        label(im, (73+x, y, 153+x, y+7), 'Conveni management sim', '#56697b', '#f3f5f6')
        if cards:
            panel = Image.new('RGB', (26, 101), '#e1e6ec')
            label(panel, (4, 4, 23, 94), 'Card Edition!', '#244f74', turn=1)
            plane(im, panel, ((41+x, 15), (63+x, 15), (89+x, 113), (64+x, 112)))
            plane(im, card_title(), ((170+x, 10), (188+x, 9), (170+x, 107), (148+x, 106)))
    if cards:
        preserve(im, old, [
            [(72, 112), (66, 77), (79, 65), (102, 68), (123, 112), (119, 123)],
            [(318, 95), (353, 92), (384, 110), (384, 122), (325, 125)]])
    else:
        for x in (0, 195):
            label(im, (113+x, 44, 150+x, 48), 'Corner the Market!', '#465877', '#ececee')
        label(im, (270, 102, 300, 110), 'In stores', '#465877', '#eeedef', 1)


def card_title():
    panel = Image.new('RGB', (22, 101), '#d5dfe8')
    label(panel, (2, 5, 20, 96), 'The hit game', '#244f74', turn=1)
    return panel


def valentines(im):
    old = im.copy()
    for x in (65, 262):
        # Coloured bands follow the two lines on the original heart poster.
        label(im, (x+1, 6, x+98, 23), 'Give chocolate', '#bf2340', '#f4c7ce', 2)
        label(im, (x+1, 33, x+99, 51), 'from the heart', '#c5284e', '#fde1e5', 2)
        label(im, (x+1, 113, x+99, 130), 'With love', '#fcecdb', '#ab3348', 2)
    preserve(im, old, [
        [(54, 92), (98, 96), (109, 108), (109, 116), (105, 119), (97, 127), (76, 133), (55, 135)],
        [(131, 130), (145, 119), (160, 115), (178, 114), (177, 144), (130, 145)],
        [(316, 96), (367, 97), (367, 116), (326, 132), (317, 126)]
    ])


def season(im, n):
    if n in (192, 193, 196, 197):
        games(im, n >= 196)
    elif n in (194, 195):
        panel = Image.new('RGB', (76, 200), '#e2dfda')
        label(panel, (42, 5, 70, 195), 'Food & quake kits', '#881f20', turn=1)
        label(panel, (5, 11, 35, 189), 'Selling fast!', '#802225', turn=1)
        plane(im, panel, ((305, -9), (346, 11), (290, 119), (252, 100)))
    elif n in (198, 199):
        # Keep the crossed-out 40%, the new 70 and the hand-held sign.
        im.paste('#fffcf6', (157, 30, 206, 50))
        im.paste('#f8f7f6', (176, 43, 221, 60))
        label(im, (161, 31, 198, 44), 'CARD', '#4457ba')
        label(im, (173, 46, 217, 58), 'GAMES', '#4457ba')
        skew(im, ((215, 185), (258, 174), (253, 190), (219, 197)), 'CARDS', '#424447', '#eeeeef')
    elif n in (202, 203):
        valentines(im)
    elif n in (206, 207):
        skew(im, ((247, 14), (280, 4), (307, 97), (275, 106)), 'Back to school!', RED, PAPER, turn=1)
        skew(im, ((62, 48), (74, 44), (98, 91), (87, 97)), 'NOTES', '#437c64', '#a9dbba', turn=1)
    elif n in (208, 209):
        skew(im, ((209, 261), (247, 241), (257, 259), (217, 284)), 'Bento', '#d86539', '#efe3d7')
        skew(im, ((54, 257), (65, 252), (68, 258), (57, 263)), 'Bento', '#d9805d', PAPER)
    elif n == 216:
        panel = Image.new('RGB', (117, 52), PAPER)
        label(panel, (10, 6, 56, 41), 'BANK', INK)
        label(panel, (62, 4, 107, 24), 'NEW', RED)
        label(panel, (62, 27, 113, 48), 'LOANS', RED)
        plane(im, panel, ((144, 254), (218, 254), (232, 289), (130, 289)))
    elif n in (217, 218):
        old = im.copy()
        im.paste('#c4ddca', (35, 0, 153, 99))
        dr = ImageDraw.Draw(im)
        dr.ellipse((50, -17, 151, 57), '#ffe597')
        dr.ellipse((44, 34, 94, 72), '#95b6eb')
        skew(im, ((40, 19), (134, -2), (138, 18), (45, 43)), 'We are', '#ed5143')
        skew(im, ((43, 51), (142, 24), (150, 46), (49, 76)), 'listening!', '#ef443d')
        label(im, (43, 77, 146, 95), 'SURVEY', INK)
        preserve(im, old, [[(33, 79), (48, 86), (63, 97), (65, 106), (29, 107)]])
        skew(im, ((211, 191), (243, 182), (246, 188), (214, 198)), 'Survey', INK, PAPER)
    elif n == 220:
        label(im, (33, 75, 108, 83), 'Shop with ease!', '#284b89', '#edf0f7', 1)


def ending(im, k):
    if k in (1, 5, 13):
        x, y, r = {1: (132, 58, 6), 5: (32, 99, 8), 13: (81, 107, 6)}[k]
        ImageDraw.Draw(im).ellipse((x-r, y-r, x+r, y+r), '#e4bdbe')
        label(im, (x-r//2, y-r+1, x+r//2, y+r), '1', '#261415')
    elif k == 2:
        ribbon(im, sepia=True)
    elif k == 4:
        label(im, (23, 51, 73, 57), 'Shop with ease!', '#633f3e', '#edd0c7')
    elif k == 7:
        # This is a miniature capture of the original Japanese quad view.
        for x, title in ((0, 'Main'), (126, '#2')):
            label(im, (3+x, 87, 122+x, 99), f'LAWSON {title}  Open', '#e6c8c0', '#2d1718', 1)
        for x, number in ((0, 4), (126, 5)):
            label(im, (92+x, 107, 122+x, 118), f'#{number}', '#cb9c95', '#4a2927', 1)
        for x, title in ((0, 'Main'), (126, '#2')):
            label(im, (92+x, 0, 122+x, 7), title, '#cb9c95', '#4a2927', 1)


def curtain(im, y, h, parts, bg, fg=WHITE, outline=None):
    # Individual fabric panels have separate UVs and colour-keyed gaps.
    for x, end, text in parts:
        label(im, (x, y, end, y+h), text, fg, bg, 2, stroke=outline)


def fixture(im, m, k):
    if m in (7, 17):
        ending(im, k)
    elif m == 26:
        welcome(im, (17, 196, 111, 206), True)
    elif m == 38:
        # The small /日 sprite, next to the stars, denotes the daily rate.
        label(im, (48, 480, 69, 500), '/day', WHITE, im.getpixel((48, 480)), 1)
        # Advertising menu. Keep the newspaper's frame and shop photo,
        # and interpolate the gold shading under the airship lettering.
        label(im, (205, 71, 243, 81), 'CONVENI', '#fff800', '#083fae', 1)
        im.paste('#087fc2', (205, 81, 243, 104))
        skew(im, [(207, 87), (241, 82), (241, 96), (207, 101)], 'SALE!', WHITE, stroke='#0e2994')
        right = im.getpixel((244, 155))
        for y in range(151, 164):
            x0, x1 = (207, 231) if y == 151 else (206, 243)
            left = im.getpixel((x0 - 1, y))
            for x in range(x0, x1):
                im.putpixel((x, y), tuple((a*(244-x) + b*(x-205)) // 39
                                          for a, b in zip(left, right)))
        label(im, (204, 152, 241, 163), 'Conveni', '#742525', stroke=WHITE)
    elif k == 1:
        curtain(im, 69, 25, ((2, 23, 'OK'), (26, 51, 'ON'), (53, 78, 'OM'),
                               (80, 101, 'IY'), (103, 127, 'AKI')), '#aa062f', WHITE, '#101634')
    elif k == 10:
        label(im, (40, 65, 127, 87), 'TAIYAKI', '#dc283e', '#13294e', 2, stroke=WHITE)
    elif k == 11:
        label(im, (5, 69, 18, 91), 'Orig.', WHITE, '#0d0947', 1, turn=1)
        curtain(im, 69, 23, ((26, 50, 'TA'), (53, 76, 'KO'), (78, 102, 'YA'),
                              (104, 127, 'KI')), '#110340', RED, WHITE)
    elif k == 12:
        label(im, (1, 66, 127, 91), 'YAKISOBA', '#a3130b', '#edd178', 3, stroke='#231509')
    elif k == 13:
        curtain(im, 70, 25, ((0, 24, 'YA'), (25, 50, 'KI'), (51, 76, 'TO'),
                              (77, 102, 'RI')), '#eee8de', '#9e1613', '#180f18')
        label(im, (103, 70, 127, 95), 'Grill', PAPER, '#8e1314', 1, stroke=INK)
    elif k == 37:
        for x in (0, 32):
            label(im, (4+x, 46, 29+x, 60), 'BUNS', '#f4d7b9', '#8e1f12', 1)
    elif k in (40, 41):
        label(im, (86, 64, 128, 80), 'Crepes' if k == 40 else 'Donuts',
              PAPER, '#121550' if k == 40 else '#541d1d', 1)
    elif k in (42, 43):
        label(im, (98, 33, 127, 47), 'SALE!', WHITE, '#ca1032', 1)
        label(im, (98, 49, 127, 63), 'Deals!', WHITE, '#ca1032', 1)
    elif k == 50:
        label(im, (5, 33, 31, 41), 'Trash', '#d0e7fa', '#1b426c')
        label(im, (35, 33, 58, 41), 'Trash', '#d0e7fa', '#1b426c')
    elif k == 51:
        bg = im.getpixel((72, 0))
        im.paste(bg, (73, 0, 121, 128))
        label(im, (77, 4, 115, 37), 'NOW', '#00bcef', stroke=WHITE)
        label(im, (79, 48, 114, 81), 'OP', '#161622', stroke=WHITE)
        label(im, (79, 89, 114, 123), 'EN', '#161622', stroke=WHITE)
    elif k == 58:
        label(im, (3, 67, 13, 93), 'Berry', INK, '#eee4dd', 1, turn=1)
        label(im, (19, 67, 29, 93), 'Melon', INK, '#eee4dd', 1, turn=1)
        label(im, (97, 93, 127, 116), 'ICE', '#ae1521', PAPER, 2)


def hours(data, at):
    """Show 12 at the start of each AM/PM row in the hours editor.

    This screen indexes two columns of 24-pixel tiles, one each for open
    and closed. Compose the first number from the left of 10 and the 2 in
    the same column. Only the sprite changes. Slot 0 remains midnight.
    """
    t = c3tex.tim_parse(data, at)
    if (t['bpp'], t['w'], t['h'], t['img_len']) != (8, 512, 512, 512*512):
        raise ValueError('Unexpected store hours texture')
    for x in (464, 488):
        for y in range(224, 248):
            pos = t['img_off'] + 512*y + x
            ten = pos + 10*24*512
            two = pos + 2*24*512
            data[pos:pos + 10] = data[ten:ten + 10]
            data[pos + 10:pos + 22] = data[two + 6:two + 18]


ENDING = (1, 2, 4, 5, 7, 13)
TILES = {7: ENDING, 17: ENDING, 26: (3,),
         27: (1, 10, 11, 12, 13, 37, 40, 41, 42, 43, 50, 51, 58), 38: (8, 20)}
EVENTS = (*range(21, 40), *range(47, 124), *range(158, 164), *range(166, 174),
          176, 177, 178, 179, *range(182, 189), *range(191, 200), 202, 203, *range(206, 210),
          216, 217, 218, 220)

def event(im, n):
    if n <= 170:
        shop(im, n)
    elif n <= 191:
        news(im, n)
    else:
        season(im, n)


def edits():
    for m, ks in TILES.items():
        for k in ks:
            yield dict(pac='ALLDATA', member=m, tim=k, sign=True)
    for m in EVENTS:
        yield dict(pac='ONETEX', member=m, tim=0, sign=True)


def apply(data, base, edit):
    if edit['pac'] == 'ONETEX':
        repaint(data, base, event, edit['member'])
    elif (edit['member'], edit['tim']) == (38, 8):
        hours(data, base)
    else:
        repaint(data, base, fixture, edit['member'], edit['tim'])
