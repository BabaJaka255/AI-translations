"""Verify short, paired term readings against the owner's GB, GBC and DS copies.

No emulator, network, dump paths or output ROMs. See README.md for usage.
"""
import argparse
import csv
from pathlib import Path
import struct
import unicodedata
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
CRC = {
    "JP3": 0x147E82AE, "GB": 0xA6E685DC, "AU": 0x51627213,
    "R1": 0x7E821F47, "EU1": 0x87EF9530, "JP4": 0xF0B09DDB,
    "R2": 0x840FD525, "EU2": 0xF24D010A,
    "JPSEA": 0x19FF5B3E, "SEA": 0xA45EF889,
    "JPDS": 0x455FAA66, "DS": 0x5313BB9C,
}
PAIRS = {"R1": "JP3", "R2": "JP4", "SEA": "JPSEA", "DS": "JPDS"}
# For the shared label ranges only. R1 has six more entries after the first 40.
VARIANTS = {
    "GB": ("R1", {"catch": 0x739F3, "gear": 0x73B14, "enemy": 0x737B3, "map": 0x73DBD, "speaker": 0x73C16}),
    "AU": ("R1", {"catch": 0x739F3, "gear": 0x73B14, "enemy": 0x737B3, "map": 0x73DBD, "speaker": 0x73C16}),
    "EU1": ("R1", {"catch": 0x739DB, "gear": 0x73AFC, "enemy": 0x7379B, "map": 0x73DA5, "speaker": 0x73BFE}),
    "EU2": ("R2", {}),
}


def seq(start, chars):
    return {start + i: c for i, c in enumerate(chars)}


LATIN = seq(0, "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")
EN = {
    **LATIN, **seq(0xB7, "abcdefghijklmnopqrstuvwxyz"),
    0x24: ",", 0x25: "'", 0x2A: "#", 0x99: "-", 0x9A: ".", 0x9D: "&", 0xA0: "", 0xB6: "",
    0xA8: "(", 0xAA: ")", 0xB4: "c", 0xB5: "m", 0xE0: " ",
}
JA = {
    **LATIN,
    **seq(0x24, "あいうえおかきくけこさしすせそたちつってとなにぬねのはひふへほまみむめもやゃゆゅよょらりるれろわをん"),
    **seq(0x56, "アァイィウゥエェオォカキクケコサシスセソタチツッテトナニヌネノハヒフヘホマミムメモヤャユュヨョラリルレロワヲン"),
    0x98: "人", 0xA0: "", 0xA1: "子", 0xAC: "名", 0xAD: "仙", 0xB6: "", 0xC0: "天", 0xCA: "兄",
    0x8D: "\u3099", 0x8E: "\u309a", 0x96: "ー", 0xA8: "（", 0xAA: "）",
    0xAB: "大", 0xAE: "・", 0xB7: "中", 0xB8: "小", 0xB9: "",
    0xBA: "ft", 0xBB: "lb", 0xBC: "虫", 0xBD: "花", 0xBF: "王", 0xC2: "雨",
}
# The first game pads place names with B7. In the sequel the same byte means 中.
JA3 = {**JA, 0xB7: ""}
FIELDS = ("source", "table", "slot", "group", "japanese", "label", "jp_hex", "en_hex")


def fields(spec):
    """Zero-based indices within a named, F0-delimited table. '-' skips padding."""
    for entry in spec.split():
        group, _, count = entry.partition("*")
        yield from [group] * int(count or "1")


TABLES = {
    "R1": [
        ("catch", 0xB5CA, 0x739E0, "Catch*40"),
        ("gear", 0xB6A9, 0x73B32, "Gear*4"),
        ("enemy", 0xB3A2, 0x737A0, "Enemy*16"),
        ("speaker", 0xB782, 0x73C34, "Speaker*47"),
        ("map", 0xB944, 0x73DDB, "Food*3 Place*5"),
    ],
    "R2": [
        ("catch", 0x96D8, 0x9A0B, "Catch*104"),
        ("gear", 0x9922, 0x9D51, "Gear*6"),
        ("enemy", 0x93FF, 0x96B4, "Shore*8 Enemy*28"),
        ("speaker", 0x9AC9, 0x9F79, "Speaker*70"),
        ("map", 0x9D01, 0xA1D9, "Food*4 Place*9"),
        ("supply", 0x9D78, 0xA252,
         "Bait*16 Lure*8 Fly*13 Hook Bait*2 Rod*16 Hook*3 -*3 Gear*6 -*2 "
         "Record*4 Tool*8 Bait*2 Tool*15 - Food*4 Tool*3 Bait*2 Tool - Style*6 Gear*3"),
        ("memo", 0xA174, 0xA76B, "Flower*32 Bug*48 Shore*24"),
    ],
    "SEA": [
        ("catch", 0xB6FF, 0xAABA, "Catch*67"),
        ("gear", 0xB87A, 0xACD8, "Gear*5"),
        ("enemy", 0xB481, 0xA740, "Enemy*20"),
        ("speaker", 0xB9C1, 0xAEB6, "Speaker*20 - Speaker*8 -*2 Speaker*9"),
        ("map", 0xBB24, 0xAFBD, "Food*4 Place*5"),
        ("supply", 0xBB74, 0xB01D,
         "Bait*8 Lure*8 Fly*5 Hook Bait*2 Rod*11 Gear*4 - Hook*3 -*3 Gear*2 "
         "Food*4 -*4 Tool*3 Record Bait Tool*8 -*3 Style*5 Gear*3"),
    ],
}
# Dialogue and catch-message readings supplement abbreviated labels. The Japanese
# key is editorial context for these English-only snippets, never a parallel line.
WORDS = {
    "R1": [
        ("Catch", "ニジマス", 0x70C10, "Rainbow Trout"),
        ("Catch", "ブラックバス", 0x71BA2, "Black Bass"),
        ("Catch", "アユ", 0x71E9E, "Ayu"),
        ("Catch", "ワカサギ", 0x716B6, "Smelt"),
        ("Catch", "かわのぬし", 0x71FC2, "Guardian"),
        ("Tool", "びく", 0x73BEB, "Pail"),
        ("Catch", "アマゴ", 0x70D83, "Cutthroat Trout"),
        ("Catch", "ハリヨ", 0x717E5, "Threespine Stickleback"),
        ("Catch", "アブラハヤ", 0x71ACC, "Minnow"),
        ("Catch", "オイカワ", 0x71C24, "Pale Chub"),
        ("Catch", "サツキマス", 0x723AC, "Salmon"),
        ("Catch", "ホンモロコ", 0x7253F, "Willow Gudgeon"),
        ("Catch", "イトモロコ", 0x72555, "Slender Gudgeon"),
        ("Catch", "トミヨ", 0x7271A, "Ninespine Stickleback"),
        ("Catch", "キンブナ", 0x727AC, "Golden Carp"),
        ("Catch", "ドジョウ", 0x728F8, "Loach"),
    ],
    "R2": [
        ("Catch", "ぬしの王", 0x9EBA, "King of Kings"),
        ("Catch", "かわのぬし", 0x9F0E, "River King"),
        ("Catch", "うみのぬし", 0x9F50, "Sea King"),
        ("Catch", "ニジマス", 0xD05A, "rainbow trout"),
        ("Catch", "メジナ", 0x12414, "opaleye"),
        ("Tool", "雨ふらし", 0xD6E7, "cloud-seed slug"),
        ("Tool", "天のほうぎょく", 0x12BDF, "Heaven Jewel"),
        ("Speaker", "やまのかみ", 0x111B7, "Mountain God"),
        ("Speaker", "うみのかみ", 0xE57D, "Sea God"),
        ("Speaker", "天のかみ", 0x27037, "Zeus"),
        ("Place", "おきしま", 0x11B1B, "Oki Island"),
    ],
}


def decode(data, table):
    return unicodedata.normalize("NFC", "".join(table[c] for c in data)).strip()


def strings(data, start, count):
    for _ in range(count):
        end = data.index(0xF0, start, start + 64)
        yield start, data[start:end]
        start = end + 1


def gameboy(source, japanese, english):
    for name, jp, en, spec in TABLES[source]:
        groups = list(fields(spec))
        for i, (group, left, right) in enumerate(zip(
                groups, strings(japanese, jp, len(groups)), strings(english, en, len(groups)))):
            if group == "-":
                if left[1] != right[1] or left[1] not in (b"", b"\xf6"):
                    raise ValueError(f"Unexpected spacer in {source} {name} {i}")
                continue
            yield (source, name, i, group, decode(left[1], JA3 if source == "R1" else JA),
                   decode(right[1], EN), f"{left[0]:X}", f"{right[0]:X}")
    for i, (group, jp, offset, text) in enumerate(WORDS.get(source, ())):
        # Line breaks can replace a space or follow a hyphen in the middle of a word.
        line = english[offset:offset + len(text) + 8]
        line = line.replace(b"\xfa\xfb\xf0\xf2", b"\xe0")
        line = line.replace(b"\x99\xf1", b"\x99").replace(b"\xf1", b"\xe0")
        if decode(line[:len(text)], EN) != text:
            raise ValueError(f"Unexpected reading at {source} {offset:X}")
        yield source, "message", i, group, jp, text, "", f"{offset:X}"


def u32(data, p):
    return struct.unpack_from("<I", data, p)[0]


def ds_text(data, p):
    pos = u32(data, p) - u32(data, 0x28) + u32(data, 0x20)
    return data[pos:data.index(0, pos, pos + 128)].decode("cp932")


def ds_records(japanese, english):
    for i in range(106):
        j, e = 0x131A1C + i * 56, 0x127788 + i * 56
        # Compare ID, stats, and the pointed-to filename. Only the two pointers move.
        image = ds_text(japanese, j + 4)
        if (u32(japanese, j + 52) != i or u32(english, e + 52) != i
                or not image.startswith("fish/bf_") or image != ds_text(english, e + 4)
                or japanese[j:j+4] != english[e:e+4]
                or japanese[j+8:j+48] != english[e+8:e+48]):
            raise ValueError(f"DS record mismatch at {i}")
        yield ("DS", "catch", i, "Catch", ds_text(japanese, j + 48), ds_text(english, e + 48),
               f"{j:X}", f"{e:X}")


def readings(source, japanese, english):
    result = ds_records(japanese, english) if source == "DS" else gameboy(source, japanese, english)
    return [dict(zip(FIELDS, map(str, row))) for row in result]


def load_roms(paths):
    copies = {}
    for path in paths:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                for entry in archive.infolist():
                    if entry.CRC in CRC.values() and entry.file_size <= 64 * 1024 ** 2:
                        copies[entry.CRC] = archive.read(entry)
        else:
            data = path.read_bytes()
            if zlib.crc32(data) not in CRC.values():
                raise ValueError(f"Unknown copy {path.name} ({zlib.crc32(data):08X})")
            copies[zlib.crc32(data)] = data
    return {name: copies[crc] for name, crc in CRC.items() if crc in copies}


def verify(copies):
    with (HERE / "readings.tsv").open(encoding="utf-8", newline="") as handle:
        saved = list(csv.DictReader(handle, delimiter="\t"))
    checked = 0
    # The US GBC table has an unpaired tail. Never guess its Japanese keys.
    if "R1" in copies:
        tail = [decode(data, EN) for _, data in strings(copies["R1"], 0x73B01, 6)]
        if tail != ["Blowfish", "B.S.Brm", "Sea Bass", "Goby", "S.Flnder", "Halfbeak"]:
            raise ValueError("Unexpected R1 catch-table tail")
        print("R1 also has six extra unpaired labels")
    for source, original in PAIRS.items():
        if source in copies and original in copies:
            actual = readings(source, copies[original], copies[source])
            if actual != [r for r in saved if r["source"] == source]:
                raise ValueError(f"Reading mismatch for {source}")
            print(f"{source} verified {len(actual)} readings")
            checked += 1
        elif source in copies or original in copies:
            print(f"Skipped {source} readings (need both {source} and {original})")
    for variant, (base, offsets) in VARIANTS.items():
        if variant not in copies:
            continue
        count = 0
        for name, _, origin, spec in TABLES[base]:
            groups = list(fields(spec))
            table = strings(copies[variant], offsets.get(name, origin), len(groups))
            actual = [decode(chunk, EN) for group, (_, chunk) in zip(groups, table) if group != "-"]
            expected = [r["label"] for r in saved if r["source"] == base and r["table"] == name]
            if actual != expected:
                raise ValueError(f"Different {variant} readings in {name}")
            count += len(actual)
        print(f"{variant} matched {count} shared labels")
        checked += 1
    if not checked:
        raise ValueError("Supply at least one Japanese/English pair or a supported regional comparison")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copies", type=Path, nargs="+", help="raw .gb, .gbc, .nds or ZIP")
    verify(load_roms(parser.parse_args().copies))
