"""Replay the 88 tricks, check for lost poses and exit to the judges.

Optional developer check, run from src/ with PyBoy 2.9.1 and Pillow.
Use --captures build/tricks for contact sheets of the distinct frames.
This tests the animation viewer with forced trick IDs, not how the player
acquires each trick. Frame counts are a regression signal, not an OCR test.
"""
from argparse import ArgumentParser
from hashlib import blake2b
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageDraw
from pyboy import PyBoy


# Distinct non-flat images per trick for the recorded window and input
# sequence below. Some loops randomise the movement of the lettering.
EXPECTED = (
    678, 2, 3, 119, 46, 25, 139, 1328, 7, 28, 11, 5, 5, 9, 33, 7,
    2, 12, 2, 5, 5, 3, 6, 9, 51, 11, 6, 3, 13, 9, 4, 2,
    2, 6, 4, 7, 6, 5, 5, 34, 5, 2, 45, 9, 7, 2, 19, 7,
    5, 3, 10, 6, 20, 16, 11, 2, 10, 8, 727, 51, 13, 13, 13, 14,
    29, 6, 6, 14, 248, 5, 5, 12, 318, 7, 318, 10, 14, 6, 15, 20,
    18, 251, 17, 9, 10, 9, 4, 1,
)
WINDOW = 1600


def contact_sheet(path, frames):
    cols = min(8, len(frames))
    sheet = Image.new("RGB", (160 * cols, 160 * ((len(frames) + cols - 1) // cols)), "#444444")
    draw = ImageDraw.Draw(sheet)
    for i, (frame, im) in enumerate(frames):
        x, y = 160 * (i % cols), 160 * (i // cols)
        draw.text((x + 2, y + 1), str(frame), fill="white")
        sheet.paste(im, (x, y + 16))
    sheet.save(path)


def before_first_trick(pb):
    with Path("gfx/states/pretty_cup_c12.state").open("rb") as st:
        pb.load_state(st)
    m = pb.memory
    m[0xC2A5] = 0  # Pretty Cup week
    m[0xC2E8] = 1  # HAM'S Cup
    for i in range(8):
        m[0xC4EF + i] = 1

    def tap(button):
        pb.button(button, 3)
        pb.tick(24, True)

    for key in ("down", "down", "down", "a", "right", "a"):
        tap(key)
    pb.tick(50, True)
    for _ in range(14):
        tap("a")
    if m[0xFFA2] != 7 or m[0xFFA4] != 1 or m[0xDC28] != 0:
        raise RuntimeError("Pretty Cup fixture did not reach first trick")
    st = BytesIO()
    pb.save_state(st)
    return st.getvalue()


def replay(pb, state, number, out):
    pb.load_state(BytesIO(state))
    m = pb.memory
    m[0xDC28] = number - 1
    pb.tick(93, False)
    seen = set()
    images = []
    times = []
    part = 0
    for frame in range(WINDOW):
        pb.tick(1, True)
        if m[0xFFA2] != 3 or not m[0xFFA5]:
            if frame > 40:
                raise RuntimeError(f"trick {number} left the viewer at frame {frame}")
            continue
        pixels = bytes(pb.screen.raw_buffer)
        digest = blake2b(pixels, digest_size=16).digest()
        if digest in seen:
            continue
        seen.add(digest)
        if pb.screen.ndarray[:, :, :3].std() < 6:
            continue
        times.append(frame)
        if out:
            images.append((frame, pb.screen.image.convert("RGB")))
            if len(images) == 60:
                contact_sheet(out / f"t{number}-{part}.png", images)
                images.clear()
                part += 1
    if images:
        contact_sheet(out / f"t{number}-{part}.png", images)
    pb.button("a", 3)
    pb.tick(90, True)
    if m[0xFFA2] != 7 or m[0xFFA4] != 3:
        raise RuntimeError(f"trick {number} did not return to judging")
    return times


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--captures", type=Path)
    parser.add_argument("--only", nargs="+", type=int, choices=range(1, len(EXPECTED) + 1))
    args = parser.parse_args()
    if args.captures:
        args.captures.mkdir(parents=True, exist_ok=True)
    config = json.loads(Path("project.json").read_text(encoding="utf8"))
    # Passing the ROM in memory keeps the test isolated from battery saves.
    pb = PyBoy(BytesIO(Path(config["output"]).read_bytes()), window="null",
               sound_emulated=False, cgb=True, log_level="ERROR")
    counts = {}
    errors = []
    try:
        pb.set_emulation_speed(0)
        pb.tick(1, True)
        state = before_first_trick(pb)
        for i in args.only or range(1, len(EXPECTED) + 1):
            counts[i] = replay(pb, state, i, args.captures)
            n = len(counts[i])
            print(f"{i:02d}  {n} images  last new frame {max(counts[i], default=None)}", flush=True)
            if n != EXPECTED[i - 1]:
                errors.append(f"{i} has {n} distinct images, expected {EXPECTED[i - 1]}")
    finally:
        pb.stop(save=False)
    if args.captures:
        (args.captures / "frames.json").write_text(json.dumps(counts, indent=1), encoding="utf8")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"{len(counts)} tricks, {sum(map(len, counts.values()))} distinct images, all returned to judging")


if __name__ == "__main__":
    main()
