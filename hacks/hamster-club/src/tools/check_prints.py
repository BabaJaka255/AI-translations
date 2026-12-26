"""Check printer artwork, menu text and serial packets in the built game.

Run from src with PyBoy 2.9.1. The simulated printer acknowledges data
and reports ready. This checks the game's output, not hardware timing,
physical ink density or the appearance of actual prints.
"""
from argparse import ArgumentParser
from io import BytesIO
from pathlib import Path

from PIL import Image
from pyboy import PyBoy

from check_screens import Screens, read_json, require
from make_prints import COUNT, NO_TEXT, SIZE, Picture, locations, render


def decode(packets, number, exposure):
    commands = []
    data = bytearray()
    for packet in packets:
        length = int.from_bytes(packet[4:6], "little")
        require(packet[:2] == b"\x88\x33" and packet[3] == 0 and len(packet) == length + 10,
                f"card {number}: malformed packet")
        require((sum(packet[2:-4]) & 0xFFFF) == int.from_bytes(packet[-4:-2], "little"),
                f"card {number}: packet checksum")
        cmd = packet[2]
        commands.append((cmd, length))
        if cmd == 4:
            data.extend(packet[6:-4])
        elif cmd == 2:
            require(packet[6:10] == bytes([1, 0x13, 0xE4, exposure]), f"card {number}: settings")
    expected = [(1, 0)] + [(4, 640)] * 9 + [(4, 0), (2, 4)]
    require(commands[:12] == expected and commands[12:] and all(c == (15, 0) for c in commands[12:]),
            f"card {number}: unexpected packet sequence {commands}")
    # 20 by 18 tiles on paper, with a 16 by 16 picture in the centre.
    require(not any(data[:320] + data[-320:]), f"card {number}: top/bottom margin")
    image = bytearray()
    for row in range(1, 17):
        line = data[row * 320:row * 320 + 320]
        require(not any(line[:32] + line[-32:]), f"card {number}: side margin")
        image.extend(line[32:-32])
    return bytes(image)


class Printer(Screens):
    def menu(self, number):
        self.reset()
        m = self.ram
        m[0xFFA2:0xFFA4] = [8, 0]
        m[0xD958] = number - 1
        m[0xC37E:0xC37E + COUNT] = [1] * COUNT
        self.play(45, "a", 16)
        require(m[0xFFA3] == 2, f"card {number}: printer not ready")

    def disconnect(self):
        self.menu(1)
        self.play("a", 11)
        require(self.ram[0xFFA3] == 5, "missing printer not detected")
        self.check_vram(0x8D20, "Err02", True)
        self.screen("disconnected")

    def send(self, number):
        self.menu(number)
        m, pb = self.ram, self.pb
        packets = []

        def word(addr):
            return m[addr] + 256 * m[addr + 1]

        def record(_):
            pos = word(0xD9A9)
            packets.append(bytes(m[pos:pos + word(0xD9AB)]))

        if number == 1:
            for key, label in [("", "Mid"), ("left", "Lgt"), ("right", "Mid"), ("right", "Drk")]:
                if key:
                    self.play(key)
                self.check_vram(0x8CA0, "Ink: " + label, True)
                self.screen(f"ink-{label}")
            self.play("left")
        elif number <= 3:
            self.play("left" if number == 2 else "right")
        exposure = {2: 0, 3: 0x7F}.get(number, 0x40)
        # Capture the exact buffer passed to the transfer routine. Supply
        # only the two return bytes from the serial interrupt, just before
        # the game stores them in $D9B6 and $D9B7.
        pb.hook_register(0, 0x6B5, record, None)
        pb.hook_register(0, 0x453, lambda _: setattr(pb.register_file, "A", 0x81), None)
        pb.hook_register(0, 0x477, lambda _: setattr(pb.register_file, "A", 0), None)
        try:
            pb.button("a", 3)
            pb.tick(125, False)
        finally:
            for address in [0x6B5, 0x453, 0x477]:
                pb.hook_deregister(0, address)
        require(m[0xFFA3] == 1 and m[0xD9BF] == 0, f"card {number}: failed to return to the menu")
        return decode(packets, number, exposure)

    def check(self, jp):
        require(locations(jp) == locations(self.rom), "printer address table changed")
        self.disconnect()
        for number, a in enumerate(locations(jp), 1):
            expected = render(jp, number, a)
            require(self.rom[a:a + SIZE] == expected, f"card {number}: artwork mismatch")
            image = self.send(number)
            require(image == expected, f"card {number}: wrong image on the wire")
            if self.out:
                pic = Image.new("L", (128, 128))
                pic.putdata([255 - shade * 85 for row in Picture(image, 0).grid for shade in row])
                pic.save(self.out / f"print-{number:02d}.png")
            if number % 8 == 0:
                print(f"Checked {number} pictures", flush=True)
        print(f"{COUNT} streams, {COUNT * 9} data packets, {len(NO_TEXT)} unchanged pictures")
        print("All three ink levels and disconnected error checked")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path)
    args = parser.parse_args()
    if args.captures:
        args.captures.mkdir(parents=True, exist_ok=True)
    cfg = read_json("project.json")
    pb = PyBoy(BytesIO(Path(cfg["output"]).read_bytes()), window="null",
               sound_emulated=False, cgb=True, log_level="ERROR")
    try:
        pb.set_emulation_speed(0)
        pb.tick(1, True)
        Printer(pb, cfg, args.captures).check(Path(cfg["rom"]).read_bytes())
    finally:
        pb.stop(save=False)


if __name__ == "__main__":
    main()
