"""Replay a new game or browse every guide page and card on Beetle PCE.

Only controller state is sent to the core. The scratch disc, system directory
and empty backup RAM are independent of emulator installations and saves.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory

from make_disc import build
from emu import Emu, I, II, RUN, UP, DOWN, LEFT, RIGHT

SRC = Path(__file__).resolve().parent.parent
KEYS = {'A': I, 'B': II, 'S': RUN, 'U': UP, 'D': DOWN, 'L': LEFT, 'R': RIGHT, '': 0}
CARD = 'e11527b3b96ce112a037138988ca72fd117a6b0779c2480d9e03eaebece3d9ce'
CARD_US = 'edba5be43803b180e1d64ca678c3f8bdbf07180c9e2a65a5db69ad635951e6cc'
CORE = 'cb01bde1198781c16618b47c34ef79bcb633ff392720a870b2907b15514e941f'
SGX = '8cfb3f23978e5168603d9e3ef8b8e0bf56fb6ea888a8a7335ce5f4cac4bfa809'


def read_movie(path):
    steps, now = [], 0
    for i, line in enumerate(path.read_text(encoding='ascii').splitlines(), start=1):
        line = line.partition('#')[0].strip()
        if not line:
            continue
        if line.startswith('@'):
            _, count, expected, label = line.split(maxsplit=3)
            if int(count) != now or not steps or not re.fullmatch('[a-f0-9]{16}', expected):
                raise ValueError(f'Bad checkpoint at line {i}')
            yield now, steps, label, expected
            steps = []
        else:
            for token in line.split():
                m = re.fullmatch(r'([ABSUDLR]?)([1-9][0-9]*)', token)
                if m is None:
                    raise ValueError(f'Bad control {token} at line {i}')
                length = int(m[2])
                steps.append((length, KEYS[m[1]]))
                now += length
    if steps or not now:
        raise ValueError('Missing final checkpoint')


def replay(game, movie, frames):
    for count, steps, label, expected in movie:
        # Run every frame, converting only the last one to RGB.
        game.capture = False
        for duration, mask in steps[:-1]:
            game.run(duration, mask)
        duration, mask = steps[-1]
        game.run(duration-1, mask)
        game.capture = True
        game.frame = None
        game.run(1, mask)
        if game.frame is None:
            raise RuntimeError(f'No video frame at {count}')
        # Normalize RGB555, RGB565 and XRGB8888 to five bits per channel.
        actual = sha256((game.frame >> 3).tobytes()).hexdigest()[:16]
        if frames:
            game.shot(frames / f'{count:06d}.png', scale=1)
        if actual != expected:
            raise RuntimeError(f'Diverged at frame {count} ({label}). '
                               f'Expected {expected}, got {actual}. Check core and BIOS versions.')
        print(f'{count:6d}  {label}', flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('core', type=Path, help='Beetle PCE libretro library or Beetle SuperGrafx for --guide')
    p.add_argument('card', type=Path, help='Japanese Super System Card 3.0 ROM or US 2.0 for --guide')
    p.add_argument('--guide', action='store_true', help='browse every card, then start a new game')
    p.add_argument('--track', type=Path, default=SRC / 'out_build/en_track02.bin')
    p.add_argument('--frames', type=Path, help='optional directory for checkpoint images')
    args = p.parse_args()
    card = sha256(args.card.read_bytes()).hexdigest()
    if args.guide:
        if card not in (CARD, CARD_US):
            p.error('Use Japanese 3.0 or US 2.0 as listed in BUILD.md')
        name = 'guide.txt'
    else:
        if card != CARD:
            p.error('The full playthrough requires Japanese 3.0 as listed in BUILD.md')
        name = 'playthrough.txt'
    movie = list(read_movie(SRC / 'tests' / name))
    checked = (CORE, SGX) if args.guide else (CORE,)
    if sha256(args.core.read_bytes()).hexdigest() not in checked:
        print('Different core build. Input timing or video may differ.', flush=True)
    if args.track.stat().st_size != 7832160:
        p.error('--track should be the patched raw Track 02 BIN')
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp:
        path = Path(temp)
        copyfile(args.card, path / 'syscard3.pce')
        cue = build(args.track, path / 'disc')
        game = Emu(cue, path, core=args.core.resolve(), defaults=False)
        try:
            replay(game, movie, args.frames)
        finally:
            game.close()
    print(f'All {len(movie)} video checkpoints matched.')


if __name__ == '__main__':
    main()
