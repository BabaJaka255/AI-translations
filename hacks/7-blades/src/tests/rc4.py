"""Check recorded RC4 runs. No emulator, network or retail disc required."""
import csv
from collections import defaultdict
from itertools import groupby
from pathlib import Path


def read(name):
    with Path(__file__).with_name('rc4-' + name + '.csv').open(newline='') as f:
        return list(csv.DictReader(f))


def groups(name, key):
    grouped = defaultdict(list)
    for row in read(name):
        grouped[row[key]].append(row)
    return grouped


def changes(rows, key):
    return [int(k) for k, _ in groupby(rows, lambda r: r[key])]


def combat():
    samples = groups('combat', 'scenario')
    for scenario, count in [('1B-first', 425), ('1B-repeat', 390), ('1A', 325)]:
        rows = samples[scenario]
        assert len(rows) == count
        start = int(rows[0]['call'])
        for i, r in enumerate(rows):
            assert int(r['call']) == start + i
            for k in ('update', 'action', 'hp', 'x', 'y', 'z', 'sp', 'tex'):
                assert r['before_' + k] == r['after_' + k], (scenario, i, k)
        if scenario.startswith('1B'):
            old = max(int(r['before_spikes']) for r in rows)
            new = max(int(r['after_spikes']) for r in rows)
            print(scenario, 'peak high-contrast edges in lower 90 rows', old, 'to', new)
            assert old > 1500 and new < 350
    first = {int(r['call']): r for r in samples['1B-first']}
    assert int(first[2241]['before_spikes']) == 4154
    assert int(first[2241]['after_spikes']) == 0
    assert int(first[2433]['before_spikes']) == 315
    assert int(first[2433]['after_spikes']) == 0
    print('1,140 paired combat calls passed')

    sword = read('sword')
    assert len(sword) == 2111
    assert all(int(r['tbp'], 16) == 0x68a20700 for r in sword)
    assert changes(sword, 'actual') == [0, 1, 2, 3, 4, 5, 6, 8, 9]
    assert '0x20a2a8' in sword[1200]['fx']
    assert '0x2d9f08' in sword[1392]['fx']
    assert int(sword[1392]['action']) == 294
    print('1B windup, burst, previous-frame texture and tally passed')


def drawing():
    flare = groups('flare', 'build')
    for k, rows in flare.items():
        assert len(rows) == 245
        heights = [int(r['depthy']) for r in rows]
        if k == 'RC3':
            assert heights[0] == 490 and max(heights) == 511
        else:
            assert k == 'RC4' and heights[0] == 447
            assert all((y & ~3) + 3 < 448 for y in heights)
    assert set(flare) == {'RC3', 'RC4'}
    effects = groups('effects', 'effect')
    assert len(effects) == 23
    for effect, rows in effects.items():
        assert (len(rows) == 2 if effect == '7D' else len(rows) >= 30)
        assert int(rows[-1]['upd']) > int(rows[0]['upd'])
        assert len(rows) == 208 or int(rows[-1]['state']) == 65535
        if 0x8c <= int(effect, 16) <= 0x96:
            assert int(rows[-1]['age']) == 104
    print('Lens readback and 23 isolated drawing routines passed')


def aircraft(rows):
    assert all(int(r['w']) == 512 and int(r['h']) == 448 for r in rows)
    assert all(int(r['player']) == 0x4b66c8 for r in rows)
    assert all(0 < int(r['hp']) <= 256 for r in rows)
    assert changes(rows, 'upd') == list(range(int(rows[0]['upd']), int(rows[-1]['upd']) + 1))
    assert int(rows[-1]['upd']) >= 2200
    assert next(int(r['upd']) for r in rows if r['enabled'] == '1') == 199
    assert all(int(r['first']) == min(398, int(r['upd']) * 2) for r in rows)
    slots = [(int(k), int(next(g)['upd'])) for k, g in groupby(rows, lambda r: r['index'])]
    assert [k for k, _ in slots[:21]] == list(range(20)) + [0]
    assert [u for _, u in slots[1:21]] == [199 - round(n * 6 / 5) for n in range(160, 0, -8)]
    assert len({r['x'] for r in rows if int(r['upd']) > 200}) > 100
    assert len({r['z'] for r in rows if int(r['upd']) > 200}) > 100
    requests = [(int(k), int(next(g)['sectors'])) for k, g in groupby(rows, lambda r: r['lba'])]
    start = requests.index((2149574, 288))
    assert requests[start:start + 3] == [(2149574, 288), (2149862, 224), (2150086, 256)]
    wrap = requests.index((2149574, 50))
    assert wrap > start and requests[wrap - 1] == (2151878, 207)
    assert requests[wrap + 1] == (2149623, 257)
    return len(slots) - 1


def transition():
    for kind, rows in groups('flyover', 'path').items():
        assert int(rows[0]['stage']) == 4 and int(rows[0]['clear']) > 0
        clips = [(int(k), max(int(x['movie']) for x in g)) for k, g in
                 groupby((r for r in rows if r['w'] == '640'), lambda r: r['st'])]
        assert clips == ([(93, 1498), (33, 989)] if kind == 'watch' else [(93, 172), (33, 217)])
        play = [r for r in rows if r['stage'] == '33' and r['w'] == '512' and int(r['upd']) >= 2]
        assert len(play) == 4451 and aircraft(play) == 60
        print(kind, 'passed 2A update', play[-1]['upd'], 'and three UFO attack cycles')

    stream = read('stream')
    assert len(stream) == 1750
    for i, r in enumerate(stream):
        assert int(r['i']) == i
        for field in 'stage tick upd key hp x z phase delay idx crc'.split():
            assert r['normal_' + field] == r['stalled_' + field], (i, field)
    assert sum(bool(r['normal_crc']) for r in stream) == 292
    assert {int(r['stalled_request']) for r in stream[-1600:]} == {2150086}
    assert int(stream[-1]['normal_request']) == 2151366
    print('Isolated reader interruption matched 1,750 gameplay samples and 292 frame checksums')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions to run these tests')
    combat()
    drawing()
    transition()
