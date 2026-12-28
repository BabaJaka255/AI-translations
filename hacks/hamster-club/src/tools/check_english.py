"""Check the final Hamster Club translation after graphics and IPS overlays.

From src, run python tools/check_english.py [../patches/<release>.bps].
Requires the original game and a fresh build. No emulator is needed here.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zlib
from pathlib import Path

import hc_tr
import hcscript as events
from make_hacks import HACKS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "toolkit"))
from rhtk.patch import bps_apply
from rhtk.script import dump_block
from rhtk.table import Table


def require(test, message):
    if not test:
        raise ValueError(message)


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def word(rom, at):
    return int.from_bytes(rom[at:at + 2], "little")


def address(rom, at, bank):
    ptr = word(rom, at)
    require(0x4000 <= ptr < 0x8000, f"invalid banked address at {at:#x}")
    return events.file_off(bank, ptr)


def check_flow(jp, ops, scenes, messages):
    """Follow both legs of branches, including the cursor on shared tails."""
    todo = [(start + 1, 0) for _, _, start in scenes]
    visited, found = set(), set()
    while todo:
        off, col = todo.pop()
        if (off, col) in visited:
            continue
        visited.add((off, col))
        if off in messages:
            entry = messages[off]
            found.add(off)
            for tok in re.findall(r"<[^>]+>|.", entry["en"]):
                if tok == "<br>":
                    require(col <= 18, f"{entry['id']}: break on line two")
                    col = 18
                elif tok in ("<clr>", "<name 04>", "<name 05>"):
                    col = 0  # clear or dynamic cage picker
                elif tok.startswith("<name "):
                    col += hc_tr.NAME_W[tok[-2]]
                elif tok != "<wait>":
                    col += 1
                require(col <= 36, f"{entry['id']}: runs past the 18x2 window")
            todo.append((off + entry["length"], col))
            continue
        op = ops[off]
        if op.cmd in (0xED, 0xF1):
            col = 0
        todo.extend((target, col) for target in op.targets)
        if op.cmd in events.ENDS or (op.cmd == 0xEB and jp[off + 1] in events.EB_ENDS):
            continue
        todo.append((off + op.size, col))
    require(found == messages.keys(), "unreachable event entries")


def check_events(jp, rom, block, entries, table, spans):
    ops, scenes, _ = events.walk(jp, events._extra(block))
    messages = {int(e["offset"], 0): e for e in entries}
    check_flow(jp, ops, scenes, messages)
    for scene, _, off in scenes:
        require(jp[off] == rom[off], f"scene {scene}: setup byte overwritten")
    hook = int(block["hook_at"], 0)
    code = events.hook_code(hook)
    require(rom[events.HOOK_SITE:events.HOOK_SITE + 4] == b"\xc3" + hook.to_bytes(2, "little") + b"\xfb"
            and rom[hook:hook + len(code)] == code, "missing far jump handler")
    require(rom[events.BR_FIX[0]] == events.BR_FIX[2], "full-width line break fix missing")
    require(rom[events.HONORIFIC_LEN] == 6, "bad honorific length")
    for (site, _), suffix in zip(events.HONORIFIC_PTRS, block["honorifics"], strict=True):
        dest = word(rom, site)
        require(rom[dest:dest + 6] == table.encode(suffix).ljust(6, b"\xa3"), f"bad suffix {suffix}")

    # Confirm the source regenerates the JSON, including non-prose entries.
    authored = [e.copy() for e in entries]
    with (ROOT / "script/events_en.txt").open(encoding="utf-8") as lines:
        written, controls = hc_tr.fill(authored, lines)
    require(authored == entries, "run tools/hc_tr.py to refresh events.json")

    banks = {int(bank, 0) for bank in block["text_banks"]}
    changed = set()
    moved = 0
    for off, e in messages.items():
        key = e["id"]
        data = table.encode(e["en"])
        end = tail = off + e["length"]
        if len(data) <= e["length"]:
            if e["length"] - len(data) >= 4:
                data += events._far(end)
            expected = data.ljust(e["length"], b"\xfb")
        else:
            bank = rom[off + 1]
            require(bank in banks, f"{key}: unexpected text bank {bank:#x}")
            dest = address(rom, off + 2, bank)
            while tail < off + 4:
                tail += ops[tail].size
            chunk = data + jp[end:tail] + events._far(tail)
            require(rom[dest:dest + len(chunk)] == chunk, f"{key}: bad text or return jump")
            spans.append((dest, dest + len(chunk), key))
            expected = events._far(dest).ljust(tail - off, b"\xfb")
            moved += 1
        require(rom[off:tail] == expected, f"{key}: damaged message slot")
        changed.update(range(off, tail))
    for off, op in ops.items():
        if off not in changed:
            require(rom[off:off + op.size] == jp[off:off + op.size], f"changed event command at {off:#x}")
        for target in op.targets:
            require(target not in changed or target in messages, f"branch enters text at {target:#x}")
    print(f"{len(scenes)} scene entries, {written} authored messages, {controls} control-only, {moved} moved")


def check_ui(rom, block, i, e, data, spans):
    key, off, size = e["id"], int(e["offset"], 0), e["length"]
    if block["mode"] == "pointers":
        if block.get("length_prefix"):
            data = bytes([len(data)]) + data
        ptrs = [address(rom, int(p, 0), block["mapping"]["bank"]) for p in e["pointers"]]
        require(len(set(ptrs)) == 1, f"{key}: inconsistent or missing pointers")
        off = ptrs[0]
    elif block["mode"] == "fixed":
        data = data.ljust(size, bytes([int(block["pad"], 0)]))
        require(len(data) == size, f"{key}: too long")
    else:
        cfg = block["strings"][i]
        data = data.ljust(size, b"\xa3")
        if len(data) > size:
            require(rom[off:off + size] == b"\xa3" * size, f"{key}: uncleared source slot")
            sites = [int(site, 0) for site in cfg["hl"]]
            off = address(rom, sites[0] + 1, off // 0x4000)
            require(any(int(a, 0) <= off and off + len(data) <= int(b, 0) for a, b in block["free"]),
                    f"{key}: pointer out of range")
            for site in sites:
                require(rom[site] == 0x21 and address(rom, site + 1, site // 0x4000) == off,
                        f"{key}: bad pointer at {site:#x}")
            for site in map(lambda s: int(s, 0), cfg["a"]):
                require(rom[site:site + 2] == bytes([0x3E, len(data)]), f"{key}: bad size at {site:#x}")
    require(rom[off:off + len(data)] == data, f"{key}: final bytes differ at {off:#x}")
    spans.append((off, off + len(data), key))


def check_direct_calls(jp, rom, source, table):
    """Find literal string readers independently of the project's text list.

    Recognise ld hl, text / optional ld bc,de / ld a, size / call or jp.
    Indexed loads and indirect calls require separate checks. The two
    keyboard sites share an English title with a slot for the gender icon.
    """
    fixed = {
        0x3F10: "!?",
        0x5AC6: ":",
        0x6EB8: b"\x7a" * 8 + b"\xa3" * 8,
        0xB348: " Pet ( ) name? ",
        0x3114B: "BGM",
        0x3114E: "SE",
        0x31150: "ME",
        0x32998: "???",
        0x3299B: b"\x7a" * 8,
        0x3EDB0: b"\x7a" * 3,
    }
    readers = {0xC77, 0xC90, 0xB1D7, 0xB1EA, 0x3EE82}
    code = re.compile(rb"\x21..(?:[\x01\x11]..){0,2}\x3e.[\xcd\xc3]..", re.S)
    count = 0
    for match in code.finditer(jp, 0, 0x40000):
        start, end = match.span()
        bank = start // 0x4000

        def pointer(data, at):
            value = word(data, at)
            return events.file_off(bank, value) if 0x4000 <= value < 0x8000 else value

        if pointer(jp, end - 2) not in readers or word(jp, start + 1) >= 0x8000:
            continue
        offset = pointer(jp, start + 1)
        if offset in fixed:
            text = fixed[offset]
            expected = table.encode(text) if isinstance(text, str) else text
        else:
            require(offset in source, f"unaccounted text at {offset:#x}, reader {start:#x}")
            e = source[offset]
            expected = table.encode(e["en"]).ljust(e["length"], b"\xa3")
        site = pointer(rom, start + 1)
        # Menu drawing positions in BC/DE can move. Check those operands
        # separately against make_hacks along with the other layout fixes.
        require(rom[start] == 0x21 and rom[start + 3:end - 4:3] == jp[start + 3:end - 4:3]
                and rom[end - 3:end] == jp[end - 3:end] and word(rom, start + 1) < 0x8000
                and rom[end - 4] == len(expected) and rom[site:site + len(expected)] == expected,
                f"incorrect direct text load at {start:#x}")
        count += 1
    require(count == 166, f"expected 166 direct text loads, found {count}")
    print(f"{count} direct text loads checked")


def check_scripts(cfg, jp, rom):
    literals = {}
    spans = []
    total = 0
    for block in cfg["blocks"]:
        name = block["name"]
        source = Table.load(ROOT / block.get("table", cfg["table"]))
        target = Table.load(ROOT / block.get("insert_table", cfg["insert_table"]))
        entries = read_json(f"script/{name}.json")["entries"]
        fresh = dump_block(jp, block, source, str(ROOT))["entries"]
        for i, (e, ref) in enumerate(zip(entries, fresh, strict=True)):
            key = e["id"]
            require(all(e[k] == ref[k] for k in ref if k not in ("en", "notes")),
                    f"{key}: stale script metadata or original text")
            if not e["en"].strip():
                require((key, e["en"]) in {("racehelp_0028", ""), ("inline0f_0047", " ")},
                        f"{key}: blank translation")
            require(not re.search("[ぁ-ヿ㐀-鿿ｦ-ﾟ]", e["en"]), f"{key}: Japanese in English field")
            if name != "events":
                literals[int(e["offset"], 0)] = e
                check_ui(rom, block, i, e, target.encode(e["en"]), spans)
        if name == "events":
            check_events(jp, rom, block, entries, target, spans)
        total += len(entries)
    check_direct_calls(jp, rom, literals, Table.load(ROOT / cfg["insert_table"]))
    last = 0
    for start, end, key in sorted(spans):
        require(start >= last and start // 0x4000 == (end - 1) // 0x4000,
                f"{key}: overlapping spans or crossed a bank boundary")
        last = end
    print(f"{total} records across {len(cfg['blocks'])} blocks checked against the final ROM")


def check_cup(jp, rom):
    # Trick 44 shares two background tile sets across four poses. Its English
    # reactions use separate tiles. The printer reads its own 16x16 tile map.
    for base, count in ((0x140000, 0xC1), (0x156E70, 0x9D)):
        end = base + count * 16
        require(rom[base:end] == jp[base:end], f"trick 44 cup art changed at {base:#x}")
    for row in (6, 7):
        start = 0x89000 + (16 * row + 6) * 16
        require(rom[start:start+64] == jp[start:start+64], "printer cup label changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, nargs="?", help="compare a versioned BPS to the build")
    args = parser.parse_args()
    cfg = read_json("project.json")
    jp = (ROOT / cfg["rom"]).read_bytes()
    output = ROOT / cfg["output"]
    rom = output.read_bytes()
    patch = output.with_suffix(".bps").read_bytes()
    require(f"{zlib.crc32(jp):08X}" == cfg["rom_crc32"], "unexpected source ROM")
    require(len(rom) == int(cfg["expand_to"], 0) == 0x8000 << rom[0x148], "bad cartridge size")
    require(rom[0x14D] == (-25 - sum(rom[0x134:0x14D])) % 256, "bad header checksum")
    require(int.from_bytes(rom[0x14E:0x150], "big") == (sum(rom[:0x14E]) + sum(rom[0x150:])) % 65536,
            "bad global checksum")
    require(bps_apply(jp, patch) == rom, "BPS did not produce the built game")
    if args.release:
        require(args.release.read_bytes() == patch, "release BPS differs from build")
    for path in cfg["patches"] + [item["png"] for item in cfg["gfx"]]:
        require((ROOT / path).is_file(), f"missing build input {path}")
    for offset, src, dst, label in HACKS:
        require(jp.startswith(bytes.fromhex(src), offset) and rom.startswith(bytes.fromhex(dst), offset),
                f"bad layout patch at {offset:#x} ({label})")
    check_cup(jp, rom)
    check_scripts(cfg, jp, rom)
    print(f"Checksums and BPS verified. ROM CRC32 {zlib.crc32(rom):08X}")


if __name__ == "__main__":
    main()
