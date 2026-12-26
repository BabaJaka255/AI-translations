"""Check the 2A patch against the original European executable."""
import sys
import struct

from b7_pal60 import Iso, BOOT
import b7_pal60_2a as stage


def exercise_loop(word, countdown, near, random_value):
    """Execute the schedule including delay slots and the live pointer at its join."""
    regs = [0] * 32
    memory = {0xce78: countdown, 0xce80: 9}
    pc, next_pc = 0x30388c, 0x303890
    hi = None
    drop = False
    for _ in range(64):
        if pc == 0x303940:
            # Original spawn code finishes at LUI v0,0x54.
            drop = True
            pc, next_pc = 0x303a04, 0x303a08
        if pc == 0x303a08:
            assert word(0x303a10) == 0x2457d790  # addiu s7,v0,-0x2870
            assert word(0x303a24) == 0x26f60004  # addiu s6,s7,4
            base = (regs[2] - 0x2870) & 0xffffffff
            return memory[0xce78], memory[0xce80], drop, base
        if pc == 0x3d5a68:
            regs[2] = random_value
            pc, next_pc = regs[31], regs[31] + 4
            continue
        ins = word(pc)
        op, rs, rt = ins >> 26, (ins >> 21) & 31, (ins >> 16) & 31
        rd, imm = (ins >> 11) & 31, ins & 0xffff
        signed = (imm ^ 0x8000) - 0x8000
        after = next_pc + 4
        if ins in (0, 0x44810000, 0x4600b036):
            # Supply both results of the unchanged 100-unit radius test.
            pass
        elif op in (33, 35, 37):
            assert rs == 28
            regs[rt] = memory[imm]
        elif op in (41, 43):
            assert rs == 28
            memory[imm] = regs[rt]
        elif op == 9:
            regs[rt] = regs[rs] + signed
        elif op in (10, 11):
            regs[rt] = int(regs[rs] < signed)
        elif op == 15:
            regs[rt] = imm << 16
        elif op == 0 and ins & 63 == 0:
            regs[rd] = regs[rt] << ((ins >> 6) & 31)
        elif op == 0 and ins & 63 == 33:
            regs[rd] = regs[rs] + regs[rt]
        elif op == 0 and ins & 63 in (26, 27):
            assert regs[rs] >= 0 and regs[rt] > 0
            hi = regs[rs] % regs[rt]
        elif op == 0 and ins & 63 == 16:
            regs[rd] = hi
        elif op == 3:
            regs[31] = pc + 8
            after = (ins & 0x3ffffff) << 2
        elif op in (4, 5, 7) or ins >> 16 == 0x4500:
            taken = {4: regs[rs] == regs[rt], 5: regs[rs] != regs[rt],
                     7: regs[rs] > 0, 17: not near}[op]
            if taken:
                after = pc + 4 + 4 * signed
        else:
            raise AssertionError(f'Unexpected instruction {ins:#x} at {pc:#x}')
        regs[0] = 0
        pc, next_pc = next_pc, after
    raise AssertionError('Projectile loop not reached')


def test(original):
    image = bytearray(original)
    stage.apply(image)

    def word(a):
        return struct.unpack_from('<I', image, a - stage.BASE)[0]

    def imm(a):
        return word(a) & 0xffff

    def target(a):
        return a + 4 + 4 * imm(a)

    assert target(0x303898) == 0x3038c4
    assert target(0x3038d4) == 0x3038f4
    assert target(0x3038e0) == target(0x3038ec) == 0x303900
    assert target(0x303908) == 0x303a04
    assert target(0x303930) == 0x303a08
    assert word(0x303a04) == word(0x303934) == 0x3c020054
    cap = imm(0x304f14)
    assert cap == imm(0x3038e8) == 199
    assert imm(0x3038dc) == imm(0x303904) == cap + 1
    assert imm(0x303130) == imm(0x2e7314) + 1 == cap * 2
    assert imm(0x3034f4) == 901
    assert imm(0x3033cc) == imm(0x304f18) + 1 == 30
    assert word(0x30390c) == 0x00021880 and word(0x303910) == 0x00621021
    assert word(0x30391c) == 0x0043001b and word(0x303928) == 0x1010
    drops = [n for n in range(cap, 0, -1)
             if (5*n + imm(0x303914)) % imm(0x303918) < imm(0x30392c)]
    assert drops == [round(n*6/5) for n in range(160, 0, -8)]
    # Iterate through every reachable countdown and RNG residue, both
    # inside and outside the radius. A correct spawn schedule alone missed
    # RC4's wrong base register on the long branch after the first volley.
    for near in (False, True):
        for old in range(2, 4680):
            n = min(199, old - 1) if near else old - 1
            assert exercise_loop(word, old, near, 0) == (
                n, 0 if near else 10, n in drops, 0x53d790)
        for rand in range(3600):
            n = 199 if near else 1080 + rand
            assert exercise_loop(word, 1, near, rand) == (
                n, 0 if near else 10, False, 0x53d790)

    def rc4(pc):
        return 0x1060003f if pc == 0x303908 else word(pc)

    assert exercise_loop(rc4, 1, False, 3200)[3] == 0xffffe848
    assert exercise_loop(rc4, 4280, False, 0)[3] == 0xffffe847
    for n in range(3600):
        pal = int(900 + n * 5 / 6)
        converted = imm(0x3038bc) + n % imm(0x3038a8)
        assert abs(5 * converted - 6 * pal) <= 6
    for a in (0x303898, 0x2e7314, 0x51a93c, 0x304f18):
        bad = bytearray(original)
        bad[a-stage.BASE] ^= 1
        before = bytes(bad)
        try:
            stage.apply(bad)
        except ValueError:
            assert bad == before
        else:
            raise AssertionError('2A signature failure')


if __name__ == '__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('2A schedule, 16,556 projectile pointer paths and guard checks passed')
