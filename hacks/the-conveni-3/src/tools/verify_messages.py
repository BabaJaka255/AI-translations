"""Test dialog scanning, Daily Report copying and phone art selection on a built ISO.

Only the glyph-width routine is stubbed. Inspect the exact bytes passed to it,
the allocated line count, the reported maximum and the ends of both buffers.
Requires Unicorn 2.1.4. Run with Python assertions enabled.
"""
import json
from pathlib import Path
import re
import sys

from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS64, UC_MODE_LITTLE_ENDIAN, UC_HOOK_CODE
from unicorn.mips_const import UC_CPU_MIPS64_MIPS64R2_GENERIC
from unicorn.mips_const import (UC_MIPS_REG_A0 as A0, UC_MIPS_REG_A1 as A1, UC_MIPS_REG_RA as RA,
                                UC_MIPS_REG_SP as SP, UC_MIPS_REG_V0 as V0, UC_MIPS_REG_PC as PC,
                                UC_MIPS_REG_S0 as S0, UC_MIPS_REG_S1 as S1, UC_MIPS_REG_S2 as S2,
                                UC_MIPS_REG_S3 as S3, UC_MIPS_REG_S4 as S4, UC_MIPS_REG_S5 as S5,
                                UC_MIPS_REG_S6 as S6, UC_MIPS_REG_S7 as S7)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'toolkit'))
from rhtk import ps2
from c3pac import MemberSums, pac_read, lzs_decompress
import c3_records

DELTA, END, WIDTH = 0x10f000, 0x48000, 0x1be1d8
SRC, DST, STACK = 0x50000, 0x60000, 0x90000
SCANNERS = ((0x166cb8, 0x166d5c, 32), (0x166ef0, 0x166f94, 16), (0x169770, 0x169814, 0))
BREAK = re.compile(rb'/[nN]')


def check(elf, messages):
    cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS64 | UC_MODE_LITTLE_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_MIPS64_MIPS64R2_GENERIC)  # DADDU and MOVN
    cpu.mem_map(0x10000, 0x570000)
    cpu.mem_write(DELTA, elf)
    lines = []

    def measure(u, addr, size, data):
        value = bytes(u.mem_read(u.reg_read(A0), 256)).split(b'\0', 1)[0]
        lines.append(value)
        u.reg_write(V0, len(value))
        u.reg_write(PC, u.reg_read(RA))

    cpu.hook_add(UC_HOOK_CODE, measure, begin=WIDTH, end=WIDTH)
    for name, msg in messages:
        parts = BREAK.split(msg)
        if parts[-1] == b'':
            parts.pop()  # An explicit final break closes the last line.
        assert parts and max(map(len, parts)) < 255, name
        # Put nonzero bytes AFTER the NUL. A two-byte overread used to
        # continue into the next field when the last character was ASCII.
        source = msg + b'\0' + b'XYZ' + b'\0\0'
        cpu.mem_write(SRC, source)
        for start, end, extra in SCANNERS:
            lines.clear()
            buf = STACK + extra
            cpu.mem_write(buf - 4, b'\xcc' * 264)
            for r, val in ((A0, msg[0]), (SP, STACK), (S0, SRC), (S1, buf), (S2, 0),
                           (S3, 0), (S4, 78), (S5, 47), (S6, buf), (S7, buf)):
                cpu.reg_write(r, val)
            cpu.emu_start(start, end, count=20000)
            assert cpu.reg_read(PC) == end, name
            assert lines == parts, (name, hex(start), lines, parts)
            assert cpu.reg_read(S2) == max(map(len, parts)), name
            assert cpu.reg_read(S3) == len(parts) and cpu.reg_read(S0) == SRC + len(msg), name
            assert cpu.mem_read(buf - 4, 4) == cpu.mem_read(buf + 256, 4) == b'\xcc' * 4

        expected = BREAK.sub(lambda _: b'\x88\x9f', msg) + b'\0'
        for out in (DST, SRC):
            cpu.mem_write(out - 1, b'\xcc' + (source if out == SRC else b'\xcc' * len(source)))
            before = bytes(cpu.mem_read(out, len(source)))
            for r, val in ((A0, out), (A1, SRC), (RA, END)):
                cpu.reg_write(r, val)
            cpu.emu_start(0x1be3e0, END, count=20000)
            assert cpu.reg_read(PC) == END and cpu.mem_read(out - 1, 1) == b'\xcc', name
            assert cpu.mem_read(out, len(source)) == expected + before[len(expected):], name
    print(f'{len(messages)} samples passed all three dialog scanners and both report copy modes')


def check_phone(elf, names):
    """The generic LAWSON Pass image is a numbered placeholder on the disc."""
    cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS64 | UC_MODE_LITTLE_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_MIPS64_MIPS64R2_GENERIC)
    cpu.mem_map(0x10000, 0x570000)
    cpu.mem_write(DELTA, elf)
    cpu.reg_write(SP, STACK)
    # The random picker calls a separate eligibility function for each event.
    gate = int.from_bytes(cpu.mem_read(0x35a208 + 25 * 4, 4), 'little')
    assert gate == 0x18f5a8
    template = bytes(cpu.mem_read(0x538b80, 17))
    assert template == b'event%02d000.ext\0'
    assert int.from_bytes(cpu.mem_read(0x19d8d8, 4), 'little') == 0x26060032  # a2 = s0 + 50
    seen = set()
    for chain in range(5):
        cpu.mem_write(0x2a2db5, bytes([chain]))
        for year in (1, 2, 3):
            cpu.mem_write(0x316f28, year.to_bytes(4, 'little'))
            cpu.reg_write(RA, END)
            cpu.emu_start(gate, END, count=32)
            assert cpu.reg_read(PC) == END
            assert cpu.reg_read(V0) == (chain == 2 and year >= 2), (chain, year)
        for index in range(26):
            # Start immediately after sprintf, stop before debug logging.
            cpu.mem_write(STACK, template % (50 + index))
            cpu.reg_write(S0, index)
            cpu.emu_start(0x19d8dc, 0x1a6910, count=32)
            assert cpu.reg_read(PC) == 0x1a6910
            filename = bytes(cpu.mem_read(STACK, 15))
            assert filename[-1] == 0 and filename[:-1] in names, (chain, index, filename)
            use_lawson = chain == 2 and index not in (0, 7, 10, 23)
            expected = b'event%02d%d00.ext\0' % (50 + index, 2 if use_lawson else 0)
            assert filename == expected, (chain, index, filename, expected)
            if index == 25 and chain != 2:
                continue  # the eligibility check above prevents this combination
            seen.add(filename[:-1])
    assert seen == set(names[173:221]) - {b'event75000.ext'}
    print('130 phone image selections and 15 LAWSON Pass eligibility cases passed')


def main():
    if not __debug__:
        sys.exit('Run without -O or PYTHONOPTIMIZE')
    with ps2.Iso(sys.argv[1]) as iso:
        elf = iso.read_file('SLPM_623.22')
        cn3 = pac_read(iso.read_file('PAC/CN3.PAC'))
        check_phone(elf, MemberSums(elf, 'ONETEX', iso.read_file('ONETEX.PAC')).names)
    # Include even and odd breaks, repeated breaks and odd-length final lines.
    messages = [('odd', b'A/nBC/NDE F'), ('empty line', b'AB/n/nC'), ('single', b'A'),
                ('kana', 'あ い/nうえ お'.encode('cp932')), ('space', b'A /nB /nC ')]
    block = json.loads((ROOT / 'script/elf.json').read_text('utf-8'))
    for e in block['entries']:
        if e.get('skip') or not e.get('en'):
            continue
        off = int(e['offset'], 16)
        raw = elf[off:elf.index(b'\0', off)]
        if BREAK.search(raw) and b'/' not in BREAK.sub(b'', raw) and len(raw) < 255:
            messages.append((f"ELF #{e['id']}", raw))
    # The two scenario variants use different report templates.
    for m in (0, 23):
        raw = lzs_decompress(cn3[m]) if cn3[m].startswith(b'LZS\0') else cn3[m]
        for off, size, role in c3_records.fields(m):
            if role == 'report':
                msg = raw[off:off + size].split(b'\0', 1)[0]
                if msg:
                    messages.append((f"CN3 {m}:{off:#x}", msg))
    check(elf, messages)


if __name__ == '__main__':
    main()
