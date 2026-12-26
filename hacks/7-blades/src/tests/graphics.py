"""Check RC3 graphics and boot measurements using only the standard library."""
import csv
from pathlib import Path


def samples(name):
    with Path(__file__).with_name(name + '.csv').open(newline='') as f:
        return list(csv.DictReader(f))


def layouts():
    records = samples('graphics')
    assert len(records) == 9
    by_phase = {(r['version'], r['phase']): r for r in records}
    for version in ('PAL', 'RC2', 'RC3'):
        height = 512 if version == 'PAL' else 448
        color_pages = height * 512 * 2 // 8192
        clear = 2 * color_pages
        overlay = 112 if version == 'RC3' else 128
        for phase in ('1A', 'Tea', '1B'):
            row = by_phase[version, phase]
            assert (int(row['width']), int(row['height'])) == (512, height)
            assert int(row['stage']) == int(phase == '1B')
            assert int(row['second_buffer']) == color_pages
            assert all(int(row[k]) == clear for k in ('clear_page', 'env_0', 'env_1'))
            assert int(row['overlay_page']) == int(row['active_page']) == overlay
            assert int(row['masked_' + str(overlay)]) >= 2
            if version != 'RC2':
                other = 128 if overlay == 112 else 112
                assert int(row['masked_' + str(other)]) == 0
            if phase == '1B':
                assert int(row['updates']) >= 41
        gray = int(by_phase[version, 'Tea']['gray_last64']) / (64 * 512)
        if version == 'RC2':
            assert height - (overlay - clear) * 8192 // (4 * 512) == 384
            assert gray > 0.90
        else:
            assert clear == overlay and gray < 0.001
        print(version, 'map gray coverage %.3f%%' % (100 * gray))


def effects():
    replays = samples('input-replays')
    calls = {(r['test'], int(r['call'])): r for r in replays}
    names = {name for name, _ in calls}
    assert len(names) == 10 and len(calls) == len(replays) == 3000
    assert all(calls[test, i]['same_state'] == '1' for test in names for i in range(300))
    pixels = samples('effects')
    assert len(pixels) == 4
    for test, n in (('super', 107), ('land0', 88)):
        r = {row['version']: row for row in pixels if row['test'] == test}
        old, new = r['RC2'], r['RC3']
        assert int(old['call']) == n and calls[test, n]['same_state'] == '1'
        for key in ('call', 'left', 'right', 'top', 'bottom', 'threshold'):
            assert old[key] == new[key]
        assert 384 <= int(old['top']) < int(old['bottom']) <= 448
        assert 0 <= int(old['left']) < int(old['right']) <= 512
        assert int(new['bright_pixels']) > 2 * int(old['bright_pixels']) > 0
    print('3,000 matched input samples and two effect comparisons passed')


def boot():
    records = samples('boot-video')
    assert len(records) == 8
    by_mode = {(r['firmware'], r['vmode'], r['phase']): r for r in records}
    for region, lines, rate in (('Europe', 512, 50), ('USA', 448, 59.94)):
        for mode in ('PAL', 'NTSC'):
            logo = by_mode[region, mode, 'logo']
            game = by_mode[region, mode, 'game']
            assert logo['game_loaded'] == 'False' and game['game_loaded'] == 'True'
            assert (int(logo['width']), int(logo['height']), float(logo['hz'])) == (640, lines, rate)
            assert (int(game['width']), int(game['height']), float(game['hz'])) == (512, 448, 59.94)
    print('All four firmware and VMODE boot samples passed')


def route():
    records = samples('first-route')
    for name in ('skip', 'play'):
        data = [r for r in records if r['route'] == name]
        assert all(int(a['call']) < int(b['call']) for a, b in zip(data, data[1:]))
        assert all(int(r['h']) == 448 for r in data)
        phases = list(dict.fromkeys(r['phase'] for r in data))
        assert phases == ['1A-movie', '1A-fight', 'interlude-load', 'interlude-movie',
                          'map', '1B-load', '1B-movie', '1B-play']
        for phase, final in (('1A-movie', 3715), ('interlude-movie', 2247), ('1B-movie', 1453)):
            movie = [r for r in data if r['phase'] == phase]
            assert all(int(r['w']) == 640 for r in movie)
            counter = max(int(r['movie']) for r in movie)
            if name == 'play':
                assert counter == final
            else:
                assert 0 < counter < final
        maps = [r for r in data if int(r['map_gray_last64']) >= 0]
        assert len(maps) == 1 and maps[0]['phase'] == 'map'
        assert int(maps[0]['map_gray_last64']) < 33
        play = [r for r in data if r['phase'] == '1B-play']
        assert all(int(r['stage']) == 1 and int(r['w']) == 512 for r in play)
        assert int(play[-1]['updates']) >= 121 and int(play[-1]['hp']) > 0
        assert len({r['act'] for r in play}) > 1 and len({r['y'] for r in play}) > 1
        print(name, 'route reached 1B and registered movement')


if __name__ == '__main__':
    layouts()
    effects()
    boot()
    route()
