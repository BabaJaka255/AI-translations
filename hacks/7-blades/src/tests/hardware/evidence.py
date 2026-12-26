"""Recheck the saved measurement tables. No emulator, BIOS, games or saves needed."""
from collections import Counter
import csv
from itertools import groupby
from ee import HERE, ROOT, sys


def rows(name):
    with (HERE/(name+'.csv')).open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def handoff():
    data=rows('handoff')
    before,after=([r for r in data if r['build']==b] for b in ('5','6'))
    assert len(before)==len(after)==37 and len(data)==74
    assert Counter(r['scene'] for r in before)=={'93':23,'33':14}
    halves=Counter()
    for i,(old,new) in enumerate(zip(before,after),1):
        for k in old:
            if k not in ('build','preflush_hits','sent'):
                assert old[k]==new[k],(i,k)
        assert int(old['event'])==i and int(old['queued']) in (1,2)
        assert old['movie']==old['consumer_frame']
        x=int(old['consumer_frame'])
        assert (x^(x>>6))&63==0
        assert int(old['preflush_hits'])==i and int(new['preflush_hits'])==0
        b=int(old['base'],16)
        chosen=int(old['pending'],16)
        assert old['sent']==old['pending']
        assert not b%64 and {chosen,int(new['sent'],16)}=={b,b+32768}
        halves[chosen-b]+=1
    assert halves=={0:18,32768:19}
    print('Forced VBlank overlap sent the pending packet in 37/37 RC5 and 0/37 RC6 observations')


def check_capture(name,kind):
    capture=rows(name)
    assert all(int(r['i'])==i for i,r in enumerate(capture))
    active=[r for r in capture if r['enabled']=='1' and r['width']=='640']
    for r in active:
        assert all(0<=int(r[k])<=2 for k in ('queued','status0','status1'))
        assert int(r['total'])==2 and r['valid']=='1'
        ptr=int(r['published'],16)
        base=int(r['allocation'],16)
        slot=int(r['which'])
        assert 0x100000<=base<=0x1ff0000 and base%64==0
        assert slot in (0,1) and ptr==base+32768*slot
        tag=int(r[('low','hi')[slot]],16)
        assert tag>>16==0x1000 and int(r['qend'],16)==0x70000000
        assert int(r['qlen'])==((tag&65535)+1)*16
        assert 128<=int(r['qlen'])+16<=32768
    assert {r['which'] for r in active}=={'0','1'}
    groups=[(int(n),max(int(r['movie']) for r in c)) for n,c in groupby(active,lambda r:r['filelen'])]
    maximum=max(int(r['qlen'])+16 for r in active)
    if kind=='startup':
        assert groups==[(4849668,359),(58654724,2994),(18595844,207)]
        assert (len(capture),len(active),maximum)==(11600,7319,128) and capture[-1]['width']=='512'
    else:
        skip=kind=='skip'
        assert groups==[(29523972,174 if skip else 1498),(32178180,217 if skip else 989)]
        assert (len(active),maximum)==((804,2768) if skip else (4996,4928))
        for scene in ('93','33'):
            assert any(r['key']=='8' for r in active if r['st']==scene)==skip
        play=[r for r in capture if r['st']==r['stage']=='33' and r['width']=='512' and int(r['upd'])>=2]
        assert [int(k) for k,g in groupby(play,lambda r:r['upd'])]==list(range(2,2291))
        assert all(int(r['canmove'])==int(int(r['upd'])>=199) for r in play)
        assert all(0<int(r['hp'])<=256 for r in play)
    return capture,active


def traces():
    check_capture('startup','startup')
    a,_=check_capture('rc5-watch','watch')
    b,_=check_capture('rc6-watch','watch')
    assert a==b and len(a)==11185 and len(a[0])==27
    print('Watch comparison matched all',len(a),'rows across',len(a[0]),'fields')
    canonical=None
    for attempt in range(1,4):
        old,active=check_capture(f'rc5-skip{attempt}','skip')
        new,current=check_capture(f'rc6-skip{attempt}','skip')
        assert active==current
        if canonical is None:
            canonical=active
        assert active==canonical
        assert (old==new)==(attempt==2)
        if old!=new:
            first=next(i for i,(x,y) in enumerate(zip(old,new)) if x!=y)
            assert first>int(active[-1]['i']) and int(old[first]['upd'])>=199
        print('Skip',attempt,'matched during playback, total samples',len(old),len(new),
              'final HP',old[-1]['hp'],new[-1]['hp'])
    print('All six skip runs matched for',len(canonical),'active movie samples and reached update 2290')


def run():
    if not __debug__:
        raise SystemExit('Enable Python assertions to run these tests')
    sys.path.insert(0,str(ROOT/'tests'))
    import rc5
    rc5.campaign_start(HERE/'route.csv')
    handoff()
    traces()


if __name__=='__main__':
    run()
