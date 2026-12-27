"""Check pointers, strings, menu tiles and catch IDs against the original and rebuilt ROMs."""

from pathlib import Path as P
import hashlib, json, sys, re

import knt_build as b, knt_names as n, knt_windows as w, knt_menu_font
import knt_export_tsv, knt_font
from knt_common import HEADER, JP, PRG_ORIG, decode_jp, prg

sys.path.insert(0, str(P(__file__).resolve().parents[1] / "toolkit"))
from rhtk.table import Table

if not __debug__:
    raise RuntimeError("Run without -O")
original = P("rom/original.nes").read_bytes()
assert hashlib.sha1(original).hexdigest() == b.ORIGINAL_SHA1
j = prg(original)
rom = P(sys.argv[1] if len(sys.argv) > 1 else "build/kawa-no-nushi-tsuri-fc-en.nes").read_bytes()
assert len(rom) == len(original) + b.NEW_PRG - PRG_ORIG
assert rom[:HEADER] == b.expand(original)[:HEADER]
en = b.load_en("script/en_lines.txt")
E = b.Encoder()
rows = json.loads(P("script/lines.json").read_text("utf8"))
b.check_script(original, rows, en)
assert P("script/script.tsv").read_text("utf8") == knt_export_tsv.render(rows, en), (
    "Regenerate script/script.tsv with tools/knt_export_tsv.py"
)

# Seven shared message stubs, the opening and closing sequential readers
# and the fish dispatcher. Detect unmapped new direct calls to print.
calls = [m.start() for m in re.finditer(rb"\x20\x37\xc0", j)]
assert calls == [0x117cd, 0x11e0b, 0x13138, 0x148f7, 0x14a5b,
                 0x15246, 0x17117, 0x190df, 0x1a577, 0x1b71c], calls
assert [m.start() for m in re.finditer(rb"\x37\xc0", j)] == [a + 1 for a in calls]
assert [m.start() for m in re.finditer(rb"\x1a\xf1", j)] == [0x1c038]
assert j[0x1c037] == 0x4c


def pos(h, l):
    assert h < 128
    bank = 14 + (h >> 5)
    assert rom[b.bank_off(bank)] == bank
    return b.bank_off(bank) + (h % 32) * 256 + l


# Exercise the shipped tables with the actual toolkit. Every translated
# pointer below is compared to the bytes decoded here.
jp_table = Table.load("tables/jp.tbl")
en_table = Table.load("tables/en.tbl")


def row_text(tokens):
    return "".join(v if t == "ch" else f"<{v}>" for t, v in tokens)


ends = set()
for x in rows:
    key = x["id"]
    start = int(key, 16)
    ends.add(j.index(255, start))
    assert decode_jp(j, start) == x["jp"]
    assert jp_table.decode(j, start) == (x["jp"] + "<end>", j.index(255, start) - start + 1), key
    encoded = E.line(en[key])
    top, bottom = E.layout(en[key])
    expect = (row_text(top) + "<row>" if top else "") + row_text(bottom) + "<end>"
    assert en_table.decode(encoded + b"\x00") == (expect, len(encoded)), key
    for a in x["refs"]:
        p = 16 + a["at"]
        seq = a["type"] == "seq"
        k = pos(rom[p + 1], rom[p + (5 if seq else 3)])
        for _ in range(a.get("index", 0)):
            k = rom.index(255, k) + 1
        assert rom[k : k + len(encoded)] == encoded, key
print(len(rows), "lines verified")
for (bank, addr, width, height), data in w.templates().items():
    k = w.off(bank, addr)
    assert rom[k : k + len(data)] == data
print(len(w.templates()), "windows verified")
page = HEADER + b.NEW_PRG + 0x1000
for char, code in knt_font.CODES.items():
    k = page + 16 * code
    assert rom[k:k+16] == knt_font.tile(knt_font.G[char]), char
for code, data in knt_menu_font.TILES.items():
    k = page + code * 16
    assert rom[k:k+16] == data, hex(code)
for code in (*range(11), 0x69, 0x75):  # original digits, star, c and yen
    k = page + code * 16
    source = HEADER + PRG_ORIG + 0x1000 + code * 16
    assert rom[k:k+16] == original[source:source+16]
expected = {bytes([k]): v for k, v in knt_font.table().items()}
expected.update({data: word for word, data in knt_menu_font.WORDS.items()})
expected.update({b"\x0a": "*", b"\x1a": "<row>", b"\x75": "¥", b"\xfe": " "})
expected.update({bytes.fromhex(key): f"<{key}>" for key in b.WIDTH})
assert en_table.decode_map == expected
for code, ch in JP.items():
    assert jp_table.decode_map[bytes([code])] == ch
for word, tiles in knt_menu_font.WORDS.items():
    assert en_table.decode(tiles) == (word, len(tiles))
print(len(knt_menu_font.TILES), "compact menu tiles verified")
for i, (kana, _) in enumerate(n.CREATURES):
    start = 0x1F4EE + j[0x1F4D8 + i]
    assert decode_jp(j, start) == kana, i
    assert jp_table.decode(j, start)[0] == kana + "<end>", i
for bank in b.TEXT_BANKS:
    p = b.bank_off(bank)
    for i, (_, name) in enumerate(n.CREATURES):
        k = p + 48 + rom[p + 16 + i]
        assert rom[k : k + len(name) + 1] == E.line(name)
labels = {
    s.split()[2]: int(s.split()[1], 16)
    for s in (P(b.TMP) / "fish10.lbl").read_text().splitlines()
}
for i, (kana, name, art) in enumerate(n.FISH):
    base = (0x14F6E, 0x14FB2, 0x14FED, 0x1502F, 0x15072)[i // 12]
    start = base + j[0x14F33 + i]
    raw = j[start:j.index(0xD0, start)] + b"\xff"
    assert decode_jp(raw, 0) == kana, (i, kana)
    assert jp_table.decode(raw) == (kana + "<end>", len(raw)), (i, kana)
    for v, candidates in enumerate(n.catch_lines(name, art)):
        h, l = [rom[w.off(10, labels[a]) + 3 * i + v] for a in (".FHI", ".FLO")]
        k = pos(h, l)
        for text in candidates:
            try:
                data = E.line(text)
            except ValueError:
                continue
            assert rom[k : k + len(data)] == data
            break
        else:
            raise ValueError(name)
print("81 Japanese IDs, 88 creature lookups and 177 catch messages verified")
known = {
    0x10A2C: "bait affinities at $AA2D",
    0x11F76: "sprite layout at $BF4A",
    0x14CBC: "duplicate of 14D96 and 1A800, no known reader",
    0x1512E: "duplicate of 132A5 and 1A9B6, no known reader",
    0x1EC07: "sound table at $EC05",
}
for copy, first, second in ((0x14CBC, 0x14D96, 0x1A800), (0x1512E, 0x132A5, 0x1A9B6)):
    assert decode_jp(j, copy) == decode_jp(j, first) == decode_jp(j, second)
    assert en[f"{first:05X}"] == en[f"{second:05X}"]
found = set()
for m in re.finditer(rb"[\x0b-\x5f\x64-\x6f\x74-\x7f\xfe]{4,}\xff", j[65536:]):
    p = m.start() + 65536
    if (
        j.index(255, p) not in ends
        and not 0x1F4B0 <= p <= 0x1F600
        and m.group().count(254) < len(m.group()) - 3
    ):
        assert p in known, (hex(p), decode_jp(j, p))
        found.add(p)
        print(f"Reviewed {p:05X}: {known[p]}")
assert found == set(known), found ^ set(known)

# The two original 106-row EXP tables must remain byte-identical.
for bank, addr in ((10, 0xb29d), (13, 0xb773)):
    p = w.off(bank, addr)
    assert rom[p:p+530] == original[p:p+530]
assert b.make_bps(original, rom) == P("build/kawa-no-nushi-tsuri-fc-en.bps").read_bytes(), (
    "The ROM and built BPS do not match"
)
print("Bilingual export, font, decoding table, EXP tables and BPS verified")
