"""Independent inventory of immediate text calls in the active CD overlays.

Count actual print stubs, not arbitrary byte pairs that look like addresses.
This does not trace runtime-computed pointers (animals, catches or suffixes).
Offsets are measured in the first copy's 2048-byte payloads.
"""
import re

OVERLAYS = (10, 14, 18, 22, 26, 30, 34, 58, 82, 106, 990)


def immediate(disc):
    """Yield (overlay sector, CPU address of load, payload offset of string)."""
    for s in OVERLAYS:
        origin, size = (0xA000, 0x4000) if s == 58 else (0x8000, 0x2000)
        bank = disc[s*2048:s*2048+size]
        calls = {origin + m.start() for m in re.finditer(
            rb'\x86\x13\x84\x12\x20(?:\x39\xa0|\x4e\xc1)', bank)}
        for m in re.finditer(rb'\xa2(.)\xa0(.)', bank, re.S):
            pc = origin + m.start()
            jump = bank[m.end():m.end()+3]
            if pc + 4 not in calls and not (
                    jump[:1] == b'\x4c' and int.from_bytes(jump[1:], 'little') in calls):
                continue
            address = m[1][0]*256 + m[2][0]
            assert origin <= address < origin + size, (s, pc, address)
            yield s, pc, s * 2048 + address - origin

    # The active introduction loads the high byte first, using LDA/STA.
    # The English bank is already mapped at $6000 when this call executes.
    for pc in (0xB598, 0xB5A3, 0xB5AE):
        pos = 58 * 2048 + pc - 0xA000
        code = disc[pos:pos+11]
        assert code[::4][:2] == b'\xa9\xa9'
        assert code[2:4] == b'\x85\x13' and code[6:] == bytes.fromhex('8512204ec1')
        address = code[1]*256 + code[5]
        if 0x6000 <= address < 0x8000:
            yield 58, pc, 106 * 2048 + address - 0x6000
        else:
            assert 0xA000 <= address < 0xE000
            yield 58, pc, 58 * 2048 + address - 0xA000
