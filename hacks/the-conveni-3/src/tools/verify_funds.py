"""Run the patched funds display in a MIPS64 harness using Unicorn 2.1.4.

Uses the program's half-width converter and the patched instructions. Only the
position setter and renderer are intercepted at their entry points.
"""
from pathlib import Path
import random
import struct
import sys
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS64, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import (UC_MIPS_REG_A0 as A0, UC_MIPS_REG_A1 as A1, UC_MIPS_REG_A2 as A2,
                                UC_MIPS_REG_A3 as A3, UC_MIPS_REG_T0 as T0, UC_MIPS_REG_V0 as V0,
                                UC_MIPS_REG_S0 as S0, UC_MIPS_REG_SP as SP, UC_MIPS_REG_RA as RA,
                                UC_MIPS_REG_PC as PC)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'toolkit'))
from rhtk import ps2
import c3_yen as yen
from c3_records import MAP_LABELS
from c3_glyphs import NARROW_OFFSET

END = 0x48000
STACK = 0x90000
POS = 0x1be018


def test(elf):
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS64 | UC_MODE_LITTLE_ENDIAN)
    u.mem_map(0x10000, 0x570000)
    u.mem_write(yen.DELTA, elf)
    draws, positions = [], []

    def string(addr):
        return bytes(u.mem_read(addr, 96)).split(b'\0', 1)[0]

    def intercept(cpu, addr, size, userdata):
        a, b, c = (cpu.reg_read(reg) for reg in (A0, A1, A2))
        if addr == POS:
            positions.append((a, b, c))
        elif addr == yen.DRAW:
            draws.append(string(a))
        cpu.reg_write(PC, cpu.reg_read(RA))

    for addr in (POS, yen.DRAW):
        u.hook_add(UC_HOOK_CODE, intercept, begin=addr, end=addr)

    def run(amount, xyz, two_lines=True):
        draws.clear()
        positions.clear()
        protected = {S0 + i: 0x5500 + i for i in range(8)}
        protected.update({SP: STACK, RA: END})
        args = {A0: xyz[0], A1: xyz[1], A2: xyz[2], A3: amount, T0: int(two_lines)}
        u.mem_write(STACK - 0x400, b'\xcc' * 0x420)
        for reg, value in {**protected, **args}.items():
            u.reg_write(reg, value & 0xffffffffffffffff)
        u.emu_start(yen.WINDOW, END, count=20000)
        assert u.reg_read(PC) == END, hex(u.reg_read(PC))
        assert all(u.reg_read(r) == v for r, v in protected.items())
        assert bytes(u.mem_read(STACK, 32)) == b'\xcc' * 32
        assert positions == ([] if -1 in xyz else [xyz])
        label = ('－' if amount < 0 else '') + '￥' + f'{abs(amount):,}'.translate(
            str.maketrans('0123456789,', '０１２３４５６７８９，'))
        extra = NARROW_OFFSET if len(label) >= 13 else 0
        expected = b''.join(struct.pack('>H', int.from_bytes(c.encode('cp932'), 'big') + extra) for c in label)
        for flag, suffix in enumerate(('', '／ｍｏ', '／ｄａｙ')):
            out = 0x80000
            u.mem_write(out - 4, b'\xcc' * 72)
            for r, v in ((A0, amount), (A1, out), (A2, flag), (RA, END)):
                u.reg_write(r, v & 0xffffffffffffffff)
            u.emu_start(yen.BASE, END, count=20000)
            assert u.reg_read(PC) == END and u.reg_read(V0) == out and u.reg_read(SP) == STACK
            assert all(u.reg_read(r) == v for r, v in protected.items())
            assert string(out) == (label + suffix).encode('cp932'), (amount, flag, string(out))
            assert bytes(u.mem_read(out - 4, 4)) == b'\xcc' * 4 and bytes(u.mem_read(out + 64, 4)) == b'\xcc' * 4
        if two_lines and len(label) > 16:
            expected = expected[:-22] + b'/n' + expected[-22:]
        assert draws == [expected], (amount, draws, expected)
        if two_lines and -1 not in xyz:
            # Exercise the actual HUD caller too. The original branch enabled
            # the wide display only for positive balances over 99,999,999.
            draws.clear()
            positions.clear()
            u.reg_write(S0, 0x70000 + 0x2b8)
            u.mem_write(0x70000, struct.pack('<q', amount))
            u.emu_start(0x113e28, 0x116528, count=20000)
            assert u.reg_read(PC) == 0x116528 and u.reg_read(SP) == STACK
            assert u.reg_read(S0) == 0x70000 + 0x2b8
            assert positions == [xyz] and draws == [expected], (amount, positions, draws)

    cases = [0, 123456789, 1234567890, 25000000000]
    for n in range(1, 19):
        cases.extend([10**n - 1, 10**n, 10**n + 1])
    signed = sorted(set(cases + [-x for x in cases] + [-(2**63), 2**63 - 1]))
    for value in signed:
        run(value, (490, 99, 0xf447))
    rng = random.Random(62322)
    for _ in range(100):
        run(rng.randrange(-(2**63), 2**63), (490, 99, 0xf447), two_lines=False)
    for coords in [(-1, 0, 0), (0, -1, 0), (0, 0, -1), (-1, -1, -1)]:
        run(10000000000, coords)
    # Building and land prices. The game multiplies these fields by
    # 100, then passes the quotient and remainder from division by 10000.
    prices = set()
    for off in MAP_LABELS:
        prices.update(struct.unpack_from('<2i', elf, off + 0x7c))
    for base in prices:
        draws.clear()
        hi, lo = divmod(base * 100, 10000)
        u.mem_write(0x41f158, struct.pack('<ii', lo, hi))
        u.mem_write(STACK - 0x200, b'\xcc' * 0x200)
        u.reg_write(RA, END)
        u.emu_start(yen.H1, END, count=20000)
        assert u.reg_read(PC) == END and u.reg_read(SP) == STACK
        label = '￥' + f'{base * 1000000:,}'.translate(str.maketrans('0123456789,', '０１２３４５６７８９，'))
        extra = NARROW_OFFSET if len(label) >= 13 else 0
        expected = b''.join(struct.pack('>H', int.from_bytes(c.encode('cp932'), 'big') + extra) for c in label)
        assert draws == [expected], (base, draws)
    print(f'{len(prices)} building and land prices passed')
    print(f'{len(signed)} boundary balances through the HUD caller, 100 single-line balances, '
          'all three suffix modes and four cursor checks passed')


if __name__ == '__main__':
    with ps2.Iso(sys.argv[1]) as iso:
        test(iso.read_file('SLPM_623.22'))
