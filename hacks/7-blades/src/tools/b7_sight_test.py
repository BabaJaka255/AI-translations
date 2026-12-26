"""Exercise the Japanese sight gate and capture calls to its polygon renderer.

Run with 64-bit Python and unicorn 2.1.4, passing the modified SLPM_650.08 ELF.
"""
from pathlib import Path
import struct
import sys
import unittest

from unicorn import Uc, UC_ARCH_MIPS, UC_HOOK_CODE, UC_MODE_MIPS64, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import (UC_MIPS_REG_0, UC_MIPS_REG_GP, UC_MIPS_REG_PC,
                                UC_MIPS_REG_RA, UC_MIPS_REG_SP)


class SightTest(unittest.TestCase):
    def word(self, addr, value):
        self.cpu.mem_write(addr, struct.pack('<I', value))

    def setUp(self):
        cpu = self.cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS64 | UC_MODE_LITTLE_ENDIAN)
        cpu.mem_map(0, 0x1000000)
        elf = Path(sys.argv[1]).read_bytes()
        ph = struct.unpack_from('<I', elf, 28)[0]
        for i in range(2):
            _, off, va, _, size = struct.unpack_from('<5I', elf, ph + 32*i)
            cpu.mem_write(va, elf[off:off + size])
        cpu.reg_write(UC_MIPS_REG_GP, 0x4f4df0)
        self.word(0x4f0dd4, 0x900000)  # synthetic player
        # Stub the unrelated overlay and return an advanced packet pointer
        # from the polygon call. The two native packet accessors run normally.
        for addr, delay in [(0x3b37f8, 0), (0x3994d0, 0x24820010)]:
            self.word(addr, 0x03e00008)
            self.word(addr + 4, delay)
        cpu.hook_add(UC_HOOK_CODE, self.capture, begin=0x3994d0, end=0x3994d0)

    def capture(self, cpu, addr, size, data):
        packet, v, c, uv, n, z, flags = [cpu.reg_read(UC_MIPS_REG_0+i) for i in range(4, 11)]
        self.assertEqual(packet, 0xa00000 + 16*len(self.calls))
        self.assertIn(n, (4, 8, 50))
        self.assertEqual(z, 0xfffffe)
        self.assertEqual(flags, 64 if n == 50 else 65)
        self.assertEqual(cpu.mem_read(uv, n*8), bytes(n*8))
        vertices = list(struct.iter_unpack('<ff', cpu.mem_read(v, n*8)))
        color, = struct.unpack('<I', cpu.mem_read(c, 4))
        self.assertEqual(cpu.mem_read(c, n*4), struct.pack('<I', color)*n)
        self.calls.append((vertices, color))

    def draw(self, callback, flags):
        cpu = self.cpu
        self.calls = []
        self.word(0x900068, callback)
        self.word(0x4b8b20, flags)
        self.word(0x532d70, 0xa00000)
        cpu.reg_write(UC_MIPS_REG_SP, 0x800000)
        cpu.reg_write(UC_MIPS_REG_RA, 0x990000)
        cpu.emu_start(0x3b4148, 0x990000, count=2000)
        self.assertEqual(cpu.reg_read(UC_MIPS_REG_PC), 0x990000)
        self.assertEqual(cpu.reg_read(UC_MIPS_REG_SP), 0x800000)
        pointer, = struct.unpack('<I', cpu.mem_read(0x532d70, 4))
        self.assertEqual(pointer, 0xa00000 + 16*len(self.calls))
        return self.calls

    def test_visibility_and_pulse(self):
        yuri = 0x2cc150
        self.assertFalse(self.draw(0, 0x80))
        self.assertFalse(self.draw(yuri, 0))
        for i in range(64):
            calls = self.draw(yuri, 0x80)
            self.assertEqual([len(v) for v, _ in calls], [50, 4, 4, 4, 4, 8])
            ring = calls[0][0]
            self.assertEqual(ring[:2], ring[-2:])
            for j, (x, y) in enumerate(ring):
                self.assertAlmostEqual((x-320)**2 + (y-232)**2, (19+2*(j%2))**2, delta=.01)
            for vertices, color in calls[:-1]:
                self.assertEqual(color, 0x6000ff00)
            dot, color = calls[-1]
            self.assertEqual(tuple(sum(axis)/8 for axis in zip(*dot)), (320, 232))
            self.assertEqual(color, ((128-min(i, 63-i)) << 24) | 0xc02020)
        self.assertFalse(self.draw(yuri, 0))


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1])
