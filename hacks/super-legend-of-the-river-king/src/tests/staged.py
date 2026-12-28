"""Optional test branches. These write synthetic data to the core's private RAM.

Each starts with an in-memory snapshot captured during a controller-only test.
None of the changes below are used to complete the main route or deliver mail.
"""
import struct

import field_signs
import labels
from lzss import decompress, lo
from knt2lib import japanese, load_single, load_kanji, p2r
from name_entry import CELLS
from note_headings import title_pixels
from postcard import MODES
import text_rules
import user_edits as u


def put(core, p, value):
    core.ram[p:p+2] = value.to_bytes(2, 'little')


def shot(core, out, name):
    if out:
        core.screen().save(out / f'check-{name}.png')


# Read 8x16 text back from emulated pixels, including spaces. Use a non-ASCII
# sentinel for a damaged cell to distinguish it from a literal question mark.
FONT = {labels.pcf.glyph[i][3].convert('1').tobytes(): chr(i) for i in range(32, 127)}


def read_line(im, x, y, columns, dark=False):
    im = im.crop((x, y, x+8*columns, y+16)).convert('L')
    mono = im.point(lambda p: 255 if (p < 90 if dark else p > 180) else 0, mode='1')
    return ''.join(FONT.get(mono.crop((i, 0, i+8, 16)).tobytes(), '�')
                   for i in range(0, 8*columns, 8)).rstrip()


def entries(g, states, original):
    g.load(states['nameEntry'])
    g.play('4*B:3:7')
    clear = g.save()

    def name():
        return bytes(g.ram[0x86A:0x874]).split(b'\0')[0]

    for i, c in enumerate(CELLS):
        g.load(clear)
        row, x = divmod(i, 10)
        side = 'RIGHT' if x >= 8 else 'LEFT'
        g.play(f'{row+1}*DOWN:3:7 {abs(x-8)}*{side}:3:7 A:3:10')
        assert name() == c.encode() and g.read(0x874) == 2, (i, c, name())
    for sample in ['e044e022e044e022', '88888888', '34151e1f', 'e044e02245464647', '48494a4b4c4d4e4f']:
        g.load(clear)
        text = bytes.fromhex(sample)
        g.ram[0x86A:0x874] = text.ljust(10, b'\0')
        g.play('DOWN 4*A:4:13')
        assert name() == text and g.read(0x874) == 2
        g.play('9*B:4:13 9*A:4:13')
        assert name() == b'I'*8 and g.read(0x874) == 2

    def press(key):
        g.play(key + ':4:25')

    def move(x, y):
        for _ in range(24):
            i, j = g.read(0x12C30), g.read(0x12C32)
            if (i, j) == (x, y):
                return
            if j != y:
                press('DOWN' if j < y else 'UP')
            else:
                press('RIGHT' if i < x else 'LEFT')
        raise AssertionError(f'Could not select postcard key {(x, y)}')

    def card():
        return bytes(g.ram[0x12B90:0x12C30]).split(b'\0')[0]

    picture, _ = decompress(original, lo(0x20, 0xCDE8))
    assert len(picture) == 0x800
    for z, rows in enumerate(MODES):
        g.load(states['edit'])
        for _ in range(z):
            press('SELECT')
        assert g.read(0x12C3A) == z
        assert bytes(g.vram[:0x800]) == picture, f'Postcard illustration lost in mode {z}'
        for row, chars in enumerate(rows, 2):
            for x, ch in enumerate(chars):
                move(x, row)
                before = card()
                press('A')
                assert card() == before + ch.encode(), (z, row, x)
    g.load(states['edit'])
    move(0, 0)
    press('A')
    assert g.read(0x12C3A) == 1
    for j, letters in enumerate(['-0123456789', "?!,.'\"\b \xcc"]):
        for x, ch in enumerate(letters, 1-j):
            move(x, j)
            before = card()
            press('A')
            expected = before[:-1] if ch == '\b' else before + ch.encode('latin-1')
            assert card() == expected, (x, j, card())
    g.load(states['edit'])
    g.play('140*A:4:20 44')
    press('A')
    for x in (0, 1, 2, 3, 4, 5, 7, 8):
        move(x, 1)
        press('A')
        assert card() == b'A'*140
    assert g.read(0x12C38) == 1
    g.play('B:4:80')
    move(2, 0)
    press('A')
    assert card() == b'A'*140
    move(6, 1)
    press('A')
    assert card() == b'A'*139
    move(4, 1)
    press('A')
    assert card() == b'A'*139 + b"'"
    print('Name and postcard keyboards, mixed encodings and buffer limits OK', flush=True)


def legacy(core_path, original, rom, out):
    """Produce real Japanese SRAM in a separate session, without a pre-existing save."""
    from snes import Core
    from name_entry import LEGACY

    jp = Core(core_path, original)
    try:
        jp.play('540 START 210 A 45')
        empty = bytes(jp.sram)
        for i, value in enumerate(LEGACY[:4]):
            start = 0x1C + 0x4D0*i
            assert empty[start:start+10] == bytes.fromhex(value).ljust(10, b'\0')
        # Highlighting a different character stores the selection and
        # updates the SRAM checksum. Compare with the native game directly.
        buttons = ('', 'RIGHT', 'DOWN', 'DOWN RIGHT')
        selection = jp.save()
        selections = []
        for move in buttons:
            jp.load(selection)
            jp.play(move + ' A 75')
            selections.append(bytes(jp.sram))
        jp.load(selection)
        jp.play('A 75 A 100 302*A:12:3 2*B 35 DOWN:101:160 DOWN:27:125 3*A:4:103')
        saved = bytes(jp.sram)
        assert saved[0x10:0x13] == bytes([1, 8, 184])

        # Independent reference for the original catch presentation. Start
        # with empty SRAM and land a 23 cm trout at Stream with the pad alone.
        jp.restart()
        jp.play('540 START 210 A 45 A 75 A 100 302*A:12:3 2*B 35 DOWN:101:160 '
                'LEFT:42:18 B 161 A 82 B:30 272 B 74 B:62 24 B:58 8 B:45 285')
        assert jp.read(0x11E8) == 3 and jp.read(0x1EB1) == 23
        shot(jp, out, 'jp-trout')
        catch_swing(jp, original)
    finally:
        jp.close()

    g = Core(core_path, rom)
    try:
        g.sram[:] = empty
        g.play('540 START 210 A 45')
        assert bytes(g.sram) == empty
        sel = g.save()
        for i, move in enumerate(buttons):
            g.load(sel)
            g.play(move + ' A 75')
            assert bytes(g.ram[0x86A:0x874]).split(b'\0')[0] == u.EN_USER[i+6].encode()
            assert g.read(0x874) == 2 and bytes(g.sram) == selections[i]
        g.restart()
        g.sram[:] = saved
        g.play('540 START 210 A 45')
        shot(g, out, 'legacy-select')
        g.play('A 180 A 65 A 90')
        assert bytes(g.sram) == saved
        assert bytes(g.ram[0x86A:0x874]) == saved[0x1C:0x26]
        assert read_line(g.screen(), 32, 175, 23) == 'Taro started'
        shot(g, out, 'legacy-fishing')
    finally:
        g.close()
    print('Japanese save, four default names and native SRAM behavior OK', flush=True)


def route_notes(g, states, out):
    # The three entries made by normal fishing and their actual equipment.
    g.load(states['door'])
    g.play('A DOWN RIGHT A 60 3*UP LEFT 46 A 70')
    shot(g, out, 'records')
    page = g.save()
    for i, size, area, cursor in ((19, 57, 2, ''), (34, 2, 2, 'DOWN'), (55, 150, 6, '')):
        g.load(page)
        assert g.read(0xDC8+2*(i-1)) == size and g.read(0xC3C+2*(i-1)) == area
        g.play(f'{area-1}*DOWN A 101 {cursor}')
        shot(g, out, f'spot-{i}')
        g.play('A 85')
        assert g.read(0x11E8) == i
        shot(g, out, f'record-{i}')
    print('Real Fishing Note entries for the three route catches OK', flush=True)


def openings(g, out):
    # Fresh games with default names. Match every scrolling pair of lines
    # against the script, including the role-specific scene transitions.
    g.restart()
    g.play('540 START 210 A 45')
    selection = g.save()
    for character, (move, messages) in enumerate((
            ('', range(18, 28)), ('RIGHT', (31, 32, 37, 33)),
            ('DOWN', (44, 50, 51, 45, 46)), ('DOWN RIGHT', (38, 39, 40))), 1):
        g.load(selection)
        g.play(move + ' A 75')
        name = u.EN_USER[5+character]
        assert bytes(g.ram[0x86A:0x874]).split(b'\0')[0] == name.encode()
        for i in (17, *messages):
            lines = u.EN_USER[i].replace('{CD}', name).split('\n')
            for j in range(len(lines)-1):
                g.play('A 135')
                for _ in range(60):
                    im = g.screen()
                    actual = [read_line(im, 32, y, 23) for y in (175, 191)]
                    if actual == lines[j:j+2]:
                        break
                    g.advance(12)
                else:
                    raise AssertionError((name, i, j, actual, lines[j:j+2]))
                if i != 17 or character == 1:
                    shot(g, out, f'intro-{i}-{j}')
                g.advance(12)
        g.play('A 205')
        assert g.read(0x860) == character and g.read(0x834) == 2, (name, g.read(0x834))
    print('Four default names and all four opening scenes OK', flush=True)


def gifts(g, states, out):
    # Contact another member of the family ($0510) with a spare rod.
    # $00:C1D7 dispatches to $03:9844. The speaker order is not sequential.
    for character, line in enumerate((222, 223, 225, 224), 1):
        g.load(states['taro'])
        who = 4 if character == 2 else 2
        put(g, 0x510, who)
        put(g, 0x860, character)
        g.play('158 A 134 A 165 A 157')
        assert read_line(g.screen(), 32, 175, 23) == u.EN_USER[line]
        shot(g, out, f'gift-{line}')
        g.play('A 140')
        assert read_line(g.screen(), 32, 175, 23) == u.EN_USER[221]
        g.play('A 120 B 85 B 130')
        assert g.read(0x510) == 65535 and g.read(0xB08) == 2
        assert g.sram[0x170+0x4D0*(who//2)+2] == 1
        if character == 1:
            g.restart(keep_sram=True)
            g.play('540 START 210 A 45 RIGHT A 201')
            assert g.read(0x860) == 2 and g.read(0x834) == 2 and g.read(0xB0C) == 1
    print('All four gift lines and transfer of a rod across saves OK', flush=True)


def equipment(g, states, out):
    from gear_placeholders import SLOTS, rd

    def check(text, left, top):
        base, row, col, w, h, _, _ = next(s for s in SLOTS if s[5] == text)
        drawn = g.screen().crop((left, top, left+w*8, top+h*8)).convert('L').tobytes()
        expected = bytes(p == 15 for y in range(8*h) for x in range(w)
                         for p in rd(g.rom, base+(row+y//8)*0x200+(col+x)*32)[y%8])
        assert sum(expected) and bytes(p > 180 for p in drawn) == expected, text

    g.load(states['home'])
    for p in (0x874, 0x880, 0x882):
        put(g, p, 0)
    g.play('A UP A')
    for i, label in enumerate(('ROD', 'FLOAT', 'HOOK')):
        check(label, 32+16*i, 127)
    shot(g, out, 'float')
    g.play('SELECT A')
    check('SINKER', 48, 127)
    shot(g, out, 'casting')

    # The horizontal NONE is a tying choice in the fly shop. Reach it from
    # outside the house with controller input and pay for the other parts.
    g.load(states['out1'])
    g.play('RIGHT:45 12 RIGHT:7:25 UP:44 45 80 LEFT:8:20 UP:110:10 '
           'LEFT:22:65 UP:22:60 LEFT:10:22 UP:13:110 A 65 A 50 A 50')
    shot(g, out, 'body')
    g.play('A 55')
    shot(g, out, 'wing')
    g.play('10 A 24 DOWN 35 2*RIGHT 35')
    check('NONE', 96, 111)
    assert read_line(g.screen(), 32, 175, 23) == 'None'
    shot(g, out, 'tail')
    g.play('A 117 A 150')
    assert g.read(0x1D39) == 0 and g.read(0x1D3F) == 10
    shot(g, out, 'fly-price')
    g.play('A 142')
    assert g.read(0x866) == 90
    print('Empty tackle labels, optional fly tail and sale price OK', flush=True)


def mail(g, states, out):
    def address(region, x, y, who):
        district, town = u.EN_USER[region].split('\n')
        im = g.screen()
        for dx, dy, width, text in ((32, 0, 13, district), (0, 16, 16, town), (0, 32, len(who), who)):
            actual = read_line(im, x+dx, y+dy, width, True)
            assert actual == text, (region, text, actual)

    def read_card():
        return [read_line(g.screen(), 16, y*16, 28, True) for y in range(1, 6)]

    # Core.load() does not refresh the frontend's video buffer until the next frame.
    g.load(states['kread'])
    g.advance(1)
    address(290, 48, 32, 'Kyoko')
    address(290, 104, 112, 'FishTaro')
    mark = g.screen().crop((192, 16, 232, 56)).tobytes()
    g.play('A 180')
    assert read_card() == ['A'*28]*5

    g.load(states['taro'])
    g.play('A DOWN RIGHT A 25 3*DOWN')
    item = g.save()
    for i in range(1, 7):
        g.load(item)
        put(g, 0x85A, i+6)
        g.sram[0x4E0] = 7-i  # sibling's location in this private copy of the save
        g.play('A 165 A 160 A 353')
        address(296-i, 48, 32, 'Kyoko')
        address(289+i, 104, 112, 'FishTaro')
        shot(g, out, f'address-{i}')

    # Stage the four delivery conditions just after choosing a save slot.
    g.load(states['taro'])
    g.restart(keep_sram=True)
    g.play('540 START 210 A 45 LEFT A:2')
    selection = g.save()
    events = [(0xC18, 4, 527, 290, 'Yoshihei'), (0xC18, 16, 528, 529, u.EN_USER[530]),
              (0xC30, 255, 531, 532, u.EN_USER[533]), (0xC32, 255, 534, 535, u.EN_USER[536])]
    for addr, value, msg, place, sender in events:
        g.load(selection)
        put(g, addr, value)
        g.advance(163)
        address(place, 104, 112, sender)
        assert g.screen().crop((192, 16, 232, 56)).tobytes() == mark
        shot(g, out, f'from-{msg}')
        g.play('A 183')
        assert read_card() == u.EN_USER[msg].split('\n'), msg
        shot(g, out, f'letter-{msg}')
    print('Delivered mail, six addresses and four event postcards OK', flush=True)


def cave(g, states, out):
    # After leaving the Fishing Note, the original routine skipped the
    # location transfer and left the Japanese Mountain Lake label.
    g.load(states['lastCave'])
    for action, area, text, key in (
            ('A 50', 13, 'Cave', 'enter'),
            ('A 48 3*UP LEFT 76 A 160 B 200 A 66', 13, 'Cave', 'again'),
            ('B 42 UP:160:148 A 70', 6, 'Coast', 'leave')):
        g.play(action)
        assert g.read(0x85A) == area
        screen = g.screen()
        border = screen.getpixel((26, 7))
        assert min(border) > 220 and all(screen.getpixel((x, 7)) == border for x in range(26, 118)), key
        pixels = screen.crop((48, 8, 96, 23)).convert('L').tobytes()
        expected = labels.render(text, 48)[1:]
        assert bytes(p > 180 for p in pixels) == bytes(v == 3 for row in expected for v in row)
        shot(g, out, 'cave-' + key)
    print('Cave before and after the Fishing Note, and exit to Coast OK', flush=True)


def notebook(g, states, original, names, out):
    single, kanji = load_single(), load_kanji()
    g.load(states['home'])
    g.play('A DOWN RIGHT A 30')
    items = g.save()
    for i in range(66):
        g.load(items)
        # Force the trophy stamp, using the same tackle as the route salmon.
        for p, value in zip(range(0xC3C, 0x1164, 0x84), (1, 16, 56, 250, 2, 0, 2, 4, 6, 1)):
            put(g, p+2*i, value)
        g.play('A 60 A 60 A 60')
        assert g.read(0x11E8) == i+1
        im = g.screen()
        shot(g, out, f'note-{i+1}')
        pixels = im.crop((64, 8, 192, 24)).convert('L').tobytes()
        columns = title_pixels(names[i+1])
        assert bytes(value < 90 for value in pixels) == bytes(
            (x >> y) & 1 for y in range(16) for x in columns), names[i+1]
        lines = [read_line(im, 8, 128+16*j, 30, dark=True) for j in range(5)]
        assert lines[0].startswith('Info') and lines[4].startswith('Uses'), (i, lines)
        assert ' '.join((' '.join(lines[:4])[6:]).split()) == u.FD_USER[i], (i, lines)
        p = struct.unpack_from('<H', original, 0x28018+23*i+21)[0]
        assert lines[4][6:].strip() == u.Z_USER[japanese(original, p2r(p), single, kanji)], (i, lines)

    total, seen = 0, set()
    for area in range(1, 7):
        roster = struct.unpack_from('<256H', original, 0x64800+(area-1)*512)
        ids = sorted(i for i in set(roster) if 0 < i <= 66)
        g.load(items)
        for j, i in enumerate(ids):
            # Three adjacent columns, plus the last cell of an incomplete row.
            x = 23 if j == len(ids)-1 and not j % 3 else 2+10*(j % 3)
            y = 4+2*(j//3)
            for p, value in ((0xC3C, area), (0xCC0, x*8), (0xD44, y*8), (0xDC8, 33), (0xE4C, 2)):
                put(g, p+2*(i-1), value)
        g.play(f'A 70 {area-1}*DOWN A 126')
        assert g.read(0x12A8A) == area
        shot(g, out, f'map-{area}')
        snapshot = g.save()
        for j, i in enumerate(ids):
            g.load(snapshot)
            last = j == len(ids)-1 and not j % 3
            x = 21 if last else 1+10*(j % 3)
            pos = g.read(0x12A9A + j*2)
            assert pos == 0x1000+(4+2*(j//3))*32+x, (area, i, pos)
            tag = u.MAP_SHORT_USER.get(names[i], names[i])
            expect = tuple(0x2884+g.rom[0x1C4F80+ord(c)] for c in tag)
            assert struct.unpack_from(f'<{len(tag)}H', g.vram, 2*pos+2) == expect, (area, i, tag)
            g.play(f'{j//3}*DOWN {0 if last else j%3}*RIGHT')
            assert g.read(0x16C4) == j
            g.play('A 92')
            assert g.read(0x11E8) == i
            seen.add(i)
            total += 1
    assert len(seen) == 66 and total == 97
    print('66 Fishing Note pages and 97 regional map selections OK', flush=True)


def land(g, states, number, slot, length, character=1, flags=0):
    # Branch before setting the hook. Supply the species and size, then bypass
    # the fight by staging the reel at the last movement. Let the game draw it.
    g.load(states['coastBite'])
    put(g, 0x101CE + g.read(0x1018C), 2*slot)
    put(g, 0x11E8, number)
    put(g, 0x11E8A + 2*slot, length)
    put(g, 0x860, character)
    put(g, 0xC18, flags)
    g.play('B 75')
    assert g.read(0x11E8) == number and g.read(0x1EB1) == length
    for p, value in ((0x1EB9, 65535), (0x1EDB, 0), (0x1EC1, 1), (0x1EA3, 65535)):
        put(g, p, value)
    g.advance(278)


def catch_swing(g, original):
    """The line crosses the top border of the transparent window as the fish swings."""
    layout, _ = decompress(original, lo(0x21, 0xD97D))
    assert bytes(g.vram[0x2000:0x2800]) == layout
    positions = set()
    for _ in range(65):
        screen = g.screen()
        line = [x for x in range(26, 230) if screen.getpixel((x, 16)) != (255, 255, 255)]
        assert len(line) == 1, line
        x = line[0]
        assert screen.getpixel((x, 16)) == (65, 64, 65)
        assert screen.getpixel((30, 17)) == (98, 190, 255)
        positions.add(x)
        g.advance(1)
    assert len(positions) > 1


def catch_line(g, row):
    """Read the actual BG3 glyphs before the swinging line covers some of the ink."""
    data = bytes(g.vram)
    text = []
    for col in range(4, 27):
        plane = b''
        for y in (row, row+1):
            tile = struct.unpack_from('<H', data, 0x2000 + 64*y + 2*col)[0] & 0x3FF
            addr = 0x2000 + 16*tile
            plane += data[addr+1:addr+16:2]
        text.append(FONT.get(plane, '�'))
    return ''.join(text).rstrip()


def catches(g, states, original, names, out):
    all_slots = struct.unpack_from('<1536H', original, 0x64800)
    for i, name in names.items():
        slot = all_slots.index(i)
        size = original[0x28018+(i-1)*23+1]
        land(g, states, i, slot, size, 2 if slot == 1280 else 1)
        assert catch_line(g, 5).rstrip('!') == name, (i, name, catch_line(g, 5))
        shot(g, out, f'catch-{i}')
        if i in (19, 34, 55):
            catch_swing(g, original)
        else:
            g.advance(65)
        if i <= 66:
            g.play('A 83')
            assert catch_line(g, 3).rstrip('!') == name, i
            assert catch_line(g, 5).startswith('Length: '), i
            shot(g, out, f'size-{i}')
    print('Native swing, 72 catch windows at maximum size and 66 length screens OK', flush=True)


def signs(g, states, out):
    # Five banners are in view on the recorded route. Coast's different
    # pennant is across the bay, so set the arrival coordinates for that one.
    for area, (key, x, y) in enumerate((
            ('out1', 160, 55), ('dock1', 232, 119), ('c11', 168, 71),
            ('lakeInn', 96, 39), ('pDock', 168, 135), ('lastCave', 16, 79))):
        g.load(states[key])
        if area == 5:
            g.advance(161, 'UP')
            assert g.read(0x85A) == 6 and g.read(0x834) == 1
            put(g, 0x85C, 5)
            put(g, 0x85E, 49)
            g.advance(153)
        else:
            # Restoring the CPU and PPU does not restore the frontend's last frame.
            g.advance(1)
        assert g.read(0x85A) == area+1
        addr, bank = struct.unpack_from('<HH', g.rom, field_signs.TABLE[area])
        data, _ = decompress(g.rom, lo(bank, addr))
        assert bytes(g.vram[0x4400:0xAC00]) == data, key
        if area < 5:
            ids, _, ink, _ = field_signs.DANGO[area]
            image = field_signs.pixels(data, ids)
        else:
            ink = 13
            image = field_signs.pixels(data, field_signs.COAST, 1)
        # Use the actual screen colour at the centre of the top dumpling
        # or a red stroke of the original Coast flag. Check the full silhouette.
        screen = g.screen()
        color = screen.getpixel((x+8, y+6) if area < 5 else (x+3, y+8))
        assert color[0] >= 180 and (color[1] >= 180 if area < 5 else color[1] < 50)
        for dy, row in enumerate(image):
            for dx, value in enumerate(row):
                if value:
                    assert (screen.getpixel((x+dx, y+dy)) == color) == (value == ink), (key, dx, dy)
        shot(g, out, f'sign-{area+1}')
    print('All six field tilesets match VRAM. Five dango banners and Coast flag visible', flush=True)


def meals(g, states, out):
    # The longest food name and fish name appear in different messages.
    # The latter uses the last available cell on both rows.
    g.load(states['home'])
    put(g, 0x862, 13)
    g.ram[0xB3A:0xB5A] = bytes(32)
    put(g, 0xB3A, 6)
    put(g, 0xB7A, 34)
    put(g, 0xBB6, 2)
    g.play('A RIGHT A 62')
    menu = g.save()
    for key, buttons, item, index in (
            ('bento', 'A', '日の丸弁当', 145), ('grill', 'DOWN A', 'ハリヨ', 150)):
        g.load(menu)
        g.play(buttons + ' 145')
        lines = [read_line(g.screen(), 32, y, 23) for y in (175, 191)]
        expected = text_rules.TOKEN.sub(u.Z_USER[item], u.EN_USER[index])
        assert '\n'.join(lines) == expected, lines
        shot(g, out, key)
    print('Longest food and grilled fish names fit both lines OK', flush=True)


def sales(g, states, names, out):
    g.load(states['door'])
    g.play('RIGHT:44:18 DOWN:47:12 RIGHT:25:15 UP:10:230 UP:12:167')
    counter = g.save()
    for i, name in names.items():
        g.load(counter)
        put(g, 0x11E66, i)
        put(g, 0x11E72, 421)
        g.play('UP:110:81')
        assert read_line(g.screen(), 32, 143, 13) == u.FISHERY_SHORT_USER.get(name, name), name
        shot(g, out, f'price-{i}')

    # Same two catches with a different featured fish. Stream pays 20 yen
    # for each 11–20 cm fish, or the displayed special price for a match.
    for featured, offer in ((56, 40), (27, 120)):
        g.load(counter)
        funds = g.read(0x866)
        for addr, value in ((0xB7A, 14), (0xBB6, 18), (0xB7C, 27), (0xBB8, 11),
                            (0x11E66, featured), (0x11E72, 100)):
            put(g, addr, value)
        g.play('UP:110:81 A 132 A 152 A 138')
        # Numbers use the game's own digit tiles. Check the offer register
        # and the surrounding English before accepting or declining it.
        assert g.read(0x1A7B) == offer
        line = read_line(g.screen(), 32, 175, 23)
        assert line.startswith("I'll pay ") and line.endswith(" yen.")
        prompt = g.save()
        g.play('DOWN A 154')
        assert g.read(0x866) == funds and g.read(0xB7C) == 27 and g.read(0x11E72) == 100
        g.load(prompt)
        g.play('A 154')
        assert g.read(0x866) == funds + offer and g.read(0x11E72) == 50
        assert not any(g.ram[0xB7A:0xBF2])
    print('Regular and featured fish prices, sale proceeds and cancellation OK', flush=True)

    ids = list(names)
    for i in range(0, len(ids), 2):
        g.load(states['home'])
        for j, number in enumerate(ids[i:i+2]):
            put(g, 0xB7A+2*j, number)
            put(g, 0xBB6+2*j, 111)
        g.play('A RIGHT UP A 60')
        shot(g, out, f'creel-{i//2+1}')
        for j, number in enumerate(ids[i:i+2]):
            name = names[number]
            expected = u.FISHERY_SHORT_USER[name] if len(name) > 16 else name
            assert read_line(g.screen(), 40, 159+16*j, 16) == expected, expected
    print('72 price names and 72 creel names OK', flush=True)


def contests(g, states, out):
    g.load(states['lakeInn'])
    g.play('LEFT:74:15 UP:10:15 LEFT:26:15')
    board = g.save()
    for area in range(1, 7):
        for scores in ((0, 0, 0, 0), (998, 0, 0, 0), (1, 2, 3, 4)):
            g.load(board)
            put(g, 0x85A, area)
            for i, score in enumerate(scores):
                put(g, 0x11DBA + 18*(area-1) + 10 + 2*i, score)
            g.play('UP:12:225')
            im = g.screen()
            cols = title_pixels(u.EN_USER[281+area], 176)
            pixels = im.crop((40, 56, 216, 72)).convert('L').tobytes()
            assert bytes(v > 180 for v in pixels) == bytes((x >> y) & 1 for y in range(16) for x in cols)
            assert read_line(im, 40, 72, 22) == 'Rank Name        Best'
            people = [read_line(im, 80, 88+j*16, 11) for j in range(6)]
            npcs = {u.EN_USER[497+5*(area-1)+i] for i in range(5)}
            if scores[0] == 0:
                assert set(people[:5]) == npcs and people[5] == ''
            elif scores[0] == 998:
                assert people[0] == 'FishTaro' and set(people[1:]) == npcs
            else:
                assert people[-1] == 'FishTaro' and set(people[:5]) <= npcs | {'Kyoko', 'Yuzo', 'Noriko'}
            # No trailing 'nk' after the place digit, even in the last row.
            for row in range(6):
                assert not read_line(im, 64, 88+row*16, 2)
            shot(g, out, f'board-{area}-{scores[0]}')

    g.load(board)
    g.play('LEFT:10:20')
    judge = g.save()
    lengths = [32, 39, 25, 19, 47, 31, 44, 29, 34]
    for n, yen, after in ((1, 1000, 850), (3, 0, 0), (6, 17, 1000), (9, 300, 1150)):
        g.load(judge)
        put(g, 0x866, yen)
        g.ram[0xB7A:0xBF2] = [0] * 120
        for i, cm in enumerate(lengths[:n]):
            put(g, 0xB7A+2*i, 37)  # White Crucian Carp
            put(g, 0xBB6+2*i, cm)
        g.play('UP:11:187')
        for _ in range(90):
            g.play('A:6:24')
            if g.read(0x510) == 65535:
                break
        ranked = sorted(lengths[:n], reverse=True)
        assert g.read(0x11DFA) == sum(ranked[:5]) and g.read(0x866) == after, n
        assert [g.read(0xBB6+2*i) for i in range(n)] == ranked[5:] + [0]*min(n, 5)
    print('18 record boards and rankings verified. Four contest scores, fees and released fish OK', flush=True)


def targets(g, states, out):
    # Two quests accept a release. The other two and the giant eel require
    # keeping the fish. Each starts at the same bite, without an inventory.
    for character, number, slot, length, steps, initial in (
            (1, 55, 1280, 150, 9, 0), (2, 57, 1024, 10, 9, 0),
            (3, 38, 768, 100, 5, 0), (4, 13, 1025, 115, 5, 0),
            (1, 59, 1281, 220, 7, 7)):
        land(g, states, number, slot, length, character, initial)
        g.play(f'{steps}*A:4:127')
        shot(g, out, f'target-{number}')
        choice = g.save()
        g.play('A:240:80')
        assert g.read(0xC18) == (15 if initial else 1) and g.read(0xB7A) == number
        g.load(choice)
        g.play('DOWN:52:218 A 154 A 140 A 134')
        assert g.read(0xC18) == (1 if number in (55, 57) else initial) and g.read(0xB7A) == 0
    print('Keep and release for the four quest fish and the giant eel OK', flush=True)


def doctor(g, states, out):
    g.load(states['door'])
    for addr, value in ((0x862, 100), (0xC18, 15), (0xB7A, 59), (0xBB6, 220)):
        put(g, addr, value)
    g.play('RIGHT:44:18 DOWN:93:28 LEFT:10:15 DOWN:26:15 RIGHT:26:15 UP:12:240 180')
    assert g.read(0x834) == 13 and g.read(0xB7A) == 0
    shot(g, out, 'doctor')
    g.play('A 189 A 190 A 185 355 A 190 A 190 A 210 A 270 A 223 A 302 A 188')
    g.play('350 A 163 A 165 A 169 A 240')
    assert read_line(g.screen(), 96, 191, 8) == 'The End'
    shot(g, out, 'the-end')
    g.play('A 187')
    assert g.read(0xC18) == 31 and g.read(0x834) == 2
    print('Giant eel delivery, final message and return to play OK', flush=True)


def homecomings(g, states, out):
    for character in range(1, 5):
        g.load(states['door'])
        put(g, 0x860, character)
        g.ram[0x86A:0x874] = u.EN_USER[5+character].encode().ljust(10, b'\0')
        g.play('UP:11:135 80')
        assert g.read(0x834) == 12 and g.read(0xC18) == 1
        for i in range(25):
            shot(g, out, f'ending-{character}-{i}')
            g.play('A 143')
            if g.read(0xC18) & 2:
                break
        assert g.read(0xC18) == 3 and g.read(0x834) == 2
    print('All four staged family homecomings return control OK', flush=True)


def exercise(g, states, original, out):
    print('Staged branches from the completed routes', flush=True)
    _, locations, _, fish = text_rules.sources(original)
    names = {i: u.Z_USER[locations[p][1]] for i, p in enumerate(fish, 1) if p in locations}
    assert len(names) == 72
    signs(g, states, out)
    meals(g, states, out)
    route_notes(g, states, out)
    openings(g, out)
    entries(g, states, original)
    mail(g, states, out)
    equipment(g, states, out)
    gifts(g, states, out)
    cave(g, states, out)
    notebook(g, states, original, names, out)
    catches(g, states, original, names, out)
    sales(g, states, names, out)
    contests(g, states, out)
    targets(g, states, out)
    homecomings(g, states, out)
    doctor(g, states, out)
