"""Money in Western style: replace the game's yen formatter (2億3000万円) with one that prints ¥230,000,000.

The formatter at 0x1447F0 takes a0 = amount (64-bit), a1 = output buffer, a2 = suffix (0 none, 1 per month,
2 per day). It builds ASCII in a scratch buffer and runs the game's half-to-full-width converter (0x160958), so
ASCII ',' and '-' come out as full-width glyphs. The formatter and the narrow HUD helper fit inside
the old routine (0x2A0 bytes). patch(elf) is called by c3_build.
"""
import struct

BASE = 0x1447F0          # vaddr of the formatter
END = 0x144A90           # first byte after it
DELTA = 0x10F000         # vaddr - file offset
HAN2ZEN = 0x160958

R = {n: i for i, n in enumerate("zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra".split())}


class Asm:
    def __init__(self, base):
        self.base, self.code, self.labels, self.fix = base, [], {}, []

    def pc(self):
        return self.base + 4 * len(self.code)

    def label(self, n):
        self.labels[n] = self.pc()

    def emit(self, w):
        self.code.append(w & 0xFFFFFFFF)

    def i(self, op, rs, rt, imm):
        self.emit(op << 26 | R[rs] << 21 | R[rt] << 16 | (imm & 0xFFFF))

    def r(self, rs, rt, rd, sa, fn):
        self.emit(R[rs] << 21 | R[rt] << 16 | R[rd] << 11 | sa << 6 | fn)

    # instructions
    def nop(self): self.emit(0)
    def addiu(self, rt, rs, imm): self.i(9, rs, rt, imm)
    def ori(self, rt, rs, imm): self.i(13, rs, rt, imm)
    def lui(self, rt, imm): self.i(15, "zero", rt, imm)
    def sd(self, rt, off, base): self.i(63, base, rt, off)
    def ld(self, rt, off, base): self.i(55, base, rt, off)
    def lbu(self, rt, off, base): self.i(36, base, rt, off)
    def andi(self, rt, rs, imm): self.i(12, rs, rt, imm)
    def dsrl(self, rd, rt, sa): self.r("zero", rt, rd, sa, 0x3A)
    def sb(self, rt, off, base): self.i(40, base, rt, off)
    def move(self, rd, rs): self.r(rs, "zero", rd, 0, 0x2D)          # daddu
    def dsubu(self, rd, rs, rt): self.r(rs, rt, rd, 0, 0x2F)
    def sll(self, rd, rt, sa): self.r("zero", rt, rd, sa, 0)
    def divu(self, rs, rt): self.r(rs, rt, "zero", 0, 0x1B)
    def mflo(self, rd): self.r("zero", "zero", rd, 0, 0x12)
    def mfhi(self, rd): self.r("zero", "zero", rd, 0, 0x10)
    def addu(self, rd, rs, rt): self.r(rs, rt, rd, 0, 0x21)
    def daddu(self, rd, rs, rt): self.r(rs, rt, rd, 0, 0x2D)
    def mult(self, rs, rt): self.r(rs, rt, "zero", 0, 0x18)
    def dsll(self, rd, rt, sa): self.r("zero", rt, rd, sa, 0x38)
    def dsll32(self, rd, rt, sa): self.r("zero", rt, rd, sa, 0x3C)
    def dsrl32(self, rd, rt, sa): self.r("zero", rt, rd, sa, 0x3E)
    def lw(self, rt, off, base): self.i(35, base, rt, off)
    def j(self, target): self.emit(2 << 26 | (target >> 2) & 0x3FFFFFF)

    def jr(self, rs): self.r(rs, "zero", "zero", 0, 0x08)
    def jal(self, target): self.emit(3 << 26 | (target >> 2) & 0x3FFFFFF)

    def br(self, op, rs, rt, lab):
        self.fix.append((len(self.code), lab))
        self.i(op, rs, rt, 0)

    def beq(self, rs, rt, lab): self.br(4, rs, rt, lab)
    def bne(self, rs, rt, lab): self.br(5, rs, rt, lab)
    def b(self, lab): self.br(4, "zero", "zero", lab)

    def bgez(self, rs, lab):
        self.fix.append((len(self.code), lab))
        self.emit(1 << 26 | R[rs] << 21 | 1 << 16)

    def la(self, rt, lab):  # filled in after layout
        self.fix.append((len(self.code), ("hi", lab)))
        self.lui(rt, 0)
        self.fix.append((len(self.code), ("lo", lab)))
        self.addiu(rt, rt, 0)

    def call(self, target):
        self.jal(target)
        self.nop()

    def finish(self, data):
        for k, (name, s) in enumerate(data):
            self.labels[name] = self.pc() + sum(len(x) for _, x in data[:k])
        blob = b"".join(s for _, s in data)
        for idx, lab in self.fix:
            w = self.code[idx]
            if isinstance(lab, tuple):
                kind, n = lab
                v = self.labels[n]
                part = ((v + 0x8000) >> 16) if kind == "hi" else (v & 0xFFFF)
                self.code[idx] = (w & 0xFFFF0000) | part
            else:
                off = (self.labels[lab] - (self.base + 4 * idx + 4)) >> 2
                self.code[idx] = (w & 0xFFFF0000) | (off & 0xFFFF)
        return b"".join(struct.pack("<I", w) for w in self.code) + blob


def build():
    """Format backwards so all groups, including trillions, get commas.

    The EE has 32-bit unsigned division. Divide a 64-bit magnitude by
    ten in 32/16/16-bit limbs, carrying each remainder to the next limb.
    This also handles the magnitude of the most negative signed value.
    """
    a = Asm(BASE)
    a.addiu("sp", "sp", -0x70)
    a.sd("ra", 0x60, "sp")
    a.sd("s0", 0x58, "sp")
    a.move("s0", "a1")
    # sp+0x50 is just past the final digit. Even with the longest suffix,
    # 19 digits, six commas and the sign, the buffer fits in this frame.
    a.addiu("a1", "sp", 0x50)
    a.addiu("t0", "zero", 1)
    a.beq("a2", "t0", "monthly")
    a.sb("zero", 0, "a1")
    a.addiu("t0", "zero", 2)
    a.bne("a2", "t0", "amount")
    a.nop()
    for label, suffix in [("daily", b"\x81\x5eday"), ("monthly", b"\x81\x5emo")]:
        a.label(label)
        for i, ch in enumerate(suffix):
            a.addiu("t0", "zero", ch)
            a.sb("t0", i, "a1")
        a.b("amount")
        a.sb("zero", len(suffix), "a1")

    a.label("amount")
    a.bgez("a0", "positive")
    a.move("t1", "a0")
    a.dsubu("t1", "zero", "t1")
    a.label("positive")
    a.addiu("t0", "zero", 10)
    a.label("group")
    a.addiu("t7", "zero", 3)
    a.label("digit")
    a.dsrl32("t2", "t1", 0)
    a.divu("t2", "t0")
    a.dsrl("t3", "t1", 16)
    a.andi("t3", "t3", 0xffff)
    a.mflo("t4")
    a.mfhi("t2")
    a.sll("t2", "t2", 16)
    a.addu("t3", "t2", "t3")
    a.divu("t3", "t0")
    a.dsll32("t4", "t4", 0)
    a.andi("t1", "t1", 0xffff)
    a.mflo("t5")
    a.mfhi("t2")
    a.sll("t2", "t2", 16)
    a.addu("t1", "t2", "t1")
    a.divu("t1", "t0")
    a.dsll("t5", "t5", 16)
    a.daddu("t4", "t4", "t5")
    a.mflo("t1")
    a.mfhi("t2")
    a.daddu("t1", "t1", "t4")
    a.addiu("t2", "t2", ord("0"))
    a.addiu("a1", "a1", -1)
    a.sb("t2", 0, "a1")
    a.beq("t1", "zero", "prefix")
    a.addiu("t7", "t7", -1)
    a.bne("t7", "zero", "digit")
    a.addiu("t2", "zero", ord(","))
    a.addiu("a1", "a1", -1)
    a.b("group")
    a.sb("t2", 0, "a1")

    a.label("prefix")
    a.addiu("a1", "a1", -2)
    a.addiu("t2", "zero", 0x81)
    a.sb("t2", 0, "a1")
    a.addiu("t2", "zero", 0x8f)
    a.bgez("a0", "convert")
    a.sb("t2", 1, "a1")
    a.addiu("a1", "a1", -1)
    a.addiu("t2", "zero", ord("-"))
    a.sb("t2", 0, "a1")
    a.label("convert")
    a.jal(HAN2ZEN)
    a.move("a0", "s0")
    a.move("v0", "s0")
    a.ld("s0", 0x58, "sp")
    a.ld("ra", 0x60, "sp")
    a.jr("ra")
    a.addiu("sp", "sp", 0x70)
    blob = a.finish([])
    if BASE + len(blob) > NARROW:
        raise ValueError("Currency formatter overlaps the HUD helper")
    return blob


DRAW = 0x1BB910
H1 = 0x112B18
WINDOW = 0x112AA8
NARROW = 0x144990


def narrow_amount():
    """a0 is the HUD buffer and a1 is the original two-line option.

    Only the temporary string changes. The converter emitted ￥, digits, ，
    and possibly －, all two-byte glyphs. For 13+ cells, use alternate codes
    at +0x1000. Where the game reserved two lines, longer values may also
    wrap immediately after a comma, keeping the last nine digits together.
    """
    a = Asm(NARROW)
    a.lbu("t0", 24, "a0")
    a.move("t1", "a0")
    a.beq("t0", "zero", "done")
    a.lbu("t0", 0, "t1")
    a.label("narrow")
    a.addiu("t0", "t0", 0x10)
    a.sb("t0", 0, "t1")
    a.lbu("t0", 2, "t1")
    a.bne("t0", "zero", "narrow")
    a.addiu("t1", "t1", 2)
    a.addiu("t0", "zero", 1)
    a.bne("a1", "t0", "done")
    a.dsubu("t0", "t1", "a0")
    a.i(11, "t0", "t0", 33)  # sltiu t0, t0, 33 (at most 16 cells)
    a.bne("t0", "zero", "done")
    a.addiu("t2", "t1", -22)
    # Make room for the two ASCII bytes of /n. Copy the NUL as well.
    a.label("shift")
    a.lbu("t0", 0, "t1")
    a.sb("t0", 2, "t1")
    a.bne("t1", "t2", "shift")
    a.addiu("t1", "t1", -1)
    a.addiu("t0", "zero", ord("/"))
    a.sb("t0", 0, "t2")
    a.addiu("t0", "zero", ord("n"))
    a.sb("t0", 1, "t2")
    a.label("done")
    a.jr("ra")
    a.nop()
    blob = a.finish([])
    if NARROW + len(blob) > END:
        raise ValueError("HUD helper overlaps the next function")
    return blob


def money_window():
    """Reuse the 0x70-byte drawing frame with space for the full amount."""
    a = Asm(WINDOW)
    a.addiu("sp", "sp", -0x70)
    a.sd("ra", 0x60, "sp")
    a.sd("s3", 0x48, "sp")
    a.sd("t0", 0x50, "sp")
    a.addiu("t1", "zero", -1)
    # As in the original, any -1 coordinate keeps the current cursor.
    a.beq("a0", "t1", "format")
    a.move("s3", "a3")
    a.beq("a1", "t1", "format")
    a.nop()
    a.beq("a2", "t1", "format")
    a.nop()
    a.call(0x1BE018)
    a.label("format")
    a.sb("zero", 24, "sp")  # shorter strings won't touch this byte
    a.move("a0", "s3")
    a.move("a1", "sp")
    a.jal(BASE)
    a.move("a2", "zero")
    a.lbu("a1", 0x50, "sp")
    a.jal(NARROW)
    a.move("a0", "sp")
    a.jal(DRAW)
    a.move("a0", "sp")
    a.ld("s3", 0x48, "sp")
    a.ld("ra", 0x60, "sp")
    a.jr("ra")
    a.addiu("sp", "sp", 0x70)
    assert a.pc() <= H1
    return a.finish([])



def helper():
    """Draw params[1]*10000 + params[0] (an amount counted in 10,000 yen) as ¥ text."""
    a = Asm(H1)
    a.addiu("sp", "sp", -0x50)
    a.sd("ra", 0x48, "sp")
    a.lui("t0", 0x42)
    a.addiu("t0", "t0", -0xEA8)
    a.lw("t1", 4, "t0")
    a.lw("t2", 0, "t0")
    a.addiu("t3", "zero", 10000)
    a.mult("t1", "t3")
    a.nop()
    a.nop()
    a.mflo("t1")
    a.addu("a0", "t1", "t2")         # reconstruct the signed 32-bit input to div
    a.dsll("t4", "a0", 13)           # x 10000 = 8192 + 1024 + 512 + 256 + 16
    for sh in (10, 9, 8, 4):
        a.dsll("t5", "a0", sh)
        a.daddu("t4", "t4", "t5")
    a.move("a0", "t4")
    a.move("a1", "sp")
    a.sb("zero", 24, "sp")
    a.jal(BASE)
    a.move("a2", "zero")
    # The Dome and Capitol each cost ¥10,000,000,000 in Building Info.
    a.move("a1", "zero")
    a.jal(NARROW)
    a.move("a0", "sp")
    a.jal(DRAW)
    a.move("a0", "sp")
    a.ld("ra", 0x48, "sp")
    a.jr("ra")
    a.addiu("sp", "sp", 0x50)
    blob = a.finish([])
    assert a.pc() <= 0x112BA0  # c3_pad.STUBS
    return blob


def call_site(at, tail):
    """Replace a 億/万 drawing branch with a call to the helper, then the given tail instructions."""
    a = Asm(at)
    a.jal(H1)
    a.nop()
    tail(a)
    return a.finish([])


def patch(elf):
    o = BASE - DELTA
    old = struct.unpack_from("<I", elf, o)[0]
    assert old == 0x27BDFEB0, hex(old)   # addiu sp, sp, -0x150
    blob = build()
    elf[o:o + len(blob)] = blob
    elf[o + len(blob):END - DELTA] = b"\0" * (END - BASE - len(blob))

    def put(vaddr, data, expect):
        f = vaddr - DELTA
        assert struct.unpack_from("<I", elf, f)[0] == expect, (hex(vaddr), hex(struct.unpack_from("<I", elf, f)[0]))
        elf[f:f + len(data)] = data

    compact = narrow_amount()
    elf[NARROW - DELTA:NARROW - DELTA + len(compact)] = compact
    put(WINDOW, money_window(), 0x27BDFF90)
    # The original HUD passed the two-line flag only above +99,999,999.
    # Always allow the second line here, including for debts. Other panels
    # keep their own flags. Short amounts still use the one-line path.
    put(0x113e38, struct.pack("<I", 0x10000005), 0x14400005)
    h = helper()  # lands in the now unused tail of the old funds display code
    elf[H1 - DELTA:H1 - DELTA + len(h)] = h

    def t1(a):  # 0x1161ac: continue at 0x1161ec with a1 = 0x146
        a.labels["k"] = 0x1161EC
        a.b("k")
        a.addiu("a1", "zero", 0x146)

    def t2(a):  # 0x11626c: continue at 0x1162ac with a0 = 0x250000
        a.labels["k"] = 0x1162AC
        a.b("k")
        a.lui("a0", 0x25)

    def t3(a):  # 0x11ca64: return from the small draw function
        a.ld("s0", 0, "sp")
        a.ld("ra", 8, "sp")
        a.jr("ra")
        a.addiu("sp", "sp", 0x10)

    put(0x1161A4, call_site(0x1161A4, t1), 0x8E020004)   # lw v0, 4(s0)
    put(0x116264, call_site(0x116264, t2), 0x8E020004)
    put(0x11CA5C, call_site(0x11CA5C, t3), 0x3C040052)   # lui a0, 0x52
    return len(blob)


if __name__ == "__main__":
    print(len(build()), "bytes of", END - BASE)
