"""Walk the fixed text fields of CN3.PAC independently of the translation dump.

The Shift-JIS scanner missed valid names after printable stat bytes and also
picked up remnants after a terminator. Use the known record layout for the
release instead. Offsets point to the text, not necessarily the record start.
"""

SCENARIOS = (*range(14), *range(16, 24), *range(27, 34))
GOALS = (0x10ac8, 0x10ca8)
# SLPM_623.22 file offsets. The original scanner assigned these records
# two disjoint ranges of IDs, including the first two before 0x176000.
MAP_LABELS = range(0x175f58, 0x175f58 + 372 * 0x88, 0x88)

# Disc member -> ELF IDs for the menu title, briefing and shorter objective.
# The same strings also live in each scenario and can appear on save screens.
MENU = {
    0: (1384, 351, 352), 1: (1382, 349, 350), 2: (1380, 347, 348),
    3: (1378, 345, 346), 4: (344, 342, 343), 5: (341, 339, 340),
    6: (338, 336, 337), 7: (1373, 334, 335), 8: (1371, 332, 333),
    9: (1369, 330, 331), 10: (329, 327, 328), 11: (326, 324, 325),
    12: (323, 321, 322), 13: (1364, 319, 320),
    16: (318, 317, 1361), 17: (1360, 315, 316), 18: (314, 312, 313),
    19: (311, 310, 1356), 20: (1355, 308, 309), 21: (1353, 306, 307),
    22: (305, 303, 304),
    27: (364, 363, 363), 28: (362, 361, 361), 29: (360, 359, 359),
    30: (1386, 358, 358), 31: (1385, 357, 357),
}


def fields(member):
    """Yield (offset, byte size including terminator, role) for possible fields."""
    if member == 15:
        yield 0xe4f, 64, 'author'
        return
    if member == 24:
        for row in range(44):
            yield row*224 + 3, 128, 'advice'
        return
    if member in SCENARIOS:
        for row in range(51):
            yield 0xc80f + row*259, 256, 'report'
        yield 0x10ac8, 256, 'scenario'
        for row in range(7):
            yield 0x10bc8 + row*32, 32, 'scenario name'
        yield 0x10ca8, 256, 'goal'
        staff = 0x7714a
    elif member == 26:
        staff = 0xe112
        for row in range(520):
            yield 0x3ea4 + row*80, 32, 'shopper'
        for row in range(64):
            start = 0x21d98 + row*274
            yield start, 32, 'visitor'
            yield start + 32, 16, 'visitor (short)'
            for line in range(7):
                yield start + 48 + line*32, 32, 'remark'
        for start, count, stride, name in [(0x26218, 9, 156, 'town'),
                                            (0x26794, 6, 36, 'economy'),
                                            (0x26aac, 5, 44, 'ad')]:
            for row in range(count):
                yield start + row*stride, 32, name
        for start, count, stride, name in [(0x2705e, 129, 148, 'fixture'),
                                            (0x2ccd4, 189, 124, 'product')]:
            for row in range(count):
                pos = start + row*stride
                yield pos, 32, name
                yield pos + 32, 16, name + ' (short)'
                if name == 'fixture':
                    yield pos + 48, 64, 'description'
    else:
        return
    for row in range(66):
        start = staff + row*0x4cc
        yield start, 32, 'staff'
        for delta in range(0x20, 0x461, 64):
            role = 'career' if 0x60 <= delta < 0x2a0 or delta == 0x460 else 'resume'
            yield start + delta, 64, role


def active(member, raw):
    for off, size, role in fields(member):
        slot = raw[off:off + size]
        if len(slot) != size or 0 not in slot:
            raise ValueError(f"Invalid {role} field at {member}:{off:#x}")
        text = bytes(slot[:slot.index(0)])
        # Tutorial data has a two-letter ASCII author ID in this slot.
        if text and not (member == 32 and off == 0x10c88 and text == b'bj'):
            yield off, size, role, text


def validate(members, entries):
    """Check every occupied field on the input disc. Return bounds by script site."""
    occupied = {}
    for m, raw in members.items():
        for off, size, role, text in active(m, raw):
            lead = 4 if role == 'career' else 0
            occupied[m, off + lead] = size - lead, text[lead:], lead
    result = {}
    for entry in entries:
        if entry.get('skip'):
            continue
        for m, off, _ in entry['where']:
            key = m, int(off, 16)
            if key not in occupied:
                raise ValueError(f"Unknown or repeated CN3 field {key}")
            size, text, lead = occupied.pop(key)
            if entry['jp'].encode('cp932') != text or entry.get('lead', 0) != lead:
                raise ValueError(f"CN3 source differs at {key}")
            if not entry.get('en'):
                raise ValueError(f"Missing English at CN3 field {key}")
            result[key] = size
    if occupied:
        raise ValueError(f"Missing CN3 locations: {list(occupied)[:10]}")
    return result
