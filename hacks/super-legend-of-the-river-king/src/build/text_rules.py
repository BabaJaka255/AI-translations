"""Shared, cartridge-aware limits for the builder, editor and release tests."""
from collections import Counter, defaultdict
import json
import pickle
import re
import struct

import content_page
import postcard_regions
import knt2lib as k
import paths as P

SPECIAL = {3, 10, 11, 13, 14, 15, 16, 136, 137, 138, 139, 140, 141, 142, 144}
POSTCARD = {527, 528, 531, 534}
PLAYERS = {6, 7, 8, 9}
LEADERS = set(range(497, 527))
BOARDS = set(range(282, 288))
SENDERS = {530, 533, 536}
WIDE = {289: 32, 297: 32, 53: 48, **dict.fromkeys(POSTCARD, 28)}
FIXED = {4: 4, 5: 14, 12: 22, 52: 16, 53: 48, 281: 12, 297: 28, 299: 3}
# $82:871E. D0 uses $1240 to select IDs 105..109 in the dialogue table.
INSERTS = {
    'CE': 'bait', 'CF': 'lure', 'D1': 'hook', 'D2': 'float', 'D3': 'rod',
    'D5': 'food', 'D6': 'item', 'D8': 'fish', 'D9': 'animal',
}
CODES = {
    'CD': 'player name (up to 8 letters)', 'CE': 'bait name', 'CF': 'lure name',
    'D0': 'fly category', 'D1': 'hook name', 'D2': 'float or sinker name',
    'D3': 'rod name', 'D4': 'second number', 'D5': 'food name', 'D6': 'item or boat',
    'D7': 'compass direction', 'D8': 'fish name', 'D9': 'creature name', 'DA': 'number',
}
TOKEN = re.compile(r'\{([A-F0-9]{2})\}')
# Include room for trailing punctuation in the normal 23-cell text box.
ZONE_LIMIT = {'fish':22, 'use':23, 'bait':20, 'hook':22, 'float':22, 'lure':16,
              'rod':22, 'fly':16, 'food':16, 'item':17, 'animal':16}


def limit(i):
    if i in PLAYERS:
        return 8
    if i in LEADERS:
        return 11
    if i in BOARDS:
        return 30  # also measure the rendered width
    if i in postcard_regions.IDS or i in SENDERS:
        return 16
    return WIDE.get(i, 23)


def dialogue(i, text):
    # The first line is now part of the address tilemap.
    return postcard_regions.parts(text)[1] if i in postcard_regions.IDS else text


def wrap_note(text):
    """The first line shares six cells with the Info label. Never split a word."""
    lines = []
    current = ''
    for word in text.split():
        width = 27 if lines else 22
        candidate = (current + ' ' + word).lstrip()
        if len(candidate) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    if not lines[0] or max(map(len, lines)) > 27 or len(lines) > 4:
        raise ValueError(f'Fishing Note cannot fit the 22/27/27/27 cells: {text!r}')
    return '\n'.join(lines)


def use_address(rom, index):
    """Pointer to the Fishing Note's Uses phrase in the 23-byte species record."""
    return k.p2r(struct.unpack_from('<H', rom, 0x28018 + 23*index + 21)[0])


def sources(rom):
    """Read each original address once. Keep fish names, descriptions and uses distinct."""
    with open(P.b('script.json'), encoding='utf-8') as f:
        script = {x['id']: x for x in json.load(f)}
    ptrs, addresses, ends = k.strings(rom)
    single, kanji = k.load_single(), k.load_kanji()
    if len(script) != 526 or set(addresses) != {int(t['rom'], 16) for t in script.values()}:
        raise ValueError('Incomplete dialogue location table')
    for i, item in script.items():
        a = addresses[i]
        if (int(item['rom'], 16) != a or item['snes'] != f'05:{ptrs[i]:04X}'
                or rom[a:ends[a]].hex() != item['raw']
                or k.decode(rom, a, ends[a], single, kanji) != item['jp']):
            raise ValueError(f'Source mismatch at dialogue ID {i}')

    def ptr(i, field):
        return k.p2r(struct.unpack_from('<H', rom, 0x28018 + 23*i + field)[0])

    fish = [ptr(i, 17) for i in range(73)]
    desc = [ptr(i, 19) for i in range(66)]
    with open(P.data('zones.pkl'), 'rb') as f:
        zones = pickle.load(f)
    zones['bait'].append((0x29FE7, 0x29FEA))
    zones['lure'].extend((0x2A5EC+8*i, 0x2A5F3+8*i) for i in range(13))
    names = {}
    for kind, pairs in zones.items():
        for a, end in pairs:
            if end != k.string_end(rom, a):
                raise ValueError(f'Bad Japanese text boundary at {a:#x}')
            if a in desc:
                continue
            jp = k.decode(rom, a, end, single, kanji)
            if jp.strip():
                group = 'use' if kind == 'fish' and a not in fish else kind
                names[a] = (group, jp)
    if (len(names) != 426 or len(set(desc)) != 66 or
            set(fish) - set(names) != {fish[66]} or len(set(fish)) != 73):
        raise ValueError('Name or Fishing Note location count changed')
    uses = {use_address(rom, i) for i in range(73)}
    if len(uses) != 73 or uses != {p for p, (kind, _) in names.items() if kind == 'use'}:
        raise ValueError('Fishing Note use table is out of sync')
    return script, names, desc, fish


def widths(en, labels, names):
    """Maximum live length at each substitution, taken from the current translation."""
    result = {'CD':8, 'D4':6, 'DA':6, 'D0':max(len(en[i]) for i in range(105, 110)),
              'D7':max(len(en[i]) for i in range(174, 178))}
    for tag, kind in INSERTS.items():
        result[tag] = max(len(labels[jp]) for g, jp in names.values() if g == kind)
    return result


def line_sizes(i, sizes):
    # $83:BFDE..BFF5 rolls (RNG & 3) + 1 and caps the result by
    # the remaining space. This is a single digit even at capacity.
    return dict(sizes, DA=1) if i in (159, 160) else sizes


def columns(line, sizes):
    return len(TOKEN.sub(lambda m: '#' * sizes[m[1]], line))


def validate(data, en, labels, notes, fishery, short):
    """Validate the entire prospective script before any output or workbook import."""
    from map_labels import CHARS
    from note_headings import title_pixels
    script, names, desc, fish = data
    errors = []

    def exact(what, actual, expected):
        missing = expected - set(actual)
        extra = set(actual) - expected
        if missing or extra:
            errors.append(f'{what} keys differ. Missing {sorted(missing)!r}, extra {sorted(extra)!r}')

    exact('Dialogue', en, set(script) - SPECIAL)
    exact('Names', labels, {j for g,j in names.values()})
    exact('Notes', notes, set(range(len(desc))))
    if errors:
        raise ValueError('\n'.join(errors))

    def plain(where, t, multi=False):
        if not isinstance(t, str) or not t.strip():
            errors.append(f'{where} is empty')
            return
        body = TOKEN.sub('', t) if multi else t
        if any(ch in '{}' or not 32 <= ord(ch) <= 126
               for ch in body if not (multi and ch == '\n')):
            errors.append(f'{where} has an unsupported character or code: {t!r}')

    for g, j in set(names.values()):
        text = labels[j]
        plain(j, text)
        if len(text) > ZONE_LIMIT[g]:
            errors.append(f'{g} {j} exceeds {ZONE_LIMIT[g]} letters: {text!r}')
    for i, t in notes.items():
        plain(f'Note {i}', t)
        try:
            wrap_note(t)
        except ValueError as exc:
            errors.append(str(exc))
    postcard_regions.letters(en)
    sizes = widths(en, labels, names)
    for i, t in en.items():
        plain(f'Dialogue {i}', t, True)
        need = Counter(TOKEN.findall(script[i]['jp']))
        have = Counter(TOKEN.findall(t))
        # English speaker labels name the player in the brother's opening.
        if i in {20, 22, 24, 25, 26}:
            need['CD'] += 1
        if have != need or not set(have) <= set(CODES):
            errors.append(f'Dialogue {i} has incorrect inserts {dict(have)}, expected {dict(need)}')
            continue
        if i in FIXED and (len(t) != FIXED[i] or '\n' in t):
            errors.append(f'Fixed layout {i} must contain {FIXED[i]} cells on one line')
        if i == 53 and t != content_page.TEXT:
            errors.append('ID 53 must match content_page.PARTS and its tilemap')
        if i in PLAYERS | LEADERS | BOARDS | SENDERS and '\n' in t:
            errors.append(f'Name or heading {i} cannot contain a newline')
        elif i in BOARDS:
            title_pixels(t, 176)
        if i in POSTCARD and (t.count('\n') >= 5 or len(t) + 2 > 160):
            errors.append(f'Postcard {i} exceeds five lines or the 160-byte buffer')
        for line in t.split('\n'):
            n = columns(line, line_sizes(i, sizes))
            if n > limit(i):
                errors.append(f'Dialogue {i} needs {n}/{limit(i)} cells: {line!r}')
    full = [labels[names[p][1]] for p in fish if p in names]
    if len(set(full)) != 72:
        errors.append('Two catch names are identical')
    for name in full:
        title_pixels(name)
    for key, table, cap in [('Map',short,9), ('Fishery',fishery,13)]:
        exact(key, table, {name for name in full if len(name) > cap})
        displayed = defaultdict(list)
        for name in full:
            text = table.get(name, name)
            plain(key + ' ' + name, text)
            if len(text) > cap or (key == 'Map' and set(text) - set(CHARS + '-')):
                errors.append(f'{key} cannot display {name}: {text!r}')
            displayed[text.casefold()].append(name)
        for hits in displayed.values():
            if len(hits) > 1:
                errors.append(f'Ambiguous {key} labels for {hits}')
    # All three representations are visible in the game. A spelling change
    # must also be made on the contents page and in the area label graphics.
    from labels import LABELS
    for i, (text, _, _) in enumerate(content_page.PARTS[2:], 54):
        if en[i] != text or text != LABELS[i - 54][4]:
            errors.append(f'Area {i} must agree in dialogue, content_page.PARTS and labels.LABELS')
    # Include pointers, marker, terminator and the end of the lookup table.
    from fishery import SHORT_A, CODE_A
    if 2 + sum(6+len(t) for t in fishery.values()) >= CODE_A-SHORT_A:
        errors.append('Fishery short names exceed the space before the lookup routine')
    # $82:FD00..FD7F. Five bytes per long name plus the lookup routine.
    if 5*sum(len(n) > 16 for n in full) + 42 > 0x80:
        errors.append('Too many creel abbreviations for the lookup routine')
    if errors:
        raise ValueError('\n'.join(errors))
    return sizes
