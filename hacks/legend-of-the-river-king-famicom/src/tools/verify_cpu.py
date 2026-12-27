"""Exercise the built English 6502 routines. Run from src with py65 installed.

This models MMC3 bank selection for the code under test. There is no PPU,
frame timing or input loop here. The libretro test covers the whole console.
"""
import json
from pathlib import Path
import sys

from py65.devices.mpu6502 import MPU

import knt_build as build
import knt_names as names
import knt_windows as windows


class Memory(bytearray):
    def __init__(self, rom):
        super().__init__(65536)
        self.rom = rom
        self[0xC000:] = rom[build.cpu_fixed(0xC000):build.cpu_fixed(0xC000) + 0x4000]
        self.select = None
        self.bank = None
        self.chr = [None] * 6
        self.dma = []

    def map(self, dest, bank):
        start = build.bank_off(bank)
        self[dest:dest+8192] = self.rom[start:start+8192]

    def __setitem__(self, addr, value):
        if addr == 0x8000:
            self.select = value
        elif addr == 0x8001:
            if self.select == 6:
                self.bank = value
                self.map(0x8000, value)
            else:
                assert 0 <= self.select < 6
                self.chr[self.select] = value
        else:
            if addr == 0x4014:
                assert value == 2
                self.dma.append(bytes(self[0x200:0x300]))
            super().__setitem__(addr, value)


class TestGame:
    def __init__(self, rom):
        self.mem = Memory(rom)
        self.cpu = MPU(memory=self.mem)
        self.encoder = build.Encoder()

    def run(self, start, end=0x600, skip=()):
        cpu = self.cpu
        cpu.sp = 0xff
        cpu.stPushWord(0x5ff)
        cpu.pc = start
        skipped = []
        for _ in range(12000):
            if cpu.pc == end:
                return skipped
            if cpu.pc in skip:
                skipped.append(cpu.pc)
                cpu.pc = cpu.stPopWord() + 1
            else:
                cpu.step()
        raise RuntimeError(f"did not finish ${start:04X}, PC=${cpu.pc:04X}")

    def fixture(self):
        m = self.mem
        m[0x7b] = 1
        m[0x7b7] = 0           # char, size from the first valid RNG entry
        m[0x7cc] = 0
        m[0x7d3] = 5
        m[0x7d4] = 110
        m[0x7d8] = 5
        m[0x9d] = 1
        m[0xc5] = 60
        m[0x7dd] = 105
        m[0x7da] = 100
        m[0xa7:0xab] = [0, 3, 0, 0]
        m[0x190:0x1bc] = [i % 10 for i in range(44)]

    def interrupt_tests(self):
        """Run the actual NMI once at every instruction boundary of two lines.

        Use an ordinary prompt and a creature substitution so both the
        ($12),Y reader and the indexed $8010/$8030 reads must survive.
        Sound either needs the area bank or is paused. In both cases the
        last MMC3 writes in NMI set up the CHR banks.
        """
        def run_line(entry, bank, paused, at=None):
            g = TestGame(self.mem.rom)
            g.fixture()
            m, cpu = g.mem, g.cpu
            m.map(0xa000, bank)
            m[0x756] = 8  # Flying Squirrel
            m[0x7c2] = paused
            m[0xda:0xe0] = [4, 6, 16, 17, 18, 44]
            g.run(entry, 0xc037)
            cpu.pc = 0xf11a
            for step in range(2500):
                if cpu.pc == 0xf1f4:
                    if at is not None:
                        assert step > at and m.chr == list(m[0xda:0xe0]), (hex(entry), at, m.chr)
                    assert m.bank == 1 and m[0x78e] == 0
                    return (step, cpu.y, m[0x650:0x674], m[0x7bc], m[0x7d5], m[0x12:0x14])
                if step == at:
                    # NMI itself calls $C5E5. Match both PC and stack depth
                    # to distinguish the nested call from the interrupted one.
                    pc, sp = cpu.pc, cpu.sp
                    cpu.nmi()
                    for _ in range(4000):
                        if cpu.pc == pc and cpu.sp == sp:
                            break
                        cpu.step()
                    else:
                        raise RuntimeError(f"NMI did not return to ${pc:04X}")
                cpu.step()
            raise RuntimeError(f"Line at ${entry:04X} did not finish after interrupt {at}")

        tested = 0
        for entry, bank in ((0xa449, 13), (0xb122, 9)):
            for paused in (0, 1):
                clean = run_line(entry, bank, paused)
                for at in range(clean[0]):
                    result = run_line(entry, bank, paused, at)
                    assert result[1:] == clean[1:], (hex(entry), paused, at, result)
                    tested += 1
        print(f"{tested} interrupted line reads passed (sound active and paused)")

    def tackle_dma(self):
        """Check the transient copy and the unchanged OAM shadow after return."""
        m = self.mem
        m[0x200:0x300] = bytes(range(256))
        tested = 0

        def check(mode, message, x, hook):
            nonlocal tested
            m[0x78d] = mode
            m[0x7b9] = message
            bait = (hook + 4) & 255
            m[0x278:0x280] = (bait, 0x50, 3, x, hook, 0x40, 0, x)
            before = m[0x200:0x300]
            expected = before.copy()
            # Eight pixels wide, twelve high. Hardware draws the top
            # scanline one below the stored Y value.
            overlaps = x < 208 and x + 8 > 48 and hook + 1 < 224 and hook + 13 > 144
            if mode == 1 and message and overlaps:
                expected[0x78] = expected[0x7c] = 0xf0
            m.dma.clear()
            self.run(0xda79, 0xda7e)
            assert m.dma == [expected], (mode, message, x, hook)
            assert m[0x200:0x300] == before
            tested += 1

        for mode in range(4):
            for message in (0, 1, 2, 6):
                for x in range(256):
                    check(mode, message, x, 143)
                for y in range(256):
                    check(mode, message, 128, y)
        print(f"{tested:,} tackle sprite transfers and restores passed")

    def check_text(self, key, text):
        m = self.mem
        pointer = bytes(m[0x12:0x14])
        assert m[0x13] < 0x80, (key, pointer)
        m[0x7ff] = 0
        m[0x7b9] = 0
        m[0x674:0x698] = [0x5a] * 36
        self.run(0xf11a, 0xf1f4)
        assert bytes(m[0x12:0x14]) == pointer and m.bank == m[0x7b], key
        assert m[0x674:0x698] == b'\x5a' * 36, f"{key} buffer overflow"
        assert self.cpu.y == len(self.encoder.line(text)) - 1, (key, self.cpu.y)
        values = {
            "A0": "5", "B0": "5", "B1": names.CREATURES[m[0x756]][1],
            "B2": "110", "B3": "1", "C0": "60", "C1": "105", "C2": "100",
            "C3": "3000", "C5": "109", "F0": "22",
            "F1": "01234 56789 01234", "F2": "56789 01234 56789", "F3": "01234 56789 0123",
        }
        def expand(row):
            return "".join(values[v] if t == "code" else v for t, v in (row or []))
        top, bottom = map(expand, self.encoder.layout(text))
        assert max(len(top), len(bottom)) <= 18
        expected = windows.enc(top.ljust(18) + bottom.ljust(18))
        assert m[0x650:0x674] == expected, (key, top, bottom, m[0x650:0x674].hex())
        assert m[0x7d5] == bool(top) and m[0x7bc] == (18 if top else len(bottom)), key

    def dialogue(self):
        rows = json.loads(Path("script/lines.json").read_text(encoding="utf8"))
        en = build.load_en("script/en_lines.txt")
        self.fixture()
        m = self.mem
        tested = 0
        for row in rows:
            m.map(0xa000, row["bank"])
            key = row["id"]
            for r in row["refs"]:
                addr = 0xa000 + r["at"] % 8192
                if r["type"] == "stub":
                    self.run(addr, 0xc037)
                elif r["index"] == 0:
                    self.run(addr, 0xc037)
                else:
                    # Emulate the original consecutive-line reader using
                    # the returned byte count, including all row markers.
                    p = (m[0x13] << 8 | m[0x12]) + self.cpu.y + 1
                    m[0x12:0x14] = p.to_bytes(2, "little")
                for i in range(22 if "<B1>" in en[key] else 1):
                    m[0x756] = i
                    self.check_text(key, en[key])
                    tested += 1
        print(f"{tested} dialogue cases passed")

    def catches(self):
        m = self.mem
        m.map(0xa000, 10)
        for i, (_, name, article) in enumerate(names.FISH):
            m[0x7b] = 1 + i // 12
            m[0x7b7] = i % 12
            for outcome, choices in enumerate(names.catch_lines(name, article)):
                m[0x74a] = 0xd1 + outcome
                self.run(0xa8f4, 0xa8f7)
                for text in choices:
                    try:
                        self.encoder.line(text)
                    except ValueError:
                        continue
                    self.check_text((name, outcome), text)
                    break
                else:
                    raise ValueError(name)
        print("177 catch paths passed")

    def quests(self):
        # (catch ID, status, NPC routine, reward address, reward, text calls)
        quests = (
            (10, 0x7e5, 0xa923, 0x782, 1, (0xad50, 0xad57, 0xad5e, 0xad65)),
            (29, 0xe4, 0xa971, 0x784, 1, (0xaf1e, 0xaf25, 0xaf2c)),
            (35, 0xe5, 0xaa51, 0x7ea, 2, (0xaf4f, 0xaf56)),
        )
        m = self.mem
        self.fixture()
        def prepare(i, capacity=5, free=1):
            m.map(0xa000, 10)
            m[0x7b], m[0x7b7] = 1 + i // 12, i % 12
            m[0x97], m[0xe3], m[0x750] = capacity, 0, 0
            m[0xee:0xf3] = [capacity - free, 0, 0, 0, 0]
            for _, flag, _, item, _, _ in quests:
                m[flag] = m[item] = 0

        landed = (0xab86, 0xa8f4, 0xa918, 0xa9b2)  # sprite and blocking messages
        prepare(10)
        self.run(0xa9b2, 0xc037)
        self.check_text("14DB8", "Creel full!")
        tested = 0
        for fish, flag, npc, item, value, speech in quests:
            for capacity in (5, 10, 20, 30, 60):
                for size_bin, size in enumerate((10, 20, 30, 50, 51)):
                    for free in (1, 2):
                        prepare(fish, capacity, free)
                        before = m[0xee:0xf3]
                        m[0x746] = size
                        calls = self.run(0xa79b, skip=landed)
                        assert calls == list(landed[:4 if free == 1 else 3])
                        before[size_bin] += 1
                        assert m[0xee:0xf3] == before and m[flag] == 1
                        assert sum(m[q[1]] for q in quests) == 1
                        m.map(0xa000, 12)
                        assert self.run(npc, skip=speech) == list(speech)
                        assert m[flag] == 2 and m[item] == value
                        tested += 1
            for addr, result, ui in (
                (0xa770, 0xd1, (0xab75, 0xa902, 0xa934, 0xa8f4, 0xa911)),
                (0xa8d5, 0xd1, (0xab75, 0xa902, 0xa93b, 0xa8f4, 0xa911)),
                (0xa8c9, 0xd3, (0xa8f4, 0xa902)),
            ):
                prepare(fish)
                assert self.run(addr, skip=ui) == list(ui)
                assert m[0x74a] == result and sum(m[0xee:0xf3]) == 4
                assert not any(m[q[1]] for q in quests)
        # The stickleback reward must never downgrade a better rod.
        prepare(35)
        self.run(0xa79b, skip=landed)
        m[0x7ea] = 3
        m.map(0xa000, 12)
        self.run(0xaa51, skip=(0xaf4f,))
        assert m[0xe5] == 2 and m[0x7ea] == 3
        for i in range(len(names.FISH)):
            if i in (10, 29, 35):
                continue
            prepare(i)
            m[0x746] = 10
            calls = self.run(0xa79b, skip=landed + (0xb229, 0xb195, 0xb1f2))
            ordinary = i not in (5, 12, 28, 36, 57, 58)
            assert (0xa9b2 in calls) == ordinary
            assert sum(m[0xee:0xf3]) == 4 + ordinary
            assert not any(m[q[1]] for q in quests)
            assert m[0xe3] == (2 if i == 58 else 0)
        print(f"{tested} quest rewards, better rod, 9 losses/releases and 56 other catches passed")

    def experience(self):
        # Read each five-digit entry linearly, independently of the ROM's
        # indexing code. Only skip the three blocking success messages.
        m = self.mem
        tested = 0
        previous_table = None
        for bank, entry, table, speech in (
            (10, 0xb1f2, 0xb29d, (0xb237, 0xb23e, 0xb230)),
            (13, 0xb6c8, 0xb773, (0xb70d, 0xb714, 0xb706)),
        ):
            m.map(0xa000, bank)
            values = m[table:table + 5 * 106]
            assert max(values) < 10
            assert previous_table is None or values == previous_table
            previous_table = values
            last = 0
            for hp in range(5, 111):
                pos = (hp - 5) * 5
                threshold = int("".join(map(str, values[pos:pos+5])))
                assert threshold > last
                last = threshold
                for exp in (threshold - 1, threshold, threshold + 1, 99999):
                    m[0x7d4] = hp
                    digits = bytes(map(int, f"{exp:05d}"))
                    m[0xfb:0x100] = digits
                    calls = self.run(entry, skip=speech)
                    gain = exp >= threshold and hp < 110
                    assert m[0x7d4] == hp + gain, (bank, hp, exp)
                    assert calls == (list(speech) if gain else [])
                    assert m[0xfb:0x100] == digits
                    tested += 1
        print(f"{tested} experience checks passed (both banks, 5-110 HP)")

    def menus(self):
        m = self.mem
        m.map(0xa000, 13)
        for hp in range(111):
            m[0x9d] = hp
            self.run(0xc082)
            self.run(0xc08b, skip=(0xf477,))
            assert m[0x218:0x224:4] == bytes([23] * 3)
            assert m[0x21b:0x227:4] == bytes([80, 88, 96])
            assert m[0x219:0x225:4] == bytes(0x77 if c == " " else int(c) for c in f"{hp:3d}"), hp
        m[0x79e] = 0
        for count in range(11):
            m[0xab:0xb0] = bytes([count] * 5)
            self.run(0xabed)
            for i, label in enumerate(windows.BAIT):
                self.run(0xad30 + 6 * i)
                pos = 0x11a + 24 * i
                assert m[pos:pos+6] == windows.name_tiles(label, 6)
                assert m[pos+6] == 10 and m[pos+7:pos+9] == windows.enc(f"{count:2d}"), (label, count)
        print("111 HP displays and 55 bait marker/count combinations passed")
        for room in (0x0b, 0x0d):
            m[0x7a4] = room
            m[0x74f] = 2
            m[0x7a3] = 0
            self.run(0xe809)
            assert m[0x2f0] == 48 and m[0x2f3] == 200
            for down in (0, 1, 1, 0, 0):
                m[0x75], m[0x76] = 1 - down, down
                m[0x79d] = 7
                self.run(0xc076)
                assert m[0x2f0] == 48 + 16 * down and m[0x7a3] == down
        print("Inn and fish buyer Yes/No movement and limits passed")

    def inventories(self):
        # Food quantities count down to $FF. Selection looks up the first
        # tile of the *visible row* after missing entries have been removed.
        m = self.mem
        m.map(0xa000, 13)
        for battle in (0, 1):
            m[0x757] = battle
            m[0x79e] = 1 if battle else 0x10
            for mask in range(1, 32):
                foods = [i for i in range(5) if mask & (1 << i)]
                stock = bytes(0 if i in foods else 255 for i in range(5))
                m[0xe9:0xee] = stock
                self.run(0xabed)
                for row, i in enumerate(foods):
                    pos = 0x10e + 12 * row
                    assert m[pos:pos+9] == windows.name_tiles(windows.FOOD[i], 9)
                    m[0x7be] = row
                    for hp in (1, 105):
                        m[0x9d] = hp
                        m[0x7d4] = 110
                        m[0xe9:0xee] = stock
                        # Skip sound and blocking print calls. Run the actual
                        # dispatch, stock decrement, healing and HUD update.
                        self.run(0xa6e6, skip=(0xc04f, 0xa529, 0xa530, 0xa537, 0xa53e,
                                               0xa545, 0xa4b9, 0xa553, 0xa55a, 0xa4dc))
                        expected = min(hp + (5, 20, 25, 40, 60)[i], 110)
                        assert m[0x9d] == expected
                        digits = bytes(0x77 if c == " " else int(c) for c in f"{expected:3d}")
                        assert m[0x219:0x225:4] == digits
                        left = bytearray(stock)
                        left[i] = 255
                        assert m[0xe9:0xee] == left
        m[0x757] = 0
        m[0x79e] = 0x12
        actions = (0xa20c, 0xa34d, 0xa3d0, 0xa3fd, 0xa475, 0xa531, 0xa58c, 0xa5b6)
        for mask in range(1, 256):
            items = [i for i in range(8) if mask & (1 << i)]
            flags = bytes(int(i in items) for i in range(8))
            m[0x780:0x788] = flags
            m.map(0xa000, 13)
            self.run(0xabed)
            assert m[0x780:0x788] == flags
            m.map(0xa000, 10)
            for row, i in enumerate(items):
                pos = 0x10e + 12 * row
                assert m[pos:pos+9] == windows.name_tiles(windows.ITEMS[i], 9)
                m[0x7be] = row
                self.run(0xa1b5, actions[i])
        print("320 food selections and 1,024 item selections passed")


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    path = sys.argv[1] if len(sys.argv) > 1 else "build/kawa-no-nushi-tsuri-fc-en.nes"
    game = TestGame(Path(path).read_bytes())
    game.dialogue()
    game.catches()
    game.interrupt_tests()
    game.tackle_dma()
    game.quests()
    game.experience()
    game.menus()
    game.inventories()


if __name__ == "__main__":
    main()
