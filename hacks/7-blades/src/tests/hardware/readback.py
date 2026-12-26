"""Validate release measurements independently from the game and emulator."""
from collections import defaultdict, Counter
import csv
from ee import ROOT, w
from evidence import rows
from chains import layout

GAME_IDS=set(range(90))-{3,11,17,21,26,28,29,31,37,38,40,44,47,51,58,63,67,72,73,77,78}
MENU=0x3b50a0
GS='0/10/112/447 56/10/112/447'


def dispatch(code):
    indices={n for n in range(1000)if w(code,0x514820+4*n)!=MENU}
    assert indices==GAME_IDS|set(range(92,124))
    assert [w(code,0x514820+4*n) for n in range(1000,1016)]==[
        0x3b3e54,0x3b3f24,0x3b3f70,0x3b4000,0x3b4094,0x3b40ac,0x3b4114,0x3b40d8,
        0x3b4174,0x3b4900,0x3b3e3c,0x3b50a0,0x3b3ee0,0x3b3f0c,0x3b48e4,0x3b5064]
    assert w(code,0x3b3e18)==0x2ca203f8
    assert w(code,0x43ec30)==0x00474643
    assert (w(code,0x3b3e4c),w(code,0x3b3e50))==(0x100000c7,0x240503e9)
    # None of the observation hooks are in the disc.
    assert w(code,0x2f3de4)==0x0c0f07e2 and w(code,0x38ca5c)==0x0c0eff5e
    assert w(code,0x2f3ecc)==0x0c0f7f78 and w(code,0x2f3ed4)==0xaf90d194
    assert w(code,0x303908)==0x1060003e


def manifest():
    with (ROOT/'audit.csv').open(newline='')as f:
        catalog={r['movie'][7:].lower():r for r in csv.DictReader(f)}
    assert len(catalog)==94
    return catalog


def loaded(name):
    return len(name)>4 and name[4]=='1' and name[2]=='/'


def subtitles():
    captures=rows('captions')
    expected=manifest()
    assert len(captures)==3650 and len({r['script']for r in captures})==216
    assert sum(int(r['overlap']) for r in captures)==4
    assert sum(int(r['past_end']) for r in captures)==9
    assert max(int(r['longest']) for r in captures)==47
    for letter,n,peak in [('C',1217,5568),('F',1209,6208),('G',1224,5968)]:
        data=[r for r in captures if r['script'].endswith(letter)]
        assert len(data)==n and max(int(r['bytes_used']) for r in data)==peak
    maxima=defaultdict(lambda:128)
    for r in captures:
        assert int(r['bytes_used'])==128+80*int(r['glyphs'])<=32768
        assert 0<int(r['longest'])<80 and int(r['lines']) in (1,2)
        assert int(r['peak_local'])<=384
        assert int(r['start'])<int(r['end'])
        name=r['movie'][7:].lower()
        if r['past_end']=='1':
            assert int(r['start'])==106170 and int(r['end'])==107970
        else:
            assert int(r['end'])<=int(expected[name]['jp_frames'])
            if r['script'].endswith('.GSC'):
                maxima[name]=max(maxima[name],int(r['bytes_used']))
    print('Checked measurements for 3650 cues. Largest chain 6208 of 32768 bytes')
    return maxima


def movies():
    files=manifest()
    caps=subtitles()
    data=rows('movies')
    assert len(data)==len(files) and {r['movie']for r in data}==files.keys()
    stream={r['movie'][7:].lower():r for r in rows('streams')}
    assert stream.keys()==files.keys()
    assert sum(int(r['packets'])for r in stream.values())==191462
    assert sum(int(r['members'])for r in stream.values())==14838
    assert min(int(r['extra'])for r in stream.values() if int(r['members']))==844
    assert min(int(r['read_margin'])for r in stream.values())==144
    loaded_files=[r for r in stream.values() if r['mapped']]
    assert len(loaded_files)==66 and min(int(r['map_margin'])for r in loaded_files)==1252992
    for r in loaded_files:
        assert int(r['mapped'],16)+0x2a340==int(r['destination'],16)
        assert int(r['mapped'],16)-0x990800==int(r['map_margin'])
    peaks={}
    for r in data:
        k=r['movie']
        x=files[k]
        assert r['mode']=='normal' and r['status']==('next' if k=='m0.pss' else 'exit')
        assert (r['frames'],r['height'],r['bytes'])==(x['jp_frames'],x['jp_height'],x['out_bytes'])
        n,used=layout(640,int(r['height']))
        assert int(r['tiles'])==n and int(r['bytes_used'])==used==int(stream[k]['field_bytes'])
        assert int(r['tag_hashes'])==1 and int(r['checks'])>=1
        assert int(r['base'],16)%64==0
        assert int(r['packet_bytes'])==caps[k]
        assert min(int(r['low']),int(r['high']))>0 and int(r['swaps'])>0
        assert int(r['nonempty'])<=int(r['active']) and int(r['distinct'])>0
        assert int(r['active'])==int(r['low'])+int(r['high'])==int(r['disabled'])-int(r['first'])
        assert int(r['returned'])>=int(r['disabled'])
        assert int(r['last'])==int(r['frames'])-1-int(r['missed'])
        if loaded(k):
            assert int(r['last'])==12 and r['audio']=='0'
        else:
            assert int(r['missed'])=={'m1.pss':2,'g2/g0090_2d.pss':1}.get(k,0)
            assert r['audio']=='1'
        assert int(r['max_repeat'])<=940
        peaks[k]=int(r['packet_bytes'])
    assert sum(loaded(k)for k in files)==18
    print('All 94 playback probes exited,',sum(int(r['active'])for r in data),'active samples,',
          sum(int(r['checks'])for r in data),'video chain inspections')
    return peaks


def levels(name,peaks):
    early=name=='early'
    info=rows(name)
    parts=rows(name+'-files')
    assert len(info)==69 and len(parts)==70
    assert {int(r['request']) for r in info}==GAME_IDS
    lookup=defaultdict(list)
    catalog={r['movie'][7:].lower():r for r in rows('streams') if int(r['members'])}
    assert len(catalog)==66
    assert {r['file'] for r in parts if r['load']=='1'}==catalog.keys()
    for r in parts:
        n=int(r['request'])
        lookup[n].append(r['file'])
        assert int(r['base'],16)%64==0 and int(r['lower'],16)-int(r['base'],16)==0x240000
        assert int(r['highest'])<=peaks[r['file']]
        if not early:
            assert r['press']=='-1' and r['invalid']=='0' and r['checked']==r['active']
            assert r['max_tags']=='1' and int(r['full_chain'])>=1
            assert int(r['highest'])==peaks[r['file']]
        if r['load']=='0':
            assert n==82 and r['file']=='y0/y0150.pss' and r['members']=='0'
            assert r['verified']=='none' and r['latch']=='-1'
            continue
        f=catalog[r['file']]
        assert r['load']=='1' and r['slot']=='61' and r['members']==f['members']
        assert r['verified']=='table+body'
        assert int(r['dest'],16)==int(f['destination'],16)
        assert int(r['slack'])==int(r['dest'],16)-int(r['lower'],16)
        assert 0<int(r['completed'])<=int(r['last'])
        if loaded(r['file']):
            assert (r['press'],r['latch'])==('-1','1')
        elif early:
            assert r['press']=='6' and int(r['latch']) in (6,7)
        else:
            assert r['latch']=='-1'
        if early or loaded(r['file']):
            assert int(r['last'])-int(r['completed']) in (0,1)
    assert min(int(r['slack'])for r in parts)==1427456
    for r in info:
        n=int(r['request'])
        assert n==int(r['st'])==int(r['stage'])
        assert len(lookup[n])==int(r['file_count'])==(2 if n==82 else 1)
        assert r['status']=='play' and r['gs']==GS
        # Two alternate first chapter entries begin with actor slot 4 selected.
        assert int(r['player'],16)==0x4b66c8+(4*428 if n in (20,22) else 0)
        assert 0<int(r['first'])<int(r['entry'])<int(r['calls'])
        assert int(r['updates'])==(275 if early else 360) and 0<int(r['ticks'])<=int(r['updates'])
        assert 0<int(r['hp'])<=256
        if not early:assert r['changed']=='0'
    assert lookup[33]==['g2/g0070_2a.pss']
    assert lookup[35]==['g2/g0170_2v.pss']
    assert lookup[36]==['y2/y1110_2v.pss']
    assert lookup[82]==['y0/y0150.pss','y2/y0160_2h.pss']
    if early:
        assert Counter(r['press']for r in parts if r['load']=='1')=={'6':50,'-1':19}
    print(name,'69 stage entries, 66 archives,',sum(int(r['active'])for r in parts),
          'movie samples,',sum(int(r['calls'])+1 for r in info),'total samples')
    return lookup


def run():
    peaks=movies()
    assert levels('early',peaks)==levels('watch',peaks)
    transitions(peaks)
    endpoints()
    channel(peaks)
    retail()

def channel(peaks):
    data=rows('channel')
    control=data[0]
    assert control['mode']=='check' and control['builds']==control['busy']==control['hit']=='101'
    assert len(data)==10 and [int(r['trial']) for r in data]==list(range(10))
    watched={r['movie']:r for r in data if r['mode']=='watch'}
    plain={r['movie']:r for r in data if r['mode']=='plain'}
    assert len(watched)==5 and len(plain)==4
    assert watched.keys()-plain.keys()=={'y3/y0290_3g.pss'}
    for file,r in watched.items():
        assert r['busy']==r['hit']==r['nonidle']=='0'
        assert int(r['peak'])==peaks[file]
        assert int(r['builds'])==int(r['last'])+1
        if file in plain:
            check=plain[file]
            for field in ('active','last','peak','start','longest','frame','holds'):
                assert check[field]==r[field]
            assert abs(int(r['after'])-int(check['after']))<=1
    assert [sum(int(r[k])for r in watched.values())for k in ('builds','submits','active')]==[11929,23854,24048]
    print('GIF DMA observed idle at 11929 builds and 23854 submissions. Detected 101/101 simulated overlaps')


def retail():
    """Compare the decoder's internal count separately from the number exposed to captions."""
    samples=rows('retail')
    files=manifest()
    data={(r['build'],r['file']):r for r in samples}
    assert len(samples)==len(data)==12
    for file in ('m1.pss','g0/g0020.pss','g2/g0070_2a.pss','g2/g0090_2d.pss'):
        release=files[file]
        for build in ('jp','eu','rc6'):
            row=data[build,file]
            assert row['bytes']==release[('out' if build=='rc6' else build)+'_bytes']
            assert row['frames']==release[('eu' if build=='eu' else 'jp')+'_frames']
            assert int(row['observed'])>int(row['frames'])>0
            if build=='jp':
                assert row['published']==''
            elif build=='eu':
                assert int(row['published'])==int(row['frames'])-1
            else:
                assert row['published']==next(r for r in rows('movies')if r['movie']==file)['last']
                assert row['high']==data['jp',file]['high']
            opening=build!='eu' and file=='m1.pss'
            expected=int(row['frames'])-2-int(opening or (build!='eu' and file=='g2/g0090_2d.pss'))
            assert int(row['high'])==expected
            if opening:
                assert row['last']==row['where']=='2994' and row['queued']=='0'
                assert row['tail']==row['longest']==('901' if build=='jp' else '146')
            else:
                assert row['last']=='0' and int(row['longest'])<=4
            assert row['status']==('held' if opening and build=='jp' else 'exit')
    print('Four RC6 peak decoder counters matched Japan. The opening exited with the guarded timeout')


def transitions(peaks):
    """The map holds part of the upper heap until after the next archive loads."""
    stages=dict(enumerate((1,33,7,9,5,25,42,34,84,60,48,12,52,53,54,39,
                           19,15,16,55,30,45,36,80,41,62,27,50,23,57,87,83),92))
    direct={int(r['request']):r['file'] for r in rows('early-files') if r['load']=='1'}
    files={r['movie'][7:].lower():r for r in rows('streams')}
    sweep={r['movie']:r for r in rows('movies')}
    info=rows('maps')
    data=rows('maps-files')
    assert len(info)==len(stages)==32 and {int(r['request']) for r in info}==stages.keys()
    assert len(data)==53
    seen=defaultdict(list)
    gaps=[]
    for r in data:
        key=int(r['request'])
        name=r['file']
        seen[key].append(name)
        archive=files[name]
        assert r['members']==archive['members'] and r['verified']==('none' if r['load']=='0' else 'table+body')
        assert r['invalid']=='0' and r['active']==r['checked'] and r['max_tags']=='1'
        assert int(r['full_chain'])>=1 and int(r['highest'])<=peaks[name]
        assert int(r['base'],16)%64==0 and int(r['lower'],16)-int(r['base'],16)==0x240000
        if r['load']=='0':
            assert r['slot']=='0' and r['members']=='0' and r['latch']=='-1'
            assert r['last']==sweep[name]['last'] and r['highest']==sweep[name]['packet_bytes']
            continue
        assert r['slot']=='61' and r['load']=='1'
        assert name==direct[stages[key]]
        dest=int(r['dest'],16)
        assert dest==int(archive['mapped'],16)
        gap=dest-int(r['lower'],16)
        assert gap==int(r['slack']) and gap>=int(archive['map_margin'])
        gaps.append(gap)
        assert 0<int(r['completed'])<=int(r['last'])<=int(r['completed'])+1
        if loaded(name):
            assert r['latch']=='1' and r['press']=='-1'
        else:
            assert r['latch'] in ('6','7') and r['press']=='6'
    assert len(gaps)==32 and min(gaps)==1255040
    for r in info:
        n=int(r['request'])
        assert stages[n]==int(r['st'])==int(r['stage'])
        assert r['status']=='play' and r['changed']=='0' and r['gs']==GS
        assert r['player']=='4b66c8' and int(r['updates'])==275 and int(r['ticks'])>0
        assert int(r['first'])<int(r['entry'])<int(r['calls'])
        assert int(r['file_count'])==len(seen[n]) and seen[n][-1]==direct[stages[n]]
    assert seen[93]==['g0/g0060.pss','g2/g0070_2a.pss']
    assert seen[107]==['g0/g0400.pss','g0/g0401.pss','g3/g0410_3j.pss']
    assert seen[118][:2]==['y0/y0190.pss','y0/y0200.pss']
    print('32 map transitions, 53 movie loads,',sum(int(r['checked'])for r in data),
          'packet samples. Smallest measured gap',min(gaps))


def endpoints():
    """Title, character choices, actual language maxima and the two endings."""
    movie={r['movie']:r for r in rows('movies')}
    maxima=defaultdict(lambda:128)
    for r in rows('captions'):
        key=r['movie'][7:].lower(),r['script'][-1]
        maxima[key]=max(maxima[key],int(r['bytes_used']))
    full=rows('end-files')
    assert len(full)==8 and sum(int(r['active'])for r in full)==73852
    lookup=defaultdict(list)
    for r in full:
        n=int(r['request'])
        name=r['file']
        lookup[n].append(name)
        assert r['last']==movie[name]['last']
        assert r['active']==r['matched'] and r['stale']==r['other']=='0'
        assert int(r['chain'])>0 and int(r['peak'])==maxima[name,r['lang']]
        assert int(r['base'],16)==0x750000+((int(r['script'])+63)&~63)
        assert r['archive']==('none' if n in (1014,1015) else 'table+body')
    assert lookup=={
        88:['y3/y0290_3g.pss'],7:['g2/g0090_2d.pss'],
        1008:['g1/g0010_1a.pss'],1009:['y1/y0010_1a.pss'],
        1014:['g0/g0430.pss','end.pss'],1015:['y0/y0310.pss','end.pss']}
    assert [(r['lang'],r['peak'])for r in full[:2]]==[('F','6208'),('G','5968')]
    for r in rows('end'):
        n=int(r['request'])
        if n in (1014,1015):
            # The card-less test stopped at the game-clear save question.
            assert r['status']=='observe' and r['state']=='1006' and r['files']=='2'
        else:
            stage={88:88,7:7,1008:0,1009:18}[n]
            assert r['status']=='play' and int(r['stage'])==int(r['state'])==stage and r['updates']=='275'
    skips=rows('end-skip')
    assert {r['request'] for r in skips}=={'1014','1015'}
    for r in skips:
        assert r['status']=='menu' and r['state']=='1000'
        clips=[f for f in rows('end-skip-files')if f['request']==r['request']]
        assert [c['file']for c in clips]==lookup[int(r['request'])]+['m0.pss','m1.pss']
        assert all(c['last']=='175' and c['other']==c['stale']=='0' and c['active']==c['matched'] for c in clips)
    choices=rows('selection')
    assert {r['scene'] for r in choices}=={'Gokurakumaru','Yuri'}
    for r in choices:
        yuri=r['scene']=='Yuri'
        assert int(r['stage'])==int(r['state'])==(18 if yuri else 0)
        assert r['upd']=='300' and r['status']=='play' and 0<int(r['health'])<=256
        clips=[c for c in rows('selection-files')if c['scene']==r['scene']]
        assert [c['file'] for c in clips]==['m0.pss','m1.pss']+(
            ['y0/yurisele.pss','y1/y0010_1a.pss'] if yuri else ['g0/gokusele.pss','g1/g0010_1a.pss'])
        assert clips[2]['last']==movie[clips[2]['file']]['last']
        assert clips[3]['archive']=='table+body'
        assert all(c['invalid']=='0' for c in clips)
    files={r['file']for key in ('watch-files','maps-files','end-files','selection-files') for r in rows(key)}
    assert files==movie.keys()
    print('All 94 files also appeared in their game paths. Both character starts and both endings checked')
