"""Check easily missed UI branches in a built Hamster Club ROM.

Run from src with PyBoy 2.9.1. Use --captures build/screens for inspection.
The fixture is a room save state. For rare events we set RAM or enter at an
existing bytecode instruction. No cartridge bytes or battery saves are edited.
"""
from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path

from PIL import ImageChops
from pyboy import PyBoy

from check_english import Table, events, read_json, require


def strings(name):
    return [e["en"] for e in read_json(f"script/{name}.json")["entries"]]


class Screens:
    def __init__(self, pb, cfg, out):
        self.pb = pb
        self.ram = pb.memory
        self.room = Path("gfx/states/pretty_cup_c12.state").read_bytes()
        self.table = Table.load(cfg["insert_table"])
        self.rom = Path(cfg["output"]).read_bytes()
        self.out = out
        self.count = 0

    def reset(self):
        self.pb.load_state(BytesIO(self.room))

    def play(self, *keys):
        for key in keys:
            if isinstance(key, int):
                self.pb.tick(key, True)
            else:
                self.pb.button(key, 3)
                self.pb.tick(24, True)

    def screen(self, name):
        self.count += 1
        if self.out:
            self.pb.screen.image.save(self.out / f"{name}.png")

    def check_vram(self, addr, label, rendered=False):
        # Some screens use font tile IDs, others copy 16 bytes per glyph.
        expected = self.table.encode(label)
        if rendered:
            expected = b"".join(self.rom[0xFE250 + 16 * b:0xFE260 + 16 * b] for b in expected)
        actual = bytes(self.ram[0, addr:addr + len(expected)])
        require(actual == expected, f"expected {label!r} in VRAM at {addr:#x}")

    def prompts(self):
        # Use a real, full-width line with a final period and compare the
        # visible and invisible prompt, then let it blink back on.
        msg = next(e for e in read_json("script/events.json")["entries"] if e["id"] == "events_0027")
        m = self.ram
        for case in ("story", "ending"):
            self.reset()
            if case == "story":
                off = int(msg["offset"], 0)
                m[0xD8A6] = msg["scene"]
                m[0xFFA2:0xFFA6] = [4, 0, 0, 0]
                self.play(3)
                m[0xD8AC] = off // 0x4000
                m[0xD8A7] = 0
                m[0xD8A8:0xD8AA] = [off & 255, 0x40 + (off >> 8 & 63)]
                m[0xFFA3] = 1
                self.play(40)
                self.check_vram(0x8D20, "present Josephine.", True)
            else:
                m[0xFFA2:0xFFA7] = [6, 0, 0, 0, 0]
                self.play(53)
            self.screen(case + "-prompt")
            lit = self.pb.screen.image.convert("RGB")
            self.play(10)
            dim = self.pb.screen.image.convert("RGB")
            self.play(10)
            again = self.pb.screen.image.convert("RGB")
            rect = (0, 112, 160, 144)
            for on in (lit, again):
                diff = ImageChops.difference(on.crop(rect), dim.crop(rect))
                require(diff.getbbox() == (146, 24, 153, 28), f"{case}: prompt changed other pixels")
        print("Story and ending prompts blink clear of text and border")

    def names(self, cfg):
        # F8 allocates a hamster from the default-name templates. Exercise
        # every operand, press START to select End, then accept the default.
        jp = Path(cfg["rom"]).read_bytes()
        block = next(b for b in cfg["blocks"] if b["name"] == "events")
        ops, _, scene = events.walk(jp, events._extra(block))
        sites = {jp[k + 1]: k for k, op in sorted(ops.items(), reverse=True) if op.cmd == 0xF8}
        labels = strings("names")[19:]
        require(sites.keys() == set(range(len(labels))), "missing shop or gift names")
        m = self.ram
        for number, label in enumerate(labels):
            self.reset()
            off = sites[number]
            m[0xD8A6] = scene[off]
            m[0xFFA2:0xFFA6] = [4, 0, 0, 0]
            self.play(3)
            m[0xD8AC] = off // 0x4000
            m[0xD8A7] = 0
            m[0xD8A8:0xD8AA] = [off & 255, 0x40 + (off >> 8 & 63)]
            m[0xFFA3] = 1
            self.play(72, "a", 51)
            name = m[0xD8C2] + 256 * m[0xD8C3]
            require(0xC4C0 <= name <= 0xCC40, f"{label}: bad name pointer")
            expected = self.table.encode(label).ljust(16, b"\xa3")
            require(bytes(m[name:name + 16]) == expected, f"{label}: bad starting name")
            self.screen(f"keyboard-{number:02d}")
            self.play("start", "a", 50)
            require(bytes(m[name:name + 16]) == expected and m[0xFFA2] == 4 and m[0xFFA3] == 2,
                    f"{label}: couldn't confirm the default name")
            self.screen(f"accepted-{number:02d}")
        print(f"{len(labels)} shop and gift templates reached naming and dialogue")

    def status(self):
        states = strings("states")
        names = [states[38]] + states[30:38]
        for i, weight in enumerate((0, 20, 40, 60, 80, 120, 140, 160, 180)):
            self.reset()
            self.ram[0xC4D9] = weight
            self.play("a", "a", *["down"] * 5, "a", 35)
            self.check_vram(0x8960, names[i], True)
            self.screen(f"weight-{i}")
        self.reset()
        self.ram[0xFFA1:0xFFA7] = [2, 0, 0, 0, 0, 0]
        self.ram[0xD98F:0xD996] = [0] * 7
        self.play(45)
        self.check_vram(0x99C3, strings("inline0c")[44])
        self.check_vram(0x9903, strings("inline0c")[4])
        self.screen("sound-test")
        print("Nine weight labels and sound test checked")

    def food(self):
        # Sweep the ten cursor positions with all eight nonempty stock bands.
        # The longest Stock line is exactly 13 tiles, next to the nutrients.
        self.reset()
        self.ram[0xC2C8:0xC2D2] = [1, 5, 20, 40, 60, 80, 100, 120, 8, 127]
        self.play("right", "a", "down", "down", "a", 45)
        foods, states = strings("care")[8:18], strings("states")[21:29]
        tiers = [0, 1, 2, 3, 4, 5, 6, 7, 1, 7]
        seen = set()
        for key in ["", "right", "right", "right", "up", "left", "left", "left",
                    "down", "down", "right", "right"]:
            if key:
                self.play(key)
            i = self.ram[0xD894]
            self.check_vram(0x8C00, foods[i].ljust(13), True)
            self.check_vram(0x8CD0, ("Stock: " + states[tiers[i]]).ljust(13), True)
            if i not in seen:
                self.screen(f"food-{i}")
                seen.add(i)
        require(seen == set(range(10)), "missed a food")
        print("Ten foods and eight stock levels checked")

    def reports(self):
        m = self.ram
        week = ("down", "down", "down", "a", "right", "a", 50)
        labels = strings("inline01")
        self.reset()
        m[0xC4D0] = 47
        self.play(*week, "a", 21, "a", 51)
        self.check_vram(0x8C00, labels[33], True)
        self.screen("old-age")

        def parents(_):
            m[0xD929:0xD92B] = [0, 1]
            m[0xC412:0xC414] = [1, 2]
            m[0xC540:0xC550] = list(self.table.encode("Jellytwo").ljust(16, b"\xa3"))

        self.reset()
        self.pb.hook_register(1, 0x5884, parents, None)
        try:
            self.play(*week, "a", 21)
            self.check_vram(0x8C00, "Shigechi&Jellytwo", True)
            self.check_vram(0x8D40, labels[11], True)
            self.screen("birth")
        finally:
            self.pb.hook_deregister(1, 0x5884)
        print("Old age and birth notices checked with full-length names")

    def finish_event(self, key, event, breeder):
        # Entered through the real help page. A taps advance dialogue,
        # take part in the event and dismiss each results screen.
        m = self.ram
        jumps = []
        prize = False

        def read_jump(_):
            # Bank 7 $52FA counts 24 steps per tenth of a metre after
            # subtracting 48, with the first tenth already in register D.
            steps = m[0xDC6F] + (m[0xDC70] << 8) - 24
            value = (steps * 10000 + 120) // 240
            text = f"Jump {value // 10000}.{value % 10000:04d} m"
            jumps.append((text, bytes(m[0xDBD4:0xDBE3])))

        if event == 4:
            self.pb.hook_register(7, 0x53CA, read_jump, None)
        try:
            entered = False
            for _ in range(250):
                self.play("a", 18)
                if m[0xFFA2] == 7:
                    entered = True
                elif m[0xFFA2] == 13 and m[0xFFA3] == 1 and not breeder and not prize:
                    amount = m[0xD940] + 256 * m[0xD941]
                    self.check_vram(0x9982, f"Won {amount}G!")
                    self.screen(key + "-prize")
                    prize = True
                elif m[0xFFA2] == 3 and m[0xFFA3] == 1:
                    break
            else:
                raise RuntimeError(f"{key}: did not get back to the room")
            require(entered and (prize or breeder), f"{key}: skipped contest or award")
            if event == 4:
                require(len(jumps) == 4, f"{key}: missing jumps")
                for text, data in jumps:
                    require(data == self.table.encode(text.ljust(15)), f"{key}: expected {text}")
        finally:
            if event == 4:
                self.pb.hook_deregister(7, 0x53CA)
        print(f"{key} returned to the room", flush=True)

    def cups(self, results=False):
        titles, help_text = strings("racetitles"), strings("racehelp")
        # Week indices in contest order, one rank per contest.
        for breeder, weeks in enumerate(((6, 0, 1, 4, 9, 12, 16, 20), (6, 0, 1, 4, 18, 7, 8, 2))):
            for i, week in enumerate(weeks):
                self.reset()
                m = self.ram
                m[0xC2A5], m[0xC31F] = week, breeder
                m[0xC2E8:0xC2EA] = [1 - breeder, breeder]
                m[0xC4EF:0xC4F7] = [56] * 8
                self.play("down", "down", "down", "a", "right", "a", 50)
                key = ("breeders" if breeder else "hams") + f"-{i + 1}"
                for j in range(16):
                    self.play("a", 18 if results else 24)
                    if m[0xFFA2] == 12:
                        self.screen(key + "-banner")
                    if m[0xFFA2] == 16:
                        break
                require(m[0xFFA2] == 16 and m[0xD8DA] >> 7 == breeder, f"{key}: missed help")
                self.check_vram(0x9841, titles[i])
                if breeder and i == 5:
                    for row in range(3):
                        self.check_vram(0x9981 + row * 64, help_text[25 + row])
                if breeder and i == 7:
                    self.check_vram(0x9901, help_text[18])
                self.screen(key + "-help")
                if results:
                    self.finish_event(key, i + 1, breeder)
        print("Eight contest titles in both cups and the revised controls checked")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path)
    parser.add_argument("--results", action="store_true", help="play all 16 entries through results")
    args = parser.parse_args()
    if args.captures:
        args.captures.mkdir(parents=True, exist_ok=True)
    cfg = read_json("project.json")
    pb = PyBoy(BytesIO(Path(cfg["output"]).read_bytes()), window="null", cgb=True,
               sound_emulated=False, log_level="ERROR")
    try:
        pb.set_emulation_speed(0)
        pb.tick(1, False)
        checks = Screens(pb, cfg, args.captures)
        checks.prompts()
        checks.status()
        checks.food()
        checks.reports()
        checks.names(cfg)
        checks.cups(args.results)
        print(f"Reached {checks.count} screens")
    finally:
        pb.stop(save=False)


if __name__ == "__main__":
    main()
