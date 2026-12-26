"""Exercise the patched clock instructions and both pass markers off-disc."""
from fractions import Fraction
import struct
import sys

from b7_pal60 import Iso, BOOT
import b7_pal60_disc as disc
from b7_pal60_phase import BASE, BLOCKS, PARTICLES, OPERANDS, apply


def test(original):
    game = disc.boot_image(original)

    def word(a):
        return struct.unpack_from('<I', game, a - BASE)[0]

    def target(a):
        return a + 4 + 4*struct.unpack_from('<h', game, a - BASE)[0]

    assert word(0x3b5430) == 0xa380c998
    assert [word(a) for a in range(0x3b5688,0x3b5698,4)] == [
         0x24020001, 0xa382c998, 0x03e00008, 0x27bd0060]
    assert word(0x3a9580) >> 16 == 0x1440 and target(0x3a9580) == 0x3a9708
    assert word(0x3a96e4) == 0xaf82c8ec
    assert [word(a) for a in range(0x3a9718,0x3a9728,4)] == [
        0xdfbf0010, 0xdfb00000, 0x03e00008, 0x27bd0020]

    def clock(current, delivered, flags, marker):
        # Execute just the new leaf of the EE clock, including delay slots.
        pc = target(0x3a9580) if flags & 1 else 0x3a96e8
        branch = None
        r = [0]*32
        r[16], r[2] = flags, current if not flags & 1 else 1
        mem = {0xc8e8:delivered, 0xc998:marker, 0xc8fc:flags}
        for _ in range(20):
            if pc == 0x3a9718:
                assert branch is None and mem[0xc998] == 0
                return mem[0xc8e8], mem[0xc8fc]
            ins = word(pc)
            op, rs, rt, rd, imm = ins>>26, ins>>21&31, ins>>16&31, ins>>11&31, ins&65535
            nxt, branch = branch or pc + 4, None
            if op in (35,36):
                assert rs == 28
                r[rt] = mem[imm]
            elif op in (40,43):
                assert rs == 28 and imm in mem
                mem[imm] = r[rt]
            elif op == 4:
                if r[rs] == r[rt]:
                    branch = target(pc)
            elif op == 9:
                r[rt] = r[rs] + ((imm ^ 32768)-32768)
            elif op == 13:
                r[rt] = r[rs] | imm
            elif op == 0 and ins&63 == 11:
                if r[rt]:
                    r[rd] = r[rs]
            elif op == 0 and ins&63 == 36:
                r[rd] = r[rs] & r[rt]
            else:
                raise ValueError(hex(ins))
            pc = nxt
        raise AssertionError('Clock did not exit')

    for marker in (0,1):
        for flags in range(32):
            for n in (15,16):
                advance = not marker and n != 15 and not flags & 1
                expected = (n, (flags|4)&~8) if advance else (15, flags&~4)
                assert clock(n,15,flags,marker) == expected

    for start in (Fraction(0),Fraction(1,6),Fraction(1,2),Fraction(5,6)):
        time = start
        delivered = pulses = 0
        for i in range(1200):
            for marker in (0,1):
                paused = 350 <= i < 410
                speed = 0 if paused or 180 <= i < 190 else 1
                divisor = (i%7)+1 if 50 <= i < 80 else 1
                time += Fraction(speed,2*divisor)
                delivered, flags = clock(int(time),delivered,int(paused),marker)
                pulses += bool(flags & 4)
                assert not (flags & 4 and (marker or paused))
                assert pulses == delivered and 0 <= int(time)-pulses <= 1
                if not marker and not paused:
                    assert int(time) == delivered
    for addr, _, value in OPERANDS:
        assert word(addr) & 65535 == value
    for addr, _, _, value in PARTICLES:
        assert word(addr) == value
    for addr, *_ in (*BLOCKS,*PARTICLES,*OPERANDS):
        altered = bytearray(original)
        altered[addr - BASE] ^= 1
        before = bytes(altered)
        try:
            apply(altered)
        except ValueError:
            assert altered == before
        else:
            raise AssertionError(hex(addr))


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('Clock delivery, pause, standalone calls, operands and guards passed')
