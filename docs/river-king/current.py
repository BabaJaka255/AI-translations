"""Read selected labels from the translation sources without importing any game code."""
import ast
import csv
import json
from pathlib import Path
import re
import unicodedata
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = {
    "FC": ("legend-of-the-river-king-famicom", "River King · Famicom"),
    "CD": ("legend-of-the-river-king-cd", "River King · CD"),
    "SR": ("super-legend-of-the-river-king", "Super River King"),
    "AC3": ("legend-of-the-river-king-advance-collection", "Advance · Kawa 3"),
    "AC4": ("legend-of-the-river-king-advance-collection", "Advance · Kawa 4"),
    "RK3": ("legend-of-the-river-king-3", "River King 3 · Kawa 5"),
    "HL": ("legend-of-the-river-king-hidden-lands", "Hidden Lands"),
    "64": ("river-king-64", "River King 64"),
    "SS": ("super-legend-of-the-sea-king", "Super Sea King"),
    "TI": ("legend-of-the-sea-king-treasure-island", "Treasure Island"),
    "TT": ("tsuri-tarou-english", "Tsuri Tarou"),
    "FT": ("fune-tarou", "Fune Tarou"),
    "ISO": ("iso-tsuri-ritouhen", "Iso Tsuri · Ritouhen"),
}
# These are comparison projects. Their own style guides still apply.
RELATED = {"TT", "FT", "ISO"}


class Label(NamedTuple):
    game: str
    group: str
    japanese: str
    english: str
    path: str
    location: str
    role: str = "label"


def normalize(text):
    """Fold width, kana and spacing. Keep semantic characters, qualifiers and sizes."""
    s = unicodedata.normalize("NFKC", text)
    return "".join(chr(ord(c) + 96) if "ぁ" <= c <= "ゖ" else c for c in s if not c.isspace())


def key(game, group, japanese):
    if game == "SR":
        japanese = SR_KEYS.get(japanese, japanese)
    if game == "CD":
        japanese = japanese.replace("_", "")  # blank cells in window templates
    jp = normalize(japanese)
    if group == "Catch" and jp == "モロコ":
        jp += "(海)" if game in {"SS", "TI", "64"} else "(川)"
    if group == "Catch" and jp == "ヌシ":
        jp = "海ノヌシ" if game == "FT" else "川ノヌシ"
    return group, jp


def path_for(game, name):
    return ROOT / "hacks" / PROJECTS[game][0] / "src" / name


def table(game, name):
    with path_for(game, name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="," if name.endswith(".csv") else "\t"))


def label(game, kind, jp, en, path, location):
    def clean(s):
        text = s.replace("{f0}", "").strip()
        return text.strip("［］[]") if kind == "Speaker" else text
    return Label(game, kind, clean(jp), clean(en), path, str(location))


# Index the GBA exports by their original string IDs, then verify every JP label
# against the matching handheld slot. Reordering a dump cannot silently shift a table.
ADVANCE = {
    "R1": ("AC3", {"speaker": "g3_1e2e2", "enemy": "g3_1df02", "catch": "g3_1e12a",
                   "gear": "g3_1e209", "map": "g3_1e4a4"}),
    "R2": ("AC4", {"speaker": "g4_10e9d", "enemy": "g4_107d3", "catch": "g4_10aac", "map": "g4_110d5",
                   "supply": "g4_1114f", "gear": "g4_10cf6", "memo": "g4_1158a"}),
}


def advance(readings):
    for source, (game, anchors) in ADVANCE.items():
        path = "script/kawa" + game[-1] + ".tsv"
        rows = table(game, path)
        indices = {r["id"]: i for i, r in enumerate(rows)}
        for ref in readings:
            if ref["source"] != source or ref["table"] == "message":
                continue
            row = rows[indices[anchors[ref["table"]]] + int(ref["slot"])]
            entry = label(game, ref["group"], row["japanese"], row["english"], path, row["id"])
            if entry.japanese != ref["japanese"]:
                raise ValueError(f"Japanese table changed at {entry.location} / {ref}")
            yield entry


def famicom():
    path = "tools/knt_names.py"
    tree = ast.parse(path_for("FC", path).read_text(encoding="utf-8-sig"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in ("FISH", "CREATURES"):
                for i, (jp, en, *_) in enumerate(ast.literal_eval(node.value)):
                    kind = "Catch" if name == "FISH" else "Enemy"
                    yield label("FC", kind, jp, en, path, f"{name}[{i}]")


def river64():
    # The translator's tr/ batches omit short entries. The builder consumes JSON.
    # Find each name by the pointer field of the actual record, including one
    # ordinary Akame exported into system.json alongside its other references.
    def packed(name):
        path = f"script/{name}.json"
        data = json.loads(path_for("64", path).read_text(encoding="utf-8"))
        return [(path, row) for row in data["entries"]]

    def by_pointer(files, base, stride, count, group):
        records = {}
        for name in files:
            for path, row in packed(name):
                for pointer in row["refs"]:
                    if not pointer.startswith("word:"):
                        continue
                    slot, field = divmod(int(pointer[5:], 16) - base, stride)
                    if field == 0 and 0 <= slot < count:
                        if slot in records:
                            raise ValueError(f"Duplicate 64 {group} slot {slot}")
                        records[slot] = label("64", group, row["jp"], row["en"], path,
                                              f"{row['id']} · slot {slot}")
        for slot in range(count):
            yield records[slot]

    yield from by_pointer(("fish_guide", "system"), 0x0C1538, 40, 144, "Catch")
    yield from by_pointer(("animals",), 0x0FA61C, 36, 50, "Enemy")
    yield from by_pointer(("animals",), 0x0FAD24, 36, 40, "Flower")
    yield from by_pointer(("insects",), 0x110E4C, 16, 122, "Bug")
    for name, group in (("rods", "Rod"), ("bait", "Bait"), ("hooks", "Hook"),
                        ("flies", "Fly"), ("lures", "Lure"), ("floats", "Gear"),
                        ("food", "Food")):
        for path, row in packed(name):
            if not row["notes"].startswith("SKIP"):
                yield label("64", group, row["jp"], row["en"], path, row["id"])


# Known transcription artifacts in the original SR export. Keep the raw field
# available to the reader but use the corrected local glossary for comparison.
SR_KEYS = {
    "貝虫": "昆虫", "丸塋シモリ": "丸型シモリ", "小判塋おもり": "小判型おもり",
    "ナツメ塋おもり": "ナツメ型おもり", "トップウ<B7>ータ": "トップウォータ",
}


def super_river():
    path = "script/names.csv"
    groups = {"Fish": "Catch", "Creature": "Enemy", "Float": "Gear", "Item": "Tool"}
    for i, row in enumerate(table("SR", path), 2):
        if row["kind"] == "How to eat":
            continue  # Whole phrases, often containing unresolved glyphs.
        jp = row["jp"]
        kind = groups.get(row["kind"], row["kind"])
        if jp == "寄せエサ":
            kind = "Bait"
        elif jp == "釣りノート":
            kind = "Record"
        entry = label("SR", kind, jp, row["en"], path, f"line {i}")
        yield entry
        for field in ("map_short", "fishery_short"):
            if row[field]:
                yield entry._replace(english=row[field], role=field)


def selected(game, path, classify):
    for i, row in enumerate(table(game, path)):
        kind = classify(i, row)
        if kind:
            jp = row.get("japanese", row.get("jp"))
            en = row.get("english", row.get("en"))
            location = row["id"]
            if game == "CD":
                location += f" · line {i + 2}"
            entry = label(game, kind, jp, en, path, location)
            if game == "HL" and kind == "Fly" and not entry.japanese and not entry.english:
                continue  # spacers between fly patterns
            if game == "TI" and kind == "Catch":
                # IDs index strings, not map records. Read the name pointer's
                # displacement within each 52-byte fish record (word 7 or 8).
                pointers = re.findall(r"data@0x([0-9a-fA-F]+)", row["location"])
                if not pointers:
                    raise ValueError(f"Missing Treasure Island references for {location}")
                for pointer in pointers:
                    index, field = divmod(int(pointer, 16) - 0x800E4CF8, 52)
                    if not 0 <= index < 111 or field not in (28, 32):
                        raise ValueError(f"Unexpected fish record for {location}")
                    yield entry._replace(location=f"{location} · slot {index}",
                                         role="alias" if field == 32 else "label")
                continue
            if game == "SS" and location.endswith("_alias"):
                entry = entry._replace(role="alias")
            yield entry


def ranges(index, sections):
    for first, last, kind in sections:
        if first <= index <= last:
            return kind
    return None


# Inclusive script IDs on PlayStation. Treasure Island and Super Sea King have
# separate primary and alias slots. Never infer an identity from adjacent text.
PS = {
    "HL": [(77, 82, "Place"), (99, 100, "Command"), (101, 101, "Bait"),
           (104, 105, "Style"), (110, 110, "Gear"), (113, 114, "Gear"), (115, 116, "Command"),
           (414, 443, "Enemy"), (444, 455, "Food"), (456, 459, "Tool"),
           (460, 460, "Record"), (461, 462, "Tool"), (463, 465, "Bait"),
           (466, 468, "Tool"), (469, 472, "Food"), (474, 474, "Tool"),
           (475, 476, "Food"), (477, 479, "Tool"), (480, 480, "Rod"), (481, 482, "Tool"),
           (488, 508, "Rod"), (509, 531, "Bait"),
           (532, 544, "Hook"), (547, 627, "Lure"), (634, 645, "Gear"),
           (646, 779, "Fly"), (781, 846, "Catch"), (848, 853, "Catch")],
    "TI": [(104, 113, "Place"), (133, 134, "Command"), (135, 135, "Bait"),
           (136, 137, "Gear"), (145, 149, "Gear"), (150, 151, "Command"), (160, 160, "Gear"),
           (493, 518, "Enemy"), (519, 530, "Food"), (533, 533, "Food"), (538, 539, "Food"),
           (540, 540, "Record"), (541, 543, "Bait"), (544, 560, "Tool"),
           (561, 561, "Food"), (562, 566, "Tool"),
           (567, 591, "Rod"), (592, 653, "Bait"), (654, 674, "Hook"),
           (675, 684, "Gear"), (685, 699, "Lure"), (700, 706, "Fly"),
           (707, 707, "Hook"), (708, 709, "Bait"), (710, 739, "Gear"), (740, 865, "Catch")],
}
# Zero-based non-header rows. Verify anchor terms before using the ranges.
SS = [(0, 61, "Bait"), (62, 82, "Hook"), (83, 92, "Gear"), (93, 107, "Lure"),
      (108, 114, "Fly"), (115, 115, "Hook"), (116, 117, "Bait"), (118, 142, "Rod"),
      (143, 152, "Food"), (153, 156, "Tool"), (157, 157, "Record"), (158, 158, "Tool"),
      (159, 161, "Bait"), (162, 165, "Tool"), (166, 167, "Command"),
      (168, 179, "Tool"), (183, 212, "Gear"), (213, 247, "Enemy")]


CD = [(0, 0, "Command"), (3, 5, "Command"), (6, 8, "Status"), (9, 13, "Place"),
      (14, 18, "Bait"), (19, 19, "Gear"), (20, 20, "Bait"), (21, 21, "Hook"),
      (22, 22, "Bait"), (23, 23, "Record"), (24, 25, "Tool"), (26, 26, "Food"),
      (27, 27, "Tool"), (28, 28, "Food"), (29, 29, "Tool"), (30, 30, "Food"),
      (31, 31, "Tool"), (32, 32, "Food"), (33, 33, "Rod"), (34, 34, "Food"),
      (35, 36, "Rod"), (37, 41, "Food"), (42, 45, "Tool"), (46, 46, "Food"),
      (103, 135, "Cooking"), (138, 138, "Record"), (139, 141, "Command")]

# Kawa 5 interleaves names with multi-part descriptions.
RK3 = {
    "Food": (149, 152, 156, 159, 162, 165, 167, 169, 171, 174, 176, 178, 186, 189,
             191, 193, 194, 195, 198, 200),
    "Tool": (205, 207, 209, 211, 215, 217, 219, 221, 223, 225, 326),
    "Bait": (213, 278, 280, 282, 284, 286),
    "Rod": (227, 229, 231, 233, 235, 237, 239, 241),
    "Gear": (243, 246, 249, 252, 254, 256, 258, 260, 262, 265, 268, 270, 324, 325),
    "Hook": (272, 274, 276),
    "Lure": (288, 290, 292, 294, 296, 297, 300, 302, 305, 307),
    "Command": (320, 322, 323, 328, 337, 338),
    "Record": (319, 321, 327),
    "Status": (329, 330, 331, 332, 333),
    "Catch": range(99, 148),
}


def collect(readings):
    yield from famicom()
    yield from super_river()
    yield from advance(readings)
    yield from river64()
    yield from selected("CD", "script/names.tsv", lambda i, r:
                        "Catch" if r["id"] in {"guide_fish", "catch_name"} else
                        "Enemy" if r["id"].startswith("animal_") else
                        "Place" if r["id"] == "guide_area" else ranges(i, CD))
    rk3_ids = {f"ui{n:03d}": k for k, numbers in RK3.items() for n in numbers}
    yield from selected("RK3", "script/ui.tsv", lambda i, r: rk3_ids.get(r["id"]))
    for game, sections in PS.items():
        yield from selected(game, "script/script.tsv", lambda i, r: ranges(int(r["id"]), sections))
    yield from selected("SS", "script/fish.tsv", lambda i, r: "Catch" if
                        r["id"].endswith(("_name", "_alias")) and
                        r["japanese"].strip() not in ("", "予備", "欠番") else None)
    marine = table("SS", "script/names.tsv")
    for i, expected in ((0, "ゴカイ・カット"), (62, "チヌ"), (83, "ブラクリ型"),
                        (93, "ミノー・フローティング"), (108, "カグラ・イナダ"),
                        (115, "ツノバリ"), (118, "小物ザオ5m"), (143, "ジュース"), (183, "玉ウキ"),
                        (213, "フナムシ"), (247, "オオナミ")):
        if normalize(marine[i]["japanese"]) != normalize(expected):
            raise ValueError(f"Review Super Sea King row {i}")
    yield from selected("SS", "script/names.tsv", lambda i, r: ranges(i, SS))
    yield from selected("TT", "script/script.tsv", lambda i, r:
                        "Catch" if r["id"].startswith(("fishhdr_sign_", "fishhdr_catch_", "fishlist_")) else None)
    yield from selected("FT", "script/script.tsv", lambda i, r:
                        "Catch" if r["id"].startswith(("fish_title_", "fish_name_")) else None)
    yield from selected("ISO", "script/script.tsv", lambda i, r:
                        "Catch" if r["id"].startswith(("fish_title[", "fish[")) else None)
