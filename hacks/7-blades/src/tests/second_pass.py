"""Verify the additional PAL, Japan, previous release and revised timing captures."""
import csv
from pathlib import Path
from statistics import median


def read(name):
    with (Path(__file__).parent/'timing'/(name+'.csv')).open() as f:
        return [{k: float(v) for k,v in row.items()} for row in csv.DictReader(f)]


def check_clocks():
    for tag in ('lock3','lock15'):
        for version in ('jp','pal','rc1','rc2'):
            rows = read(version+'-'+tag)
            live = [r for r in rows if r['cooldown'] > 0]
            if tag=='lock15':
                assert all(r['cooldown']==r['partner'] for r in live)
            if version=='rc1':
                assert all(r['cooldown']==50 for r in live) and rows[-1]['cooldown']==50
                assert live[-1]['frame']-live[0]['frame']>=65
            elif version=='pal':
                assert max(r['cooldown'] for r in live)==49 and rows[-1]['cooldown']<10
            else:
                assert max(r['cooldown'] for r in live) in (59,60)
                assert len({r['frame']+r['cooldown'] for r in live})==1
                assert rows[-1]['cooldown']==0
    for tag in ('normal','slow','freeze','pause'):
        rows = read('2i-'+tag)
        assert {r['door0'] for r in rows}==set(range(61))
        assert all(r['door0']==r['door45']==r['other0']==r['other10'] for r in rows)
        assert all(0<=r['whole']-r['delivered']<=1 for r in rows)
        # A read can land between the clock and the mission callback.
        ends = {r['door0']+r['delivered'] for r in rows if r['door0']>0}
        assert max(ends)-min(ends)<=1
        assert all(a['door0']>=b['door0'] for a,b in zip(rows,rows[1:]))
        assert rows[-1]['door0']==0
        if tag=='slow':
            assert any(r['mode']==1 and r['mult']>=4 for r in rows)
        if tag=='freeze':
            assert any(r['mode']==2 and r['duration']>=10 for r in rows)
        if tag=='pause':
            paused = [r for r in rows if int(r['flags'])&1]
            assert len(paused)>40 and len({r['door0'] for r in paused})==1
    paused = [r for r in read('pause84') if int(r['flags'])&1]
    assert len(paused)>=80 and {r['ticks'] for r in paused}=={217}
    assert read('pause84')[-1]['ticks']>217
    print('Single and paired 2H locks, both 2I tables, slow motion, stop and pause passed')


def check_effects():
    # Post-increment ages at release. The 6B tail is a second, nested timer.
    for key, old, new in [('75',14,17),('b5',51,62),('6b',78,78),
                          ('68',60,72),('79',122,122),('74',17,21)]:
        for version in ('jp','rc1','rc2'):
            rows = read(version+'-fx'+key)
            assert rows[-1]['state']==65535
            assert rows[-1]['age']==(old if version=='rc1' else new)
            if key=='6b':
                assert max(r['tail'] for r in rows)==(13 if version=='rc1' else 16)
            if version=='rc2' and key in ('75','b5'):
                assert {r['gain'] for r in rows}==set(range(0,129,8))
    print('Six effect release ages, two gain ramps and the 6B tail passed')


def check_field():
    rows = read('brake')
    fast = [r for r in rows if r['m3c']>1.299 and r['action']==3]
    speed = median(30*(b['x']-a['x'])/(b['clock']-a['clock'])
                   for a in fast for b in fast if b['clock']-a['clock']>=8)
    assert 38.94<speed<39.02
    assert next(r['clock'] for r in read('early') if r['m3c']>0)==30.5
    for tag,x,z in [('side',644.5,144.5),('stop',680,84.5),('slide',None,64.5)]:
        r = read(tag)[-1]
        assert (x is None or abs(r['x']-x)<.01) and abs(r['z']-z)<.01 and r['hp']==256
    rows = read('wait')
    start = next(r for r in rows if r['count']>-10000)
    origin = start['updates']-start['count']
    for i in range(6):
        first = next(r for r in rows if r['updates']>=origin-29 and r[f'group{i}']==0)
        assert first['updates']-origin==i*30
    for i,n in enumerate([11,20,30,41,50,60,71,80,90,101,110,120,131],1):
        first = next(r for r in rows if r[f'part{i}']!=9999)
        assert abs(first['count']-n)<=1
    assert all(any(r[f'row{i}']!=0x02020202 for r in rows) for i in range(36,64))
    jump = read('retry')
    assert min(r['hp'] for r in jump)==256
    assert max(r['y'] for r in jump if r['z']>600)>10
    assert jump[-1]['z']>750 and jump[-1]['y']==2.5
    print('1E movement, walls, bridge breaks, deck collision changes and assisted crossing passed')


def check_routes():
    full = read('2q')
    first = next(r for r in full if r['exitCounter'])
    assert first['timer']==1800 and first['spawns']<50
    cap = next(r for r in read('2q-cap') if r['exitCounter'])
    assert cap['spawns']==50 and cap['timer']<1800
    print('2Q timeout and assisted spawn cap passed')


def check_other_missions():
    rows = read('idle')
    changes = [int(b['countdown']) for a,b in zip(rows,rows[1:]) if a['index']!=b['index']]
    expected = [round(9.6*n) for n in range(20,0,-1)]
    assert len(changes)==20 and all(abs(a-b)<=1 for a,b in zip(changes,expected))
    assert all(r['period']==30 and r['limit']==901 for r in rows)
    assert any(r['countdown']==199 for r in rows)
    rows = read('sky')
    for lo,hi,rate in [(20,340,5400),(380,680,2700)]:
        part = [r for r in rows if lo<=r['updates']<=hi]
        a,b = part[0],part[-1]
        assert abs((b['blend']-a['blend'])*rate-(b['updates']-a['updates']))<2
    assert rows[-1]['blend']==1 and max(r['blend'] for r in rows)==1
    print('2A opening salvo and both 2U sky rates passed')


def check_particles():
    for name,frames in [('pal',60),('v2',60),('trial',72)]:
        data = read('wind-'+name)
        times = [next(r['frame'] for r in data if r['life']==v) for v in (80,60,40,20)]
        assert times[-1]-times[0]==frames
        assert all(b-a==frames//3 for a,b in zip(times,times[1:]))
    data = [r for r in read('wind-trial') if 20<=r['life']<=80]
    expiry = {r['age']-(int(r['age'])+2)//6+150+r['life'] for r in data}
    assert max(expiry)-min(expiry)<=1
    print('1C particle lifetime matched PAL over the measured interval')


def check_cues():
    for phase,caption in ((35,54),(37,22)):
        data = read('v-'+str(phase))
        resets = [b['updates'] for a,b in zip(data,data[1:]) if b['age']<a['age']]
        assert len(resets)==3 and all(b-a==108 for a,b in zip(resets,resets[1:]))
        assert max(r['age'] for r in data)==108 and data[-1]['caption']==caption
    data = read('53')
    for state,count in ((0,6),(3,20)):
        pulses = {r['counter'] for r in data if r['state']==state and
                  r['age']==0 and r['life']==6 and r['strength']==32}
        assert pulses=={round(36*n/5) for n in range(1,count+1)}
    print('Both 2V repeats and 3B vibration schedules passed')


def check_doors():
    for name,base,other in (('h-3',16384,None),('h-5',0,None),
                            ('i-1',0,'next'),('i-2',-32768,'prev'),('i-3',0,None)):
        data = read(name)
        for step in range(13,21):
            delta = 2048*(20-step)
            assert any(r['swing']==step and r['angle']==base-delta and
                       (not other or r[other]==-32768-base+delta) for r in data), (name,step)
        assert data[-1]['angle']==base and data[-1]['motion']==-1
    print('Fresh 2H and 2I door movements and linked panels passed')


def check_control():
    for stage,total in ((27,210),(88,280)):
        rows = read('eg-'+str(stage))
        active = [r for r in rows if r['state']==1]
        end = next(r for r in rows if r['state']==2)
        assert active[0]['counter']==1 and active[0]['pad']==0
        assert end['counter']==total and end['pad']==1
        # Counter and stage index are written at separate points within an update.
        assert abs(end['updates']-active[0]['updates']+1-total)<=1
        assert {r['updates']-r['counter'] for r in active}<={59,60}
    data = read('3f')
    start = next(r for r in data if r['active']==1)
    end = next(r for r in data if r['done']==1)
    assert start['pad']==0 and end['pad']==1
    assert end['updates']-start['updates']==90 and max(r['count'] for r in data)==89
    print('3C, 3F and 3G control return passed')


def check_loading():
    for tag,frame in (('movie6',2309),('movie84',479)):
        data = read(tag)
        assert data[-1]['movie']==frame and data[-1]['updates']>=15
        active = [r for r in data if 10<r['movie']<frame-10]
        assert {r['active']-r['base'] for r in active}=={0,32768}
        assert any(r['qwc']>6 for r in active) and all(0<r['qwc']<2048 for r in active)
    title = read('boot')[-1]
    assert title['state']==1000 and title['frame']==2994
    play = read('story')[-1]
    assert play['frame']==3715 and play['map'] and play['player']==0x4b66c8 and play['ticks']>=45
    combat = [r for r in read('fight') if r['player']>0]
    assert all(r['reader']==0x9462ffe6 for r in combat)
    assert any(r['action']==211 for r in combat)
    assert combat[-1]['player']<combat[0]['player']
    assert all(a['tick']<=b['tick'] for a,b in zip(combat,combat[1:]))
    assert max(r['update']-r['tick'] for r in combat)<10
    retries = read('combat1a')
    assert all(r['reader']==0x9462ffe6 and r['stage']==0 for r in retries)
    assert all(retries[0][k]>0 for k in 'abcd')
    assert sum(retries[-1][k]==0 for k in 'abcd')==3
    assert retries[-1]['boss']>0 and retries[-1]['clear']==0
    assert all(a['tick']<=b['tick'] for a,b in zip(retries,retries[1:])
               if a['try']==b['try'])
    print('Opening, normal 1A entry, combat and both caption handoffs passed')


def check_ninja():
    data = read('ninja')
    assert all(data[0][name]==96 for name in ('ninja6','ninja13','ninja20'))
    won = next(i for i,r in enumerate(data) if r['stage']==5 and r['clear']>=1)
    assert all(data[won][name]==0 for name in ('ninja6','ninja13','ninja20'))
    assert data[won]['hp']>0
    after = data[won:]
    assert len({r['attempt'] for r in after})==1
    assert any(r['state']==6 and r['stage']==5 for r in after)
    movie = [r for r in after if r['stage']==6]
    assert movie[0]['movie']==0 and movie[-1]['movie']==2309
    assert all(a['movie']<=b['movie'] for a,b in zip(movie,movie[1:]))
    assert all(r['buttons']==0 for r in movie)
    assert movie[-1]['ticks']>=90 and movie[-1]['map'] and movie[-1]['player']==0x4b66c8
    print('Sky Ninja clear, automatic transition through movie 2309 and 2T map reload passed')


def check_exit():
    fade = read('fxc3')
    assert fade[-1]['age']==21 and fade[-1]['state']==65535
    early,full = read('reset-early'),read('reset-full')
    assert max(r['age'] for r in early)==50 and early[-1]['age']==0
    assert early[-1]['state']==80 and full[-1]['state']==1000
    assert max(r['age'] for r in full)==59 and full[-1]['age']==0
    pressed = next(r['frame'] for r in full if r['buttons']==0x90f)
    assert full[-1]['frame']-pressed==60
    print('C3 exit fade and two-second soft reset passed')


if __name__ == '__main__':
    check_clocks()
    check_effects()
    check_field()
    check_routes()
    check_other_missions()
    check_particles()
    check_cues()
    check_doors()
    check_control()
    check_loading()
    check_ninja()
    check_exit()
