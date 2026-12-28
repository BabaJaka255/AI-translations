"""Play the English patch in Snes9x without a window, audio or an existing save."""
from argparse import ArgumentParser
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / d) for d in ('build', 'tools')]
import paths
from snes import Core
from verify_release import read_patch

# Additional WRAM checks at story events. The character ID and quest flags
# distinguish a successful homecoming from a plain return via exhaustion.
EVENTS = {
    'stickleback': {0x11E8: 34, 0x1EB1: 2},
    'inCreel': {0xB7A: 34, 0xBB6: 2},
    'washtub': {0xB7A: 0, 0xC1A: 16},
    'masuSalmon': {0x11E8: 19, 0x1EB1: 57},
    'salmonInCreel': {0xB7A: 19, 0xBB6: 57},
    'feedBear': {0xB7A: 0, 0xC1A: 48},
    'bottle': {0xC1A: 49},
    'cFall': {0x858: 4},
    'shrine': {0xC1A: 177},
    'castingRod': {0x874: 16},
    'fright2': {0x884: 20},
    'latesHooked': {0x11E8: 55, 0x1EB1: 150},
    'riverKing': {0x11E8: 55, 0x1EB1: 150, 0xC18: 1},
    'released': {0xB7A: 0, 0xC18: 1},
    'happyEnding': {0xC18: 1},
    'control': {0x860: 1, 0xC18: 3},
    'saved': {0x860: 1},
    'sisterSave': {0x860: 2},
    'kread2': {0x860: 2},
}
BRANCHES = {'nameEntry', 'home', 'out1', 'taro', 'kread', 'dock1', 'c11', 'lakeInn', 'pDock', 'lastCave', 'coastBite', 'door', 'edit'}


def replay(core, title, out, snapshots, stop_at=None):
    count = elapsed = 0
    for line in (HERE / (title + '.txt')).read_text(encoding='utf8').splitlines():
        if not line or line.startswith('#'):
            continue
        if line == 'restart':
            elapsed += core.frames
            core.restart(keep_sram=True)
            continue
        key, values, inputs = map(str.strip, line.split('|'))
        core.play(inputs)
        count += 1
        if out:
            core.screen().save(out / f'{title}-{key}.png')
        expected = dict(zip((0x834, 0x85A, 0x85C, 0x85E, 0x862, 0x866), map(int, values.split()), strict=True))
        expected.update(EVENTS.get(key, {}))
        for addr, value in expected.items():
            got = core.read(addr)
            if value != got:
                raise AssertionError(f'{key}, frame {core.frames}, {addr:#06x}: expected {value}, got {got}')
        if key in ('fishTaro', 'taro', 'control'):
            assert bytes(core.ram[0x86A:0x873]) == b'FishTaro\0', key
        if key in ('max', 'sent2', 'kread2'):
            assert bytes(core.ram[0x12B90:0x12B90+141]) == b'A'*140 + b'\0', key
        if snapshots is not None and key in BRANCHES:
            snapshots[key] = core.save()
        if key == stop_at:
            return bytes(core.sram)
        if key in ('washtub', 'feedBear', 'canoe', 'shrine', 'coast', 'riverKing', 'control', 'kread2'):
            print(f'  {key} at frame {elapsed+core.frames}', flush=True)
    total = elapsed + core.frames
    assert (count, total) == {'quest': (177, 117864), 'postcard': (12, 20584)}[title], (count, total)
    print(f'{title} OK, {count} checkpoints in {total:,} frames', flush=True)


def upgrade(core_path, previous, rom, out):
    """Send mail in the old English patch, then resume both saves on the new cart."""
    old = Core(core_path, previous)
    try:
        saved = replay(old, 'postcard', None, None, stop_at='sent2')
        assert len(saved) == 8192 and b'FishTaro\0' in saved and b'A'*140 in saved
    finally:
        old.close()
    g = Core(core_path, rom)
    try:
        for i, name in enumerate((b'FishTaro', b'Kyoko'), 1):
            g.restart()
            g.sram[:] = saved
            g.play('540 START 210 A 40')
            if i == 2:
                g.play('RIGHT')
            g.play('A 150')
            assert g.read(0x860) == i and (g.read(0x85A), g.read(0x85E)) == (1, 184)
            assert bytes(g.ram[0x86A:0x874]).split(b'\0')[0] == name and g.read(0x874) == 2
            if i == 1:
                assert bytes(g.sram) == saved and g.read(0x834) == 2
            else:
                if out:
                    g.screen().save(out / 'upgrade-address.png')
                g.play('A 180')
                assert bytes(g.ram[0x12B90:0x12B90+141]) == b'A'*140 + b'\0'
                if out:
                    g.screen().save(out / 'upgrade-message.png')
        # Work exclusively on the disposable copy just generated above.
        # Check the eight-character name, default No and both cancellation paths.
        from staged import read_line
        g.restart()
        g.sram[:] = saved
        g.play('540 START 210 RIGHT A 70 A 70')
        assert read_line(g.screen(), 32, 184, 16) == "Erase FishTaro's"
        assert read_line(g.screen(), 32, 200, 16) == "file?"
        if out:
            g.screen().save(out / 'upgrade-confirm.png')
        confirm = g.save()
        before = bytes(g.sram)
        for button in ('A', 'B'):
            g.load(confirm)
            g.play(button + ' 125')
            assert bytes(g.sram) == before
        g.load(confirm)
        g.play('UP A 125')
        g.restart(keep_sram=True)
        g.play('540 START 210')
        assert g.sram[0x10] == 0 and bytes(g.sram[0x1C:0x26]) == b'Taro'.ljust(10, b'\0')
        assert bytes(g.sram[0x4E0:0x9B0]) == saved[0x4E0:0x9B0]
        g.play('A 63 RIGHT A 155')
        assert g.read(0x860) == 2 and g.read(0x834) == 2
    finally:
        g.close()
    print('English upgrade, incoming postcard and isolated save deletion OK', flush=True)


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--core', type=Path, required=True, help='Path to your snes9x_libretro library')
    ap.add_argument('--patch', type=Path, default=Path(paths.OUT) / 'knt2_en.ips')
    ap.add_argument('--suite', choices=['quest', 'postcard', 'both', 'full', 'upgrade'], default='both',
                    help='Full also tests staged cases after both controller-only routes')
    ap.add_argument('--previous', type=Path, help='English v1.3.1 IPS for the upgrade test')
    ap.add_argument('--screens', type=Path, help='Optional local screenshot folder')
    args = ap.parse_args()
    if (args.suite == 'upgrade') != bool(args.previous):
        ap.error('Use --suite upgrade and --previous together')
    original = paths.check_rom()
    rom = read_patch(original, args.patch.read_bytes())
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    if args.previous:
        return upgrade(args.core, read_patch(original, args.previous.read_bytes()), rom, args.screens)
    snapshots = {} if args.suite == 'full' else None
    if snapshots is not None:
        from staged import legacy
        legacy(args.core, original, rom, args.screens)
    core = Core(args.core, rom)
    try:
        if args.suite != 'postcard':
            replay(core, 'quest', args.screens, snapshots)
        if args.suite != 'quest':
            core.restart()
            replay(core, 'postcard', args.screens, snapshots)
        if snapshots is not None:
            from staged import exercise
            exercise(core, snapshots, original, args.screens)
    finally:
        core.close()


if __name__ == '__main__':
    main()
