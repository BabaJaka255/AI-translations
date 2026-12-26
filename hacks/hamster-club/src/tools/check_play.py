"""Play from reset through the first replacement and reload a battery save.

Run from src/ with PyBoy 2.9.1. Only button input is used. All cartridge
RAM stays in memory and each model starts from an empty save. This route
covers one shop path and one choice of starter. Random events depend on
input timing, boot ROM and emulator version.
"""
from argparse import ArgumentParser
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path

from pyboy import PyBoy

from check_english import Table, read_json, require


@contextmanager
def console(rom, model, battery, resume):
    pb = PyBoy(BytesIO(rom), ram_file=BytesIO(battery.getvalue()) if resume else None,
               window="null", sound_emulated=False, cgb=model == "cgb", log_level="ERROR")
    try:
        pb.set_emulation_speed(0)
        pb.tick(1, True)
        yield pb
    finally:
        pb.stop(save=not resume, ram_file=battery if not resume else None)


class Session:
    def __init__(self, pb, table, captures):
        self.pb, self.m = pb, pb.memory
        self.table, self.captures = table, captures

    def screen(self, name):
        if self.captures:
            self.pb.screen.image.save(self.captures / (name + ".png"))

    def tap(self, key, count=1, delay=24):
        for _ in range(count):
            self.pb.button(key, 3)
            self.pb.tick(delay, True)

    def wait(self, frames):
        self.pb.tick(frames, True)

    @property
    def state(self):
        return tuple(self.m[0xFFA2:0xFFA4])

    def check_name(self, addr, expected):
        label = self.table.encode(expected).ljust(16, b"\xa3")
        require(bytes(self.m[addr:addr + 16]) == label, f"expected {expected} at {addr:#x}")

    def room(self, name):
        require(self.state == (3, 1), f"expected room, reached {self.state}")
        self.check_name(0xC2A6, "aaaaaaaa")
        self.check_name(0xC3FF, "Small")
        self.check_name(0xC4C0, name)

    def begin(self):
        tap = self.tap
        self.wait(1150)
        self.screen("title")
        tap("start", delay=30)
        self.wait(114)
        tap("a", 4, 65)
        tap("a", 8, 10)  # Use every character slot.
        tap("start", delay=30)
        tap("a", delay=30)
        self.wait(40)
        tap("down", delay=30)  # -chan
        tap("a", 11, 70)
        tap("down", delay=30)
        tap("a", 4, 75)
        tap("start", delay=30)
        tap("a", 4, 70)
        self.wait(80)
        self.room("Shigechi")
        self.screen("home")

    def shop(self):
        tap = self.tap
        tap("down")
        tap("a", 3, 75)
        tap("down")  # Skip extra tips and meet the rival.
        tap("a", 5, 65)
        tap("b", 2, 65)
        tap("a", 11, 75)
        tap("a", 4, 70)
        self.screen("josephine")
        tap("a", 2, 70)
        tap("a", 11, 70)  # Buy a nest box.
        for i in range(3):  # Cheap food, pellets, plenty
            tap("right")
            tap("a", 3, 62)
            tap("down")
            tap("a", 2, 62)
            if i < 2:
                tap("a", delay=62)
        tap("down")
        tap("a", 2, 62)
        self.room("Shigechi")
        require(self.m[0xC2C8] == 250, "pellet purchase failed")

        tap("right")
        tap("a", delay=54)
        tap("down", 2)
        tap("a", delay=69)
        self.screen("stock")
        tap("a", delay=69)
        tap("a", delay=59)
        tap("b", 3)
        tap("left")
        tap("a", delay=109)  # Save
        tap("left")
        tap("down", 2)
        tap("a")
        tap("right")
        tap("a", delay=69)
        tap("a", delay=55)
        self.room("Shigechi")
        require(self.m[0xC2A5] == 1 and self.m[0xC2C8] == 248, "first weekly report")

        tap("right")
        tap("a", delay=56)
        tap("down")
        tap("a", delay=62)
        tap("a")  # Install nest box.
        tap("b")
        tap("left")
        tap("down", 3)
        tap("a", delay=100)
        tap("a", delay=82)
        tap("a", delay=58)
        self.room("Shigechi")
        require(self.m[0xC2A5] == 2, "second weekly report")

    def week(self, number):
        tap = self.tap
        tap("right")
        tap("a", delay=48)
        tap("a", delay=52)  # Clean
        tap("a", delay=52)
        if self.state[0] in (14, 15):
            tap("a", delay=64)  # Learned a trick.
        if self.m[0xC2C8]:
            tap("down", 2)
            tap("a", delay=46)  # Feed
            tap("a")
            tap("a", delay=48)
            if self.state[0] in (14, 15):
                tap("a", delay=64)
            tap("b")
        tap("b")
        tap("left")
        tap("down", 2)
        tap("a", delay=114)
        for i in range(60):
            if self.state == (3, 1):
                return False
            if self.state == (0, 1):
                require(self.m[0xD8A6] == 0x10, "unexpected naming scene")
                self.check_name(0xC4C0, "Djungie")
                self.screen("replacement")
                tap("start")
                tap("a", delay=79)
                tap("a", 3, 60)
                self.room("Djungie")
                return True
            if self.state != (5, 1):
                self.screen(f"week-{number:02d}-{i:02d}")
            tap("a", delay=66)
        raise RuntimeError(f"week {number} stuck at {self.state}")

    def play(self):
        self.begin()
        self.shop()
        replacement = None
        # Timing varies across platforms. Allow extra weeks before the
        # first replacement and stop feeding if the pellets run out.
        for number in range(3, 193):
            if self.week(number):
                replacement = number
            require(self.m[0xC2A5] == number % 48, f"date after {number} weeks")
            if number == 48:
                self.screen("new-year")
            if replacement and number >= 48:
                self.room("Djungie")
                self.tap("b")
                self.tap("left")
                self.tap("a", delay=144)
                self.room("Djungie")
                return number, replacement, self.record()
        raise RuntimeError("did not reach the replacement hamster")

    def record(self):
        return [bytes(self.m[a:b]) for a, b in ((0xC2A3, 0xC2B6), (0xC2C8, 0xC2D2),
                                                (0xC3FE, 0xC40F), (0xC4BF, 0xC4D1))]

    def resume(self, saved):
        self.wait(1150)
        self.tap("start", delay=90)
        self.tap("down")
        self.tap("a", delay=100)
        self.room("Djungie")
        require(self.record() == saved, "battery save changed after Continue")
        self.tap("a", 2)
        self.wait(45)
        require(self.state == (3, 3), "could not open hamster's page")
        self.screen("continued")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path)
    parser.add_argument("--model", choices=("dmg", "cgb"))
    args = parser.parse_args()
    cfg = read_json("project.json")
    rom = Path(cfg["output"]).read_bytes()
    table = Table.load(cfg["insert_table"])
    for model in [args.model] if args.model else ["dmg", "cgb"]:
        folder = args.captures / model if args.captures else None
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
        battery = BytesIO()
        with console(rom, model, battery, False) as pb:
            number, replacement, saved = Session(pb, table, folder).play()
        require(battery.getvalue().startswith(b"HAMSTER0"), "missing battery save")
        with console(rom, model, battery, True) as pb:
            Session(pb, table, folder).resume(saved)
        print(f"{model}: {number} weeks, replacement at {replacement}, saved and continued", flush=True)


if __name__ == "__main__":
    main()
