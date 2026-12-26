"""Replay the recorded checks without either game disc. Run with Python 3."""
import csv
from pathlib import Path


def read(name):
    with Path(__file__).with_name(name+'.csv').open() as f:
        return [{key:float(value) for key,value in r.items()} for r in csv.DictReader(f)]


def positions(name):
    return {r['motion']:(r['x'], r['y'], r['z']) for r in read(name) if 14 <= r['motion'] <= 20}


for name, base, other in [('hafter3',16384,None), ('hafter5',0,None),
                          ('irepeat841',0,'next'), ('irepeat842',-32768,'prev'),
                          ('irepeat843',0,None)]:
    data = read(name)
    for step in range(13, 21):
        delta = 2048*(20-step)
        assert any(r['swing']==step and r['angle']==base-delta and
                   (not other or r[other]==-32768-base+delta) for r in data)
    assert data[-1]['angle']==base and data[-1]['motion']==-1
for a,b in [('hjp3','hafter3'), ('hjp5','hafter5'), ('ijp1','irepeat841')]:
    left,right = positions(a),positions(b)
    assert len(left.keys() & right.keys())>=5 and left[20]==right[20]
    assert all(left[i]==right[i] for i in left.keys() & right.keys())
print('2H and 2I door angles, linked panels and sampled player coordinates passed')

for name, frame in [('repeat84',479),('repeat6',2309)]:
    data=read(name)
    assert data[-1]['movie']==frame and data[-1]['updates']>=15
    active=[r for r in data if 10<r['movie']<frame-10]
    assert {r['active']-r['base'] for r in active}=={0,32768}
    assert any(r['qwc']>6 for r in active)
    assert all(0<r['qwc']<2048 for r in active)
print('Caption buffers, 2I and 2T gameplay entry passed')

for state,count in ((0,6),(3,20)):
    data=read('rc-53')
    pulses={int(r['counter']) for r in data if r['state']==state and
            r['age']==0 and r['life']==6 and r['strength']==32}
    assert pulses=={round(36*i/5) for i in range(1,count+1)}
print('3B pulse timing in both states passed')

for stage,converted,duration in [(27,'rc',210),(88,'fix',280)]:
    for name in ('jp',converted):
        data=read('eg'+name+str(stage))
        first=next(r for r in data if r['state']==1)
        end=next(r for r in data if r['state']==2)
        assert first['pad']==0 and end['pad']==1
        assert first['counter']==1 and end['counter']==duration
        assert end['updates']-first['updates']+1==duration
print('3C and 3G control return passed')

for routine, release in [('209138',77),('20baa0',153),('2da810',241),
                         ('2dab58',241),('2dad58',181),('2dc838',158)]:
    data = read('fx'+routine)
    assert all(r['routine']==int(routine,16) for r in data)
    assert data[-1]['state']==65535 and data[-1]['age']==release+1
    assert all((r['x'],r['y'],r['width'],r['height'])==(256,224,512,448) for r in data)
    assert all(abs(r['sx']-.8)<1e-6 and abs(r['sy']-.95)<1e-6 for r in data)
    if routine=='2dc838':
        # The dispatcher increments age after calling the effect.
        # A sample can also land after the next update starts but before
        # effect dispatch. The renderer restores its default focal length then.
        origin = data[0]['updates']
        focal = {}
        for r in data:
            lag = r['updates']-origin-r['age']
            assert lag in (0,1)
            if lag==0 and r['age']>0:
                focal[int(r['age'])-1]=r['focal']
        assert len(focal)==159
        for age in (55,56,140,141,158):
            assert age in focal
        for age,value in focal.items():
            expected = 512-min(320,age*320/56) if age<141 else 512
            assert abs(value-expected)<.001, (age,value,expected)
print('Six effect lifetimes and zoom projection passed')
