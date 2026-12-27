"""Build the English Kawa no Nushi Tsuri (FC) ROM and BPS patch.

  python3 tools/knt_build.py            # from src/

Steps: expand PRG 128K -> 256K (original banks 0-13 stay put, the fixed
banks 14/15 move to 30/31, banks 14-29 are new), draw the English font,
assemble the text hooks, place every translated line in the text banks
(14-17) and point the game's stubs at them.
"""
import hashlib, json, os, re, subprocess, sys, zlib
from pathlib import Path
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import knt_font
import knt_extract
import knt_menu_font
import knt_windows
import knt_names
import knt_gfx
import knt_logo
from knt_common import HEADER, PRG_ORIG

BANK = 0x2000
NEW_PRG = 0x40000
TEXT_BANKS = [14, 15, 16, 17]          # index 0-3 in the pointer encoding
ROW = 18
# $F34E copies up to four digits and appends a zero. $F413 handles HP to 110.
WIDTH = {"B1": knt_names.B1_WIDTH, "A0": 2, "B0": 1, "C0": 3, "C1": 3, "C2": 3, "C3": 5, "C5": 3,
         "F0": 3, "F1": 17, "F2": 17, "F3": 16, "B2": 3, "B3": 3}
NEWROW = 0x1A                          # row-break code inside English lines (see text_hook.s)
TMP = os.environ.get("KNT_TMP", "build/asm")
ORIGINAL_SHA1 = "8ad15b4d26610d164f19754e15f9afb8c1804796"


def expand(rom):
    hdr = bytearray(rom[:HEADER]); P = rom[HEADER:HEADER + PRG_ORIG]; C = rom[HEADER + PRG_ORIG:]
    newp = bytearray(b"\xff" * NEW_PRG)
    newp[0:14 * BANK] = P[0:14 * BANK]
    newp[30 * BANK:32 * BANK] = P[14 * BANK:16 * BANK]
    hdr[4] = NEW_PRG // 0x4000
    return bytearray(hdr) + newp + bytearray(C)


def bank_off(b):
    return HEADER + b * BANK


def cpu_fixed(addr):
    """File offset of a CPU address in the fixed banks of the expanded ROM."""
    return bank_off(30) + (addr - 0xC000)


class Encoder:
    def __init__(self):
        self.codes = dict(knt_font.CODES)
        for i in range(10):
            self.codes[str(i)] = i
        self.codes[" "] = 0xFE

    def tokens(self, s):
        out = []; i = 0
        while i < len(s):
            if s[i] == "<":
                j = s.index(">", i)
                if s[i + 1:j] not in WIDTH:
                    raise ValueError(f"unknown control code {s[i:j+1]}")
                out.append(("code", s[i + 1:j])); i = j + 1
            elif s[i] == "|":
                out.append(("row", None)); i += 1
            else:
                out.append(("ch", s[i])); i += 1
        return out

    def width(self, toks):
        return sum(1 if t == "ch" else WIDTH.get(v, 0) if t == "code" else 0 for t, v in toks)

    def layout(self, s):
        """Return (row1, row2) token lists; row1 None if the line fits one row."""
        toks = self.tokens(s)
        if any(t == "row" for t, _ in toks):
            k = [t for t, _ in toks].index("row")
            if not k or k == len(toks) - 1 or ("row", None) in toks[k + 1:]:
                raise ValueError(f"expected two nonempty rows: {s!r}")
            return toks[:k], toks[k + 1:]
        if self.width(toks) <= ROW:
            return None, toks
        # break at the last space that keeps row 1 within 18
        best = None
        for k, (t, v) in enumerate(toks):
            if t == "ch" and v == " " and self.width(toks[:k]) <= ROW:
                best = k
        if best is None:
            raise ValueError(f"cannot wrap: {s!r}")
        return toks[:best], toks[best + 1:]

    def enc_toks(self, toks):
        b = bytearray()
        for t, v in toks:
            if t == "ch":
                if v not in self.codes:
                    raise KeyError(f"no glyph for {v!r}")
                b.append(self.codes[v])
            else:
                b.append(int(v, 16))
        return b

    def line(self, s):
        r1, r2 = self.layout(s)
        if r2 is not None and self.width(r2) > ROW:
            raise ValueError(f"line too long ({self.width(r1 or [])}+{self.width(r2)}): {s!r}")
        b = bytearray()
        if r1 is not None:
            w = self.width(r1)
            if w > ROW:
                raise ValueError(f"row 1 too long: {s!r}")
            b += self.enc_toks(r1) + bytes([NEWROW])   # the hook pads the top row at run time
        b += self.enc_toks(r2) + b"\xff"
        return b


class TextBanks:
    def __init__(self, rom, header_size=0x100):
        self.rom = rom
        self.pos = {i: header_size for i in range(len(TEXT_BANKS))}
        for i, b in enumerate(TEXT_BANKS):
            rom[bank_off(b)] = b          # signature checked by TXT_BEGIN

    def put(self, data):
        for i, b in enumerate(TEXT_BANKS):
            if self.pos[i] + len(data) <= BANK:
                o = self.pos[i]; self.pos[i] += len(data)
                self.rom[bank_off(b) + o:bank_off(b) + o + len(data)] = data
                return i, 0x8000 + o
        raise RuntimeError("text banks full")

    @staticmethod
    def enc_ptr(idx, addr):
        return (idx << 5) | ((addr >> 8) & 0x1F), addr & 0xFF


def assemble(src="text_hook.s", cfg="hook.cfg"):
    os.makedirs(TMP, exist_ok=True)
    asm = os.path.join(HERE, "..", "asm")
    name = os.path.splitext(src)[0]
    subprocess.run(["ca65", "-g", os.path.join(asm, src), "-o", f"{TMP}/{name}.o"], check=True)
    subprocess.run(["ld65", "-C", os.path.join(asm, cfg), f"{TMP}/{name}.o", "-o", f"{TMP}/{name}.bin",
                    "-Ln", f"{TMP}/{name}.lbl"], check=True)
    labels = {}
    for ln in open(f"{TMP}/{name}.lbl"):
        _, a, n = ln.split()
        if not n.startswith(".@"):
            labels[n.lstrip(".")] = int(a, 16)
    return open(f"{TMP}/{name}.bin", "rb").read(), labels


def load_en(path):
    en = {}
    for num, ln in enumerate(Path(path).read_text(encoding="utf-8-sig").splitlines(), 1):
        if ln.startswith("#") or not ln.strip():
            continue
        if ln.count("\t") != 1:
            raise ValueError(f"{path}:{num}: expected ID, tab and translation")
        i, t = ln.split("\t", 1)
        if i in en:
            raise ValueError(f"duplicate translation ID {i}")
        en[i] = t
    return en


def check_script(original, lines, en):
    actual = knt_extract.extract(original)
    def fields(rows):
        return [(r["id"], r["bank"], r["jp"], r["refs"]) for r in rows]
    if len(actual) != 317 or fields(lines) != fields(actual):
        raise ValueError("lines.json must match the 317 original lines and their pointers")
    expected = {e["id"] for e in lines}
    missing = sorted(i for i in expected if not en.get(i, "").strip()
                     and not (i == "11E8D" and en.get(i) == " "))
    extra = sorted(set(en) - expected)
    if missing or extra:
        raise ValueError(f"missing or blank translations {missing}, unknown IDs {extra}")
    if en["11E8D"] != " ":
        raise ValueError("11E8D is a one-space pause before THE END")
    for row in lines:
        key = row["id"]
        if re.findall(r"<[^>]+>", en[key]) != re.findall(r"<[^>]+>", row["jp"]):
            raise ValueError(f"{key}: control codes differ from Japanese")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so the original instruction checks are active")
    original = Path("rom/original.nes").read_bytes()
    if hashlib.sha1(original).hexdigest() != ORIGINAL_SHA1:
        raise ValueError("Expected the clean 262,160-byte Japanese ROM including the iNES header")
    lines = json.loads(Path("script/lines.json").read_text(encoding="utf-8"))
    en = load_en("script/en_lines.txt")
    check_script(original, lines, en)
    rom = expand(original)
    # font (CHR 0x1000, after the expanded PRG)
    knt_font.apply(rom, HEADER + NEW_PRG + 0x1000)
    knt_menu_font.apply(rom, HEADER + NEW_PRG + 0x1000)
    knt_gfx.apply(rom, HEADER + NEW_PRG)
    print("title logo tiles:", knt_logo.apply(rom, HEADER + NEW_PRG))
    # hooks
    code, lab = assemble()
    o = cpu_fixed(0xFE42); rom[o:o + len(code)] = code
    knt_windows.patch(rom, 14, 0xDA8D, [0x20, 0x16, 0xED],
                      [0x20, *knt_windows.lohi(lab["NMI_BANK"])])
    tb, te = lab["TXT_BEGIN"], lab["TXT_END"]
    rom[cpu_fixed(0xF127):cpu_fixed(0xF127) + 4] = bytes([0x20, tb & 0xFF, tb >> 8, 0xEA])
    rom[cpu_fixed(0xF1EB):cpu_fixed(0xF1EB) + 7] = bytes([0x20, te & 0xFF, te >> 8, 0xEA, 0xEA, 0xEA, 0xEA])
    nr = lab["NEWROW"]
    knt_windows.patch(rom, 15, 0xF13C, [0x85, 0x0C, 0x8A], [0x4C, nr & 0xFF, nr >> 8])
    # typewriter: top row first, then bottom row
    rv, re_ = lab["REVEAL"], lab["REVEALEND"]
    knt_windows.patch(rom, 15, 0xE56E, [0xBD, 0x50, 0x06, 0x8D, 0x07, 0x20, 0xB9, 0x50, 0x06, 0x8D, 0x07, 0x20],
                      [0x20, rv & 0xFF, rv >> 8] + [0xEA] * 9)
    knt_windows.patch(rom, 15, 0xE5A0, [0xCE, 0xBC, 0x07, 0xD0, 0x31], [0x20, re_ & 0xFF, re_ >> 8, 0xD0, 0x31])
    # menu windows
    knt_windows.apply(rom, assemble("menu13.s", "menu13.cfg"), assemble("status9.s", "status9.cfg"), (code, lab))
    # text
    enc = Encoder(); banks = TextBanks(rom)
    done = 0; errors = []
    seqs = {}
    for e in lines:
        try:
            data = enc.line(en[e["id"]])
        except Exception as ex:
            errors.append(f"{e['id']}: {ex}"); continue
        ref0 = e["refs"][0]
        if ref0["type"] == "seq":
            seqs.setdefault(ref0["at"], {})[ref0["index"]] = (data, ref0["count"])
            continue
        idx, addr = banks.put(data)
        hi, lo = banks.enc_ptr(idx, addr)
        for r in e["refs"]:
            at = HEADER + r["at"]        # PRG offsets below bank 14 are unchanged
            assert rom[at] == 0xA2 and rom[at + 2] == 0xA0
            rom[at + 1] = hi; rom[at + 3] = lo
        done += 1
    for at, parts in seqs.items():
        count = next(iter(parts.values()))[1]
        if len(parts) != count:
            errors.append(f"seq {at:05X}: {len(parts)}/{count} lines translated, left in Japanese"); continue
        blob = b"".join(parts[i][0] for i in range(count))
        idx, addr = banks.put(blob)
        hi, lo = banks.enc_ptr(idx, addr)
        a = HEADER + at
        assert rom[a] == 0xA9 and rom[a + 4] == 0xA9
        rom[a + 1] = hi; rom[a + 5] = lo
        done += count
    # catch messages: three whole lines per fish, pointed at by FISHPTR (bank 10)
    fcode, fl = assemble("fish10.s", "fish10.cfg")
    o = knt_windows.off(10, 0xBD65); rom[o:o + len(fcode)] = fcode
    for i, (_, name, art) in enumerate(knt_names.FISH):
        for v, cands in enumerate(knt_names.catch_lines(name, art)):
            data = None
            for text in cands:
                try:
                    data = enc.line(text); break
                except ValueError:
                    pass
            if data is None:
                errors.append(f"fish {i}: no candidate fits: {cands}"); continue
            idx, addr = banks.put(data)
            hi, lo = banks.enc_ptr(idx, addr)
            rom[knt_windows.off(10, fl["FLO"]) + i * 3 + v] = lo
            rom[knt_windows.off(10, fl["FHI"]) + i * 3 + v] = hi
    knt_windows.patch(rom, 10, 0xA8F4, [0x20, 0x51, 0xA1], [0x20, fl["FISHPTR"] & 0xFF, fl["FISHPTR"] >> 8])
    # The Japanese game keeps the last fish but jumps to RTS after the
    # full-creel notice. Rejoin the same quest check as a non-full catch.
    knt_windows.patch(rom, 10, 0xA820, [0x20, 0xB2, 0xA9, 0x4C, 0x57, 0xA8],
                      [0x20, 0xB2, 0xA9, 0x4C, 0x35, 0xA8])
    # The two original experience checks share the same 8-bit index bug.
    for bank, address, entry in ((10, 0xB1F2, "FISH_XP"), (13, 0xB6C8, "BATTLE_XP")):
        knt_windows.patch(rom, bank, address, [0xA0, 0x00, 0xAD],
                          [0x4C, *knt_windows.lohi(lab[entry])])
    # creature names (<B1>): copied into every text bank header, read while the line's bank is mapped
    offs = bytearray(); names = bytearray()
    for _, n in knt_names.CREATURES:
        offs.append(len(names)); names += enc.enc_toks(enc.tokens(n)) + b"\xff"
    assert 0x30 + len(names) <= 0x100
    for b in TEXT_BANKS:
        rom[bank_off(b) + 0x10:bank_off(b) + 0x10 + len(offs)] = offs
        rom[bank_off(b) + 0x30:bank_off(b) + 0x30 + len(names)] = names
    knt_windows.patch(rom, 15, 0xF3E0, [0xBC, 0xD8, 0xF4], [0xBC, 0x10, 0x80])
    knt_windows.patch(rom, 15, 0xF3E5, [0xB9, 0xEE, 0xF4], [0xB9, 0x30, 0x80])
    # The two references above have moved. The old name table through
    # $F562 is no longer read. Keep $F563 (catch sizes) intact.
    dma, labels = assemble("tackle.s", "tackle.cfg")
    at = cpu_fixed(0xF4D8)
    assert labels["TACKLE_DMA"] == 0xF4D8 and len(dma) <= 0xF563 - 0xF4D8
    rom[at:at + len(dma)] = dma
    knt_windows.patch(rom, 14, 0xDA7B, [0x8D, 0x14, 0x40],
                      [0x20, *knt_windows.lohi(labels["TACKLE_DMA"])])
    for er in errors:
        print("ERROR", er)
    if errors:
        return 1
    out = Path("build/kawa-no-nushi-tsuri-fc-en.nes")
    patch = make_bps(original, bytes(rom))
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(rom)
    out.with_suffix(".bps").write_bytes(patch)
    print(f"{done} lines placed; text bank use:", {TEXT_BANKS[i]: hex(p) for i, p in banks.pos.items()})
    print(out, f"CRC32 {zlib.crc32(rom):08X}")
    print(out.with_suffix(".bps"), len(patch), "bytes")
    return 0


def make_bps(original, target):
    """Copy the relocated fixed banks and CHR from the player's input."""
    sys.path.insert(0, os.environ.get("RHTK") or os.path.join(HERE, "..", "toolkit"))
    from rhtk.patch import bps_create, bps_apply
    patch = bps_create(original, target, source_shift=NEW_PRG - PRG_ORIG)
    if bps_apply(original, patch) != target:
        raise ValueError("BPS did not reproduce the built ROM")
    return patch


if __name__ == "__main__":
    sys.exit(main())
