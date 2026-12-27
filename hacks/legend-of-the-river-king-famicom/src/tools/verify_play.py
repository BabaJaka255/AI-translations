"""Replay tests/playthrough.txt from power-on with a local libretro NES core.

From src: python3 tools/verify_play.py /path/to/fceumm_libretro.so [ROM]
The main replay uses only controller buttons. No settings, save files,
audio or video are written. Optional --events tests use memory snapshots
and change game state in separate scenarios after the ending.
"""
import argparse
import ctypes as C
import os
from pathlib import Path
import re
import tempfile

import knt_windows as windows

ROUTE = Path(__file__).resolve().parents[1] / "tests/playthrough.txt"
BUTTONS = {"B": 0, "S": 3, "U": 4, "D": 5, "L": 6, "R": 7, "A": 8, "": -1}


# Addresses in 2 KiB internal RAM. The five creel counters are grouped by
# length. Fish IDs in $07B7 are relative to the current group of 12.
FIELDS = {
    "area": 0x7b, "capacity": 0x97, "hp": 0x9d, "king_bait": 0xb0,
    "story": 0xe3, "gold": 0xe4, "stickleback": 0xe5, "length": 0x746,
    "battle": 0x755, "enemy": 0x756, "map": 0x782, "tub": 0x784,
    "fireworks": 0x785, "hammer": 0x786, "apple": 0x787, "room": 0x7a4,
    "fish": 0x7b7, "tanuki": 0x7bf, "bait": 0x7c1, "bite": 0x7c6,
    "max_hp": 0x7d4, "bass": 0x7e5, "rod": 0x7ea, "hooks": 0x7f7, "equipped": 0x7f8,
}
CHECKS = {
    6319: dict(area=1, fish=3, bite=2),
    11878: dict(battle=1, enemy=2, text="What will you do?"),
    25047: dict(fish=10, length=32, capacity=5, caught=5, bass=1, text="Creel full!"),
    39821: dict(bass=2, map=1, text="Here, take it."),
    65630: dict(capacity=10, caught=10, text="Creel full!"),
    86186: dict(hp=6, max_hp=9, text="3 HP for a full recovery."),
    90101: dict(area=2, rod=1, text="You found a Glass Rod inside!"),
    95048: dict(fish=0, king_bait=1, caught=0, exp=57),
    106045: dict(area=3, fish=5, length=12, caught=1, gold=1),
    111410: dict(fish=11, length=2, caught=2, gold=1, stickleback=1),
    116507: dict(tub=1, gold=2, stickleback=1),
    117244: dict(rod=2, stickleback=2, text="Here, take this Carbon Rod."),
    119446: dict(caught=0, password="30005700000300092000000131010000001121220778"),
    124588: dict(exp=73, max_hp=10, enemy=8, text="It's now 10!"),
    232547: dict(capacity=20, caught=20, text="Creel full!"),
    352448: dict(yen=2700, caught=0),
    369153: dict(area=3, fireworks=1, tanuki=4, text="A startled tanuki popped out!"),
    379279: dict(area=4, hammer=1, text="You broke the door with the hammer."),
    382531: dict(area=5, hp=2),
    384102: dict(rod=3, hooks=5, yen=290),
    386555: dict(apple=1, password="50007300002900103007000171011110501221221279"),
    389347: dict(area=4, hp=10, text="swimming there! Oink!"),
    405338: dict(area=5, equipped=1, bait=5, text="You put King Bait on the hook."),
    408689: dict(story=2, fish=10, text="You finally landed the River King!"),
    414407: dict(story=3, text="and feed her the River King!"),
    443764: dict(area=1, story=3),
    452057: dict(area=1, story=3, room=15, text="THE END"),
}


def check(frame, ram):
    def digits(start, count):
        return "".join(map(str, ram[start:start+count]))

    values = {key: ram[address] for key, address in FIELDS.items()}
    values.update(password=digits(0x190, 44), exp=int(digits(0xfb, 5)), yen=int(digits(0xa0, 7)),
                  caught=sum(ram[0xee:0xf3]))
    # The final caption scrolls to the last of the four line buffers.
    addr = 0x6bc if frame == 452057 else 0x650
    glyph = {v: k for k, v in windows.CODES.items()}
    rows = ["".join(glyph.get(c, "?") for c in ram[p:p+18]) for p in (addr, addr+18)]
    values["text"] = " ".join(" ".join(rows).split())
    for key, expected in CHECKS[frame].items():
        if values[key] != expected:
            raise ValueError(f"Frame {frame}, {key}: expected {expected!r}, got {values[key]!r}")


class SystemInfo(C.Structure):
    _fields_ = [("name", C.c_char_p), ("version", C.c_char_p), ("extensions", C.c_char_p),
                ("fullpath", C.c_bool), ("block_extract", C.c_bool)]


class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t),
                ("meta", C.c_char_p)]


def play(core, rom, directory, quick, test_events=False):
    lib = C.CDLL(str(core.resolve(strict=True)))
    info = SystemInfo()
    lib.retro_get_system_info(C.byref(info))
    name = info.name.decode()
    print(name, info.version.decode(), flush=True)
    if name not in {"FCEUmm", "Nestopia", "Mesen"}:
        raise ValueError("Use FCEUmm, Nestopia or Mesen for this frame-specific recording")
    if test_events and name != "FCEUmm":
        raise ValueError("Use FCEUmm for the optional event scenarios")
    events = None
    pixel_format = 0
    button = -1
    folder = C.c_char_p(os.fsencode(directory))

    def video(data, width, height, pitch):
        if events is not None:
            events.video(data, width, height, pitch)

    def env(command, data):
        nonlocal pixel_format
        if command == 10:
            pixel_format = C.cast(data, C.POINTER(C.c_int))[0]
            return True
        if command in (9, 30, 31):  # system, assets and save directories
            C.cast(data, C.POINTER(C.c_char_p))[0] = folder
            return True
        if command == 3:  # allow frame duplication
            C.cast(data, C.POINTER(C.c_bool))[0] = True
            return True
        return False

    def read_pad(port, device, index, key):
        return int(port == 0 and key == button)

    uint, ptr, size, i16 = C.c_uint, C.c_void_p, C.c_size_t, C.c_int16

    def advance(key):
        nonlocal button
        button = BUTTONS[key]
        lib.retro_run()

    # Keep callbacks live until deinit and discard both audio formats.
    callbacks = {
        "environment": C.CFUNCTYPE(C.c_bool, uint, ptr)(env),
        "video_refresh": C.CFUNCTYPE(None, ptr, uint, uint, size)(video),
        "audio_sample": C.CFUNCTYPE(None, i16, i16)(lambda *args: None),
        "audio_sample_batch": C.CFUNCTYPE(size, ptr, size)(lambda data, frames: frames),
        "input_poll": C.CFUNCTYPE(None)(lambda: None),
        "input_state": C.CFUNCTYPE(i16, uint, uint, uint, uint)(read_pad),
    }
    lib.retro_load_game.restype = C.c_bool
    lib.retro_get_memory_data.restype = ptr
    lib.retro_get_memory_size.restype = size
    data = rom.read_bytes()
    buf = C.create_string_buffer(data)
    game = GameInfo(os.fsencode(rom.resolve()), C.cast(buf, ptr), len(data), None)
    # Mesen 0.9.9 needs its emulator instance before setting video_refresh.
    lib.retro_set_environment(callbacks["environment"])
    lib.retro_init()
    loaded = False
    try:
        for event, callback in callbacks.items():
            if event != "environment":
                getattr(lib, "retro_set_" + event)(callback)
        loaded = lib.retro_load_game(C.byref(game))
        if not loaded:
            raise RuntimeError(f"Could not load {rom}")
        lib.retro_set_controller_port_device(0, 1)
        ram = lib.retro_get_memory_data(2)
        if not ram or lib.retro_get_memory_size(2) < 2048:
            raise RuntimeError("Core did not expose NES system RAM")
        memory = (C.c_uint8 * 2048).from_address(ram)
        if test_events:
            from verify_events import Events
            events = Events(lib, data, memory, pixel_format)
        frame = 0
        pending = iter(CHECKS)
        for line in ROUTE.read_text("ascii").splitlines():
            if not line or line.startswith("#"):
                continue
            if line.startswith("@"):
                _, expected_frame, label = line.split(maxsplit=2)
                if frame != int(expected_frame) or frame != next(pending, None):
                    raise ValueError(f"{label}: expected input through frame {expected_frame}, got {frame}")
                check(frame, C.string_at(ram, 2048))
                print(f"{frame:6d}  {label}", flush=True)
                if quick and frame == 39821:
                    return
                continue
            for token in line.split():
                match = re.fullmatch(r"([ABUDLRS]?)([1-9][0-9]*)", token)
                if not match:
                    raise ValueError(f"Invalid controller input {token!r}")
                button = BUTTONS[match[1]]
                count = int(match[2])
                # The other two cores accept Start one frame before FCEUmm.
                skip = int(name in {"Nestopia", "Mesen"} and frame == 0)
                for step in range(skip, count):
                    lib.retro_run()
                    if events is not None:
                        events.watch(frame + step + 1)
                    # TXT_BEGIN saves the pointer high byte at $078B. Bit 7
                    # distinguishes an original pointer from an English one.
                    # Ignore power-on RAM until Start and test active reveals.
                    if (frame + step >= 210 and memory[0x7b9] and memory[0x7bc]
                            and memory[0x78b] & 0x80):
                        pointer = memory[0x78b] << 8 | memory[0x12]
                        raise ValueError(f"Frame {frame+step+1}: original text pointer ${pointer:04X}")
                frame += count
        if frame != 452057 or next(pending, None) is not None:
            raise ValueError("Incomplete controller recording")
        if events is not None:
            events.finish(advance)
    finally:
        if loaded:
            lib.retro_unload_game()
        lib.retro_deinit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core", type=Path, help="Local FCEUmm, Nestopia or Mesen libretro library")
    parser.add_argument("rom", type=Path, nargs="?", default=Path("build/kawa-no-nushi-tsuri-fc-en.nes"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quick", action="store_true", help="Stop after receiving the map")
    mode.add_argument("--events", action="store_true", help="FCEUmm only. Check optional events after THE END")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        play(args.core, args.rom, directory, args.quick, args.events)


if __name__ == "__main__":
    main()
