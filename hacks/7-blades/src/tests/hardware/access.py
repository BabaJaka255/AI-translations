"""Validate effective address summaries gathered in private instrumented trials.

The trace includes address arithmetic and instruction identifiers. It does not
contain executable hooks. The sampled runs are for pointer safety, not timing.
"""
from collections import defaultdict
from ee import w, MEM, parts, regs
from evidence import rows

PROJECTILES={'303a8c','303a9c','303be8','303bf4','303cc0','303e7c','303e98','303eb0','303ec4'}


def sites():
    result=set()
    for name in ('words','calls','guards'):
        for r in rows(name):
            result.update(r.get('address_use',r.get('addresses')).split())
    assert len(result)==93 and PROJECTILES<=result
    return result


def decode(code):
    expected={}
    for addr in sites():
        op,s,*_=parts(w(code,int(addr,16)))
        name,size=MEM[op]
        expected[addr]=(name,regs[s],size)
    for name in ('live-access','negative-access','exercises-access'):
        for r in rows(name):
            assert (r['op'],r['base'],int(r['size']))==expected[r['pc']]


def validate(name,negative=False):
    seen=set()
    data=defaultdict(dict)
    tested=sites()
    for r in rows(name+'-access'):
        group=r.get('request',r.get('scenario'))
        pc=r['pc']
        assert pc in tested and pc not in data[group]
        data[group][pc]=r
        lo,hi,bits=[int(r[key],16) for key in ('lo','hi','bits')]
        n=int(r['n'])
        alignment=int(r['size'])
        assert n>0 and lo<=hi and (lo|hi|bits)==bits
        assert alignment in (1,2,4,8,16)
        # LDL/LDR and SDL/SDR are unaligned accesses. Their backing doubleword
        # lies within RAM for any address inside this page-aligned interval.
        ok=0x100000<=lo<=hi<=0x2000000-alignment and bits%alignment==0
        assert ok==bool(int(r['ok'])) and ok!=(negative and pc in PROJECTILES),(group,pc)
        assert r.get('bad_update','')==('' if ok else '199')
        if pc in PROJECTILES and not negative:
            assert 0x53d790<=lo<=hi<=0x53d8cf
        seen.add(pc)
    return data,seen


def stages():
    a,observed=validate('live')
    b,prior=validate('negative',negative=True)
    live=rows('live')
    early={r['request']:r for r in rows('early')}
    assert len(a)==len(live)==69 and set(a)==set(early)=={r['request']for r in live}
    assert len(observed)==29 and prior==observed
    for r in live:
        source=early[r['request']]
        for field in ('st','stage','player','gs','status','file_count','updates'):
            assert source[field]==r[field]
        assert int(r['max_hold'])<=3
        if r['request']=='39':
            # The player was defeated. This field is a signed halfword.
            assert int(r['hp'])-65536==-3
        else:
            assert 0<int(r['hp'])<=256
    total=sum(int(r['n'])for part in a.values()for r in part.values())
    assert total==56457129
    bad,=rows('negative')
    assert bad['status']=='play' and bad['updates']=='275' and bad['request']=='33'
    trigger,=rows('negative-trigger')
    assert trigger['pc']=='303a8c' and trigger['upd']=='199' and trigger['high']=='ffffe7da'
    assert set(b)=={'33'} and a['33'].keys()==b['33'].keys()
    assert a['33']['303a8c']['n']==b['33']['303a8c']['n']=='5500'
    assert a['33']['303a8c']['lo']=='0053d794' and a['33']['303a8c']['hi']=='0053d8c4'
    print('Historical branch flagged at 9 sites on update 199 despite playable state')
    print('Instrumented stage entries',len(live),'sampled accesses',total,'distinct sites',len(observed))
    return observed


def exercises():
    data,observed=validate('exercises')
    events={r['scenario']:r for r in rows('exercises')}
    assert observed==sites()-PROJECTILES
    assert data.keys()==events.keys()=={'bridge','fall','68','6B','C5','C6','3Bwatch','3Brefill'}
    for scenario,v in data.items():
        assert len(v)==int(events[scenario]['count'])
        assert int(events[scenario]['accesses'])==sum(int(r['n'])for r in v.values())
        assert events[scenario]['invalid']=='0' and events[scenario]['start']=='40'
        assert events[scenario]['player']=='004b66c8'
        if scenario in ('bridge','fall'):
            assert events[scenario]['stage']=='4' and events[scenario]['updates']=='912'
            assert v['2fe0ec']['n']==v['2fe61c']['n']=='6'
        if scenario in ('68','6B','C5','C6'):
            assert events[scenario]['stage']=='1'
    assert events['fall']['minY']=='-55.0'
    assert '2fe450' not in data['bridge'] and data['fall']['2fe450']['n']=='3'
    for scenario,probes in {
        '68':{'2da3b0':128,'2da3c0':128,'2da5d8':2560,'2da60c':2560},
        '6B':{'209aa8':416,'209b24':416,'209b90':416,'209bf8':416,'209c00':416,'209c0c':416},
        'C5':{'2dcb88':9,'2dccd4':10},
        'C6':{'2ddcac':8,'2ddcf0':8,'2ddda4':32,'2ddda8':32},
    }.items():
        for pc,n in probes.items():
            assert int(data[scenario][pc]['n'])==n
    for scene,pc,start,end in (
        ('C5','2dcb88',0x439e10,0x439e30),('C5','2dccd4',0x439e38,0x439e41),
        ('C6','2ddcac',0x43a030,0x43a037),('C6','2ddcf0',0x43a010,0x43a02c),
        ('68','2da5d8',0x5b3150,0x5b3b4f)):
        r=data[scene][pc]
        assert int(r['lo'],16)==start and int(r['hi'],16)==end
    boss=events['3Brefill']
    assert boss['heals']=='7' and boss['first3']=='6607' and boss['updates']=='6679'
    assert boss['phases'].endswith('/0/3') and '348bfc' not in data['3Bwatch']
    last=data['3Brefill']['348bfc']
    assert last['n']=='72' and last['lo']==last['hi']=='004bcf04'
    assert int(last['lo'],16)==int(boss['target'],16)+148
    total=sum(int(r['accesses']) for r in events.values())
    assert total==49188212
    print('Additional bridge, effect and 3B trials',total,'sampled accesses')
    return observed


def run():
    assert stages()|exercises()==sites()
    owners()
    retries=rows('continue')
    assert [(r['request'],r['probes'])for r in retries]==[('39','1'),('53','1'),('39','0')]
    for r in retries:
        assert r['status']=='resumed' and r['upd']=='185' and int(r['hp'])>0
        assert int(r['stopped'])>int(r['death']) and int(r['continued'])>int(r['prompt'])
        assert r['active_movies']=='1'
        if r['request']=='39':
            assert r['initial_hp']=='-3' and r['death']=='275'
    assert all(retries[0][k]==retries[2][k] for k in retries[0] if k!='probes')
    print('3B and 3J reached the Continue prompt and returned to play')
    print('All 93 flagged memory instructions observed at least once')


def owner_code(original,code):
    # Bridge locals and the two intermediate stack frames. These calls are
    # unchanged from the European program.
    for pc,x in {
        0x2fdd00:0x27bdfae0, 0x3bd308:0x27bdfff0, 0x3baf08:0x27bdffc0,
        0x3bb1b0:0x0c0e9536, 0x3bd310:0x0c0eebc2, 0x2ffc6c:0x0c0ef4c2,
        0x3000ec:0x0c0ef4c2, 0x3a54dc:0x24820174, 0x2fe5c4:0x0c0e9536,
        0x2ffd80:0x0c0e9536, 0x2fe5b8:0x8f84c9f4,
    }.items():
        assert w(original,pc)==w(code,pc)==x


def owners():
    """Distinguish temporary objects from invalid low addresses in the bridge trace."""
    summary=rows('owners')
    stack=rows('owners-stack')
    assert len(stack)==200 and len(summary)==85
    groups=defaultdict(int)
    for r in stack:
        assert (r['site'],r['parent'])==('3bb1b0','3bd310')
        frame=int(r['sp'],16)+0x40+0x10
        offset={'2ffc6c':0x20,'3000ec':0x30}[r['caller']]
        p=int(r['owner'],16)
        assert p==frame+offset and p+0x184<=frame+0x520<=0x200000
        groups[r['scene'],r['owner']]+=1
    assert sorted(groups.values())==[18,18,82,82]
    for r in summary:
        p=int(r['owner'],16)
        player=int(r['player'],16)
        assert int(r['dest'],16)==p+0x174 and player==0x4b66c8
        if r['role']=='stack':
            assert int(r['n'])==groups.pop((r['scene'],r['owner']))
        else:
            assert r['role']==('player' if p==player else 'actor')
            assert player<=p<player+428*324 and (p-player)%428==0
        if r['site'] in ('2fe5c4','2ffd80'):
            assert p==player
    assert not groups
    print('Resolved 200 low bridge object references to the original stack frame')
