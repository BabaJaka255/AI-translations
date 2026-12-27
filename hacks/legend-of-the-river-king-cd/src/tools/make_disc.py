"""Build a disposable, silent test disc with the Japanese BIN/CUE timing."""
import argparse
from pathlib import Path
from shutil import copyfile

SECTOR = 2352
# Raw file lengths, including the INDEX 00 sectors. CD seeks and track
# changes affect how many input frames elapse before the next bite.
TRACKS = (
    3366, 3330, 17489, 6493, 6653, 6757, 6646, 6660, 6681, 6758,
    6723, 6758, 6653, 6583, 6723, 6688, 6688, 6730, 6549, 6751,
    6618, 6758, 6131, 7245, 6723, 6618, 6688, 6681, 6730, 17174,
)


def build(track, out):
    if track.stat().st_size != TRACKS[1] * SECTOR:
        raise ValueError('Expected raw Track 02 (7,832,160 bytes)')
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError('Choose an empty test directory to protect existing files')
    cue = []
    for i, length in enumerate(TRACKS, 1):
        dest = out / f't{i:02}.bin'
        if i == 2:
            copyfile(track, dest)
        else:
            with dest.open('xb') as f:
                f.truncate(length * SECTOR)
        kind = 'MODE1/2352' if i == 2 else 'AUDIO'
        cue += [f'FILE "{dest.name}" BINARY', f'  TRACK {i:02} {kind}']
        if i in (2, 3):
            cue.append('    INDEX 00 00:00:00')
        index = {2: '00:02:74', 3: '00:02:00'}.get(i, '00:00:00')
        cue.append(f'    INDEX 01 {index}')
    game = out / 'game.cue'
    game.write_text('\n'.join(cue) + '\n', encoding='ascii', newline='\n')
    return game


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('track', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    print(build(args.track, args.out))
