"""Check the Street 1 regression and optionally compare RC4 and RC5 images."""
from collections import defaultdict
import csv
import hashlib
from itertools import groupby
from pathlib import Path
import sys

from rc4 import aircraft, changes


def groups(name, key):
    entries = defaultdict(list)
    with Path(__file__).with_name('rc5-' + name + '.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            entries[row[key]].append(row)
    return entries


def addresses():
    probes = groups('pointers', 'build')
    before, after = probes['RC4'], probes['RC5']
    assert len(before) == len(after) == 490
    assert changes(after, 'upd') == list(range(104, 350))
    assert before[0]['address'] == after[0]['address'] == '0x0'
    # First sample after loading precedes the start of the probe.
    for old, new in zip(before[1:], after[1:]):
        for field in 'i upd first delay index enabled lba size'.split():
            assert old[field] == new[field]
        assert int(new['address'], 16) == 0x53d790
        if int(old['upd']) < 199:
            assert all(old[k] == new[k] for k in old if k != 'build')
        else:
            assert int(old['address'], 16) == (int(old['delay']) - 0x2870) & 0xffffffff
    for field, when in [('address', 199), ('projectile_crc', 199), ('crc', 201)]:
        assert next(int(a['upd']) for a, b in zip(before, after) if a[field] != b[field]) == when
    print('The RC4 address fails at update 199. All 489 live RC5 samples use 0x53d790.')


def play():
    routes = groups('flyover', 'path')
    assert set(routes) == {'watch', 'skip'}
    for name, rows in routes.items():
        assert int(rows[0]['stage']) == 4 and int(rows[0]['clear']) > 0
        assert all(int(row['i']) == i for i, row in enumerate(rows))
        clips = [(int(k), max(int(x['movie']) for x in g)) for k, g in
                 groupby((r for r in rows if r['w'] == '640'), lambda r: r['st'])]
        assert clips == ([(93, 1498), (33, 989)] if name == 'watch' else [(93, 172), (33, 217)])
        active = [r for r in rows if r['stage'] == '33' and r['w'] == '512' and int(r['upd']) >= 2]
        assert len(active) == 4451 and aircraft(active) == 60
        print(name, 'passed three attack cycles and the music read wrap through update', active[-1]['upd'])
    milestones = groups('milestone', 'stage')['1']
    assert changes(milestones, 'kills') == [49, 50]
    assert all(int(r['effect'], 16) == 0x68a20700 for r in milestones)
    print('Normal combat reached 50 defeats')


def campaign_start(path=None):
    """Follow the recorded cold boot through 1E and the 2A flyover."""
    with (path or Path(__file__).with_name('rc5-route.csv')).open(newline='') as f:
        trace = list(csv.DictReader(f))
    assert all(int(r['i']) == i for i, r in enumerate(trace))
    assert any(r['st'] == '1000' for r in trace[:2000])
    sequence = {0: 0, 1: 1, 2: 2, 3: 2, 4: 4, 33: 33}
    play = [r for r in trace if r['w'] == '512' and int(r['upd']) >= 2
            and r['player'] == '4941512' and int(r['st']) == sequence.get(int(r['stage']))]
    assert changes(play, 'stage') == list(sequence)
    assert all(r['h'] == '448' and 0 < int(r['hp']) <= 256 for r in play)
    stages = {int(n): list(rows) for n, rows in groupby(play, lambda r: r['stage'])}
    for n, rows in stages.items():
        start = 2 if n != 3 else int(stages[2][-1]['upd']) + 1
        assert changes(rows, 'upd') == list(range(start, int(rows[-1]['upd']) + 1))
        if n != 33:
            assert any(int(r['clear']) for r in rows)
    bursts = changes(stages[1], 'action').count(294)
    assert bursts >= 1
    assert all(int(r['effect'], 16) == 0x68a20700 for r in play)
    assert changes(play, 'kills') == sorted(set(int(r['kills']) for r in play))
    # A single attack can take the count from 49 to 54.
    assert int(stages[1][-1]['kills']) < 50 <= int(stages[2][-1]['kills'])
    assert float(stages[4][0]['z']) <= 155 and float(stages[4][-1]['z']) >= 1870
    span = [r for r in stages[4] if 450 <= float(r['z']) <= 670]
    assert span and min(float(r['y']) for r in span) >= 0
    assert int(stages[4][0]['g3']) == 800 and int(stages[4][-1]['g3']) > 32767
    movies = [r for r in trace if r['st'] in ('93', '33') and r['w'] == '640']
    assert all(r['k'] == '0' for r in movies)
    assert [(int(n), max(int(r['movie']) for r in rows))
            for n, rows in groupby(movies, lambda r: r['st'])] == [(93, 1498), (33, 989)]
    assert aircraft(stages[33]) == 60
    assert int(stages[33][-1]['upd']) == 2300
    print(len(trace), 'controller samples from boot,', bursts,
          '1B bursts, bridge clear and three Street 1 attack cycles')


def bridge_recovery():
    """Check the separate controller run that deliberately missed the crossing."""
    with Path(__file__).with_name('rc5-river.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    assert all(int(r['i']) == i and r['stage'] == '4' for i, r in enumerate(rows))
    assert changes(rows, 'upd') == list(range(42, 1704))
    assert changes(rows, 'dropped') == [0, 1]
    assert all(0 < int(r['hp']) <= 256 for r in rows)
    assert float(rows[0]['y']) == 0 and float(rows[0]['z']) < 160
    low = min(range(len(rows)), key=lambda i: float(rows[i]['y']))
    assert float(rows[low]['y']) == -55
    slope = next(i for i, r in enumerate(rows) if i > low and float(r['x']) < 200)
    assert float(rows[slope]['y']) < -30
    assert any(float(r['x']) < 200 and float(r['y']) == 0 for r in rows[slope:])
    assert float(rows[-1]['y']) == 0 and float(rows[-1]['z']) > 805
    assert 670 < float(rows[-1]['x']) < 690 and int(rows[-1]['hp']) == 106
    print('Recovered after falling off the bridge and rejoined the road with 106 HP')


def checkpoint_skip():
    """Independent skip test using a native RC5 checkpoint before the 1E exit."""
    with Path(__file__).with_name('rc5-skip.csv').open(newline='') as f:
        rows = list(csv.DictReader(f))
    assert all(int(r['i']) == i for i, r in enumerate(rows))
    assert rows[0]['stage'] == '4' and rows[0]['upd'] == '2180' and rows[0]['clear'] == '0'
    assert any(r['stage'] == '4' and int(r['clear']) for r in rows)
    movies = [r for r in rows if r['w'] == '640']
    assert changes(movies, 'st') == [93, 33]
    for scene, end in [('93', 174), ('33', 217)]:
        clip = [r for r in movies if r['st'] == scene]
        assert any(r['k'] == '8' for r in clip)
        assert max(int(r['movie']) for r in clip) == end
    active = [r for r in rows if r['stage'] == '33' and r['w'] == '512' and int(r['upd']) >= 2]
    assert aircraft(active) == 60
    assert active[-1]['upd'] == '2300'
    print('RC5 checkpoint passed both skips, three attack cycles and the music read wrap')


def compare(old, new):
    offset = 0x1ec908
    a, b = hashlib.sha256(), hashlib.sha256()
    with open(old, 'rb') as prior, open(new, 'rb') as current:
        position = 0
        while True:
            left, right = prior.read(4 << 20), current.read(4 << 20)
            if not left and not right:
                break
            a.update(left)
            b.update(right)
            if position <= offset < position + len(left):
                i = offset - position
                assert left[i] == 0x3f and right[i] == 0x3e
                left = left[:i] + b'\x3e' + left[i + 1:]
            assert left == right, position
            position += len(left)
    assert position == 4656926720
    assert a.hexdigest() == 'e54c418ca0a5b40cad8363909f2ef4cc234d424c303dc2f50a70396d7f77bae0'
    assert b.hexdigest() == 'a72fc80c0a2faa1f8778d1b7902c2f85e724c0889a6d23b90bd21724c2918c66'
    print('One byte differs at ISO offset', hex(offset))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable Python assertions to run these tests')
    addresses()
    play()
    campaign_start()
    bridge_recovery()
    checkpoint_skip()
    if len(sys.argv) != 1:
        compare(*sys.argv[1:])
