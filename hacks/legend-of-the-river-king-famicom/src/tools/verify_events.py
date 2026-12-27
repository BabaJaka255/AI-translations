"""FCEUmm event checks for verify_play.py --events. Snapshots stay in memory."""
import ctypes as C
import json
from pathlib import Path
import re

from PIL import Image
import knt_build as build
import knt_names as names
import knt_windows as windows

SRC = Path(__file__).resolve().parents[1]
TILES = {v: k for k, v in windows.CODES.items()}


def messages(rom):
    """Index the English PRG offsets actually in this build, including sequences."""
    entries = {}
    encoder = build.Encoder()
    script = build.load_en(SRC / "script/en_lines.txt")
    base = build.bank_off(14)

    def add(ptr, key, text):
        if ptr in entries or ptr >= 0x8000:
            raise ValueError(f"Bad or duplicate pointer for {key} at {ptr:04X}")
        code = encoder.line(text)
        if rom[base+ptr:base+ptr+len(code)] != code:
            raise ValueError(f"ROM and source disagree for {key}")
        entries[ptr] = (key, encoder.layout(text))

    for row in json.loads((SRC / "script/lines.json").read_text("utf8")):
        ref = row["refs"][0]
        at = build.HEADER + ref["at"]
        ptr = rom[at+1] << 8 | rom[at + (5 if ref["type"] == "seq" else 3)]
        for _ in range(ref.get("index", 0)):
            ptr = rom.index(255, base + ptr) + 1 - base
        add(ptr, row["id"], script[row["id"]])

    for i, (_, name, article) in enumerate(names.FISH):
        for result, alternatives in enumerate(names.catch_lines(name, article)):
            high, low = (rom[windows.off(10, addr) + 3*i + result] for addr in (0xbe36, 0xbd85))
            for text in alternatives:
                try:
                    encoder.line(text)
                except ValueError:
                    continue
                add(high << 8 | low, f"fish-{i}-{result}", text)
                break
    if len(entries) != 317 + 177:
        raise ValueError("Expected 317 script entries and 177 catch messages")
    return entries, set(script)


def check_tiles(key, layout, tiles, ram):
    """Check literal glyphs, row breaks, substitutions and blank padding."""
    def pattern(kind, token):
        if kind == "ch":
            return re.escape(token)
        if token == "B1":
            return re.escape(names.CREATURES[ram[0x756]][1])
        if token in ("F1", "F2", "F3"):
            start = 0x190 + 15 * (int(token[1]) - 1)
            digits = "".join(map(str, ram[start:min(start+15, 0x1bc)]))
            return " ".join(digits[i:i+5] for i in range(0, len(digits), 5))
        return "[0-9]{1," + str(build.WIDTH[token]) + "}"

    for i, row in enumerate(layout):
        expected = "".join(pattern(*t) for t in row or ()) + " *"
        actual = "".join(TILES.get(c, "\ufffd") for c in tiles[18*i:18*(i+1)])
        if not re.fullmatch(expected, actual):
            raise ValueError(f"{key}, row {i+1}: {actual!r} does not match {expected!r}")


class Events:
    def __init__(self, lib, rom, memory, pixel_format):
        self.lib, self.ram = lib, memory
        self.entries, self.script = messages(rom)
        start = build.HEADER + build.NEW_PRG + 0x1000
        self.glyphs = [bytes(a | b for a, b in zip(rom[p:p+8], rom[p+8:p+16]))
                       for p in range(start, start + 4096, 16)]
        self.raw = ("BGR;15", "BGRX", "BGR;16")[pixel_format]
        self.frame = self.last = None
        self.pending = {}
        self.seen = set()
        self.snapshots = {}
        self.tests = []
        self.frames = set()
        for line in (SRC / "tests/events.txt").read_text("ascii").splitlines():
            if not line or line.startswith("#"):
                continue
            fields = line.split()
            if fields[0] == "@":
                _, label, origin, *steps = fields
                if any(s.startswith("$") for s in steps):
                    raise ValueError(f"Unexpected RAM change in {line}")
            else:
                origin, expected, *steps = fields
                label = expected.split(",")
            self.tests.append((origin, label, steps))
            if origin.isdecimal():
                self.frames.add(int(origin))
        lib.retro_serialize_size.restype = C.c_size_t
        for func in (lib.retro_serialize, lib.retro_unserialize):
            func.argtypes = [C.c_void_p, C.c_size_t]
            func.restype = C.c_bool

    def save(self, name):
        buffer = C.create_string_buffer(self.lib.retro_serialize_size())
        if not self.lib.retro_serialize(buffer, len(buffer)):
            raise RuntimeError(f"Could not save test state {name}")
        self.snapshots[name] = buffer

    def restore(self, name):
        data = self.snapshots[name]
        if not self.lib.retro_unserialize(data, len(data)):
            raise RuntimeError(f"Could not load test state {name}")
        if self.lib.retro_get_memory_data(2) != C.addressof(self.ram):
            raise RuntimeError("FCEUmm moved system RAM when loading a snapshot")
        self.frame = self.last = None
        self.pending.clear()
        self.seen.clear()

    def video(self, data, width, height, pitch):
        if data and self.pending:
            self.frame = C.string_at(data, pitch*height), width, height, pitch

    def watch(self, frame=None):
        if frame in self.frames:
            self.save(str(frame))
        if frame is not None and frame < 210:
            return
        m = self.ram
        active = m[0x7b9] and m[0x7bc]
        ptr = (m[0x78b] << 8 | m[0x12]) if active else None
        changed = ptr != self.last
        self.last = ptr
        if active and changed:
            if ptr not in self.entries:
                raise ValueError(f"Unmapped message pointer 0x{ptr:04X}, frame {frame}")
            key, layout = self.entries[ptr]
            tiles = bytes(m[0x650:0x674])
            check_tiles(key, layout, tiles, m)
            # 11E8D is a deliberate pause. Every blank area would match it.
            if key == "11E8D":
                self.seen.add(key)
            elif key not in self.seen:
                self.pending[key] = bytes(self.glyphs[tile][y] for row in (0, 18)
                                          for y in range(8) for tile in tiles[row:row+18])
        if self.pending and self.frame and (changed or m[0x7bc] <= 1):
            pixels, width, height, pitch = self.frame
            if (width, height) != (256, 240):
                raise ValueError(f"Expected the entire NES frame, got {width}x{height}")
            rgb = Image.frombytes("RGB", (width, height), pixels, "raw", self.raw, pitch, 1)
            # 144 pixels wide, one bit per pixel, black background and white text.
            mask = rgb.crop((56, 0, 200, height)).getchannel("R").point(
                lambda x: 255 if x > 128 else 0, mode="1").tobytes()
            for key, target in list(self.pending.items()):
                if any(mask.startswith(target, y*18) for y in range(0, height-15, 8)):
                    self.seen.add(key)
                    del self.pending[key]
            self.frame = None

    def play(self, steps, advance):
        for token in steps:
            change = re.fullmatch(r"\$([0-9A-F]{4})(?:-([0-9A-F]{4}))?=([0-9A-F]{2})", token)
            if change:
                lo, hi, value = change.groups()
                start, end = int(lo, 16), int(hi or lo, 16)
                if not 0 <= start <= end < 2048:
                    raise ValueError(f"Invalid RAM range {token}")
                for addr in range(start, end + 1):
                    # Game state only. Do not direct the printer or edit a line.
                    if addr in (0x12, 0x13, 0x78b, 0x78e, 0x795) or 0x650 <= addr < 0x6e0:
                        raise ValueError(f"Invalid test setup {token}")
                    self.ram[addr] = int(value, 16)
                continue
            m = re.fullmatch(r"([ABUDLRS]?)([1-9][0-9]*)", token)
            if not m:
                raise ValueError(f"Invalid event input {token!r}")
            for _ in range(int(m[2])):
                advance(m[1])
                self.watch()

    def finish(self, advance):
        route = self.seen & self.script
        print(f"Controller route: {len(route)} script IDs and {len(self.seen - route)} catches", flush=True)
        extra = set()
        count = 0
        for origin, label, steps in self.tests:
            self.restore(origin)
            self.play(steps, advance)
            if isinstance(label, str):
                self.save(label)
                continue
            count += 1
            missing = set(label) - self.seen
            if missing:
                raise ValueError(f"From {origin}: missing {sorted(missing)}, saw {sorted(self.seen)}")
            extra.update(label)
        if route | extra != self.script or route & extra:
            raise ValueError(f"Check event coverage, missing {sorted(self.script - (route | extra))}, "
                             f"duplicate coverage {sorted(route & extra)}")
        print(f"{count} prepared cases: {len(extra)} additional script IDs, all {len(self.script)} covered",
              flush=True)
        self.progression(advance)
        self.encounters(advance)

    def progression(self, advance):
        """Test the two original-game fixes with the actual reward sequences."""
        m = self.ram
        for start, reward in (("battle", 6), ("cast", 8)):
            for total in (4653, 4654):
                self.restore(start)
                m[0x9d] = m[0x7d4] = 57
                m[0xfb:0x100] = [int(c) for c in f"{total-reward:05d}"]
                if start == "battle":  # Mole
                    self.play(["A2", "579", "A570", "42"], advance)
                    level = "1B736"
                else:  # newt
                    self.play(["164", "$07EA=03", "$07CB=24", "$07B7=05",
                               "2", "B10", "32", "B300", "A480", "72"], advance)
                    level = "15260"
                gain = total == 4654
                if (m[0x7d4] != 57 + gain or (level in self.seen) != gain
                        or m[0xfb:0x100] != [int(c) for c in f"{total:05d}"]):
                    raise ValueError(f"Wrong level or EXP after {start} at {total}")

        for fish, flag in ((10, 0x7e5), (29, 0xe4), (35, 0xe5)):
            self.restore("cast")
            self.play(["164"], advance)
            m[0x7b], m[0x7b7], m[0xee] = fish // 12 + 1, fish % 12, 4
            if fish == 10:
                m[0x7ea] = 3
            self.play(["2", "B10", "32"], advance)
            for i in range(1650):
                if m[0x74a]:
                    break
                advance("B" if fish == 10 or i % 40 < 30 else "")
                self.watch()
            self.play(["400"], advance)
            if (m[flag] != 1 or sum(m[0xee:0xf3]) != m[0x97] or m[0x74a] != 0xd2
                    or not {f"fish-{fish}-1", "14DB8"} <= self.seen):
                raise ValueError(f"Last-slot quest failed for {names.FISH[fish][1]}")
        print("Both 4,654 EXP thresholds and all three last-slot quest catches passed", flush=True)

    def encounters(self, advance):
        # The opponent is chosen just before the graphics and name are read.
        for i, (_, name) in enumerate(names.CREATURES):
            self.restore("enemy")
            self.ram[0x756] = i
            self.play(["98", "A170"], advance)
            if "13276" not in self.seen or self.ram[0x756] != i:
                raise ValueError(f"Missing battle introduction for {name}")
        print("22 opponent introductions displayed", flush=True)

        # Use one bite, with the fish, equipment and stamina prepared in RAM.
        self.restore("cast")
        self.play(["164"], advance)
        if self.ram[0x7c6] != 2:
            raise ValueError("Expected the float to be under water")
        self.save("bite")
        m = self.ram
        for i, (_, name, _) in enumerate(names.FISH):
            for outcome in (0, 1, 2):  # escape, landed, released
                self.restore("bite")
                m[0x7b], m[0x7b7] = i // 12 + 1, i % 12
                m[0x7ea], m[0x7f8], m[0x7cb] = 3, 1, 36
                m[0x7f5] = 1 if outcome == 1 else 53
                m[0x7d4] = m[0x9d] = 108
                self.play(["2", "B10", "32"], advance)
                if outcome == 0:
                    m[0x745], m[0x7fe] = 1, 2  # snapped line
                elif outcome == 1:
                    for _ in range(500):
                        if not m[0x7fe]:
                            break
                        advance("")
                        self.watch()
                    else:
                        raise ValueError(f"Reeling did not become ready for {name}")
                    m[0x7fd] = 1  # one metre left to reel in
                    # These three catches need a short tap before holding Reel.
                    if i in (32, 35, 37):
                        self.play(["4", "B1", "4"], advance)
                else:
                    self.play(["D16", "14"], advance)

                # Landing the King bypasses the standard catch table.
                king = i == 58 and outcome == 1
                expected = "11AC8" if king else f"fish-{i}-{outcome}"
                for _ in range(1500):
                    advance("" if king and m[0xe3] == 2 else "B")
                    self.watch()
                    if expected in self.seen:
                        break
                else:
                    raise ValueError(f"Missing {expected} for {name}, saw {sorted(self.seen)}")
        print("177 fishing outcomes displayed, including the River King scene", flush=True)
