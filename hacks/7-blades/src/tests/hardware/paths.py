"""Bounded tests of the changed code on the submitted image, with fault injections."""
import itertools
from ee import *
from machine import Machine, STACK, RETURN, SAVED, U32, U64
from callees import extra_table, video, vectors
from guards import ages, ring, batch


def caption(code):
    tested=0
    stack=STACK-0x30
    for alloc in (0,0x750000,0x750040,0x750300,0x1fef000):
        for published in (0,alloc,alloc+32768,0x74f040):
            m=Machine(code,s0=SAVED)
            m.seed(GP-0x2e68,alloc).seed(GP-0x2e6c,published,rw=True)
            m.allow(stack+0x10,8).allow(stack+0x20,8)
            events=[]
            def flush(cpu):
                assert cpu['a0']==0
                assert cpu.mem[GP-0x2e6c,4]==published,'published before writeback'
                assert cpu[31]==0x2f3ed4
                events.append('flush')
                cpu.clobber()
            m.calls[0x3dfde0]=flush
            stop=m.run(0x2f3db8,0x2f3de0,RETURN)
            if alloc:
                assert stop==0x2f3de0
                write=alloc+(32768 if alloc==published else 0)
                assert m['s0']==write and write!=published
                # Skip unchanged caption construction. Its ABI preserves s0 and sp.
                m.clobber()
                m.run(0x2f3ecc,RETURN)
                assert events==['flush'] and m.writes[-1]==(0x2f3ed4,GP-0x2e6c,4,write)
            else:
                assert stop==RETURN and not events and len(m.writes)==2
            assert m['sp']==STACK and m['s0']==SAVED
            tested+=1
    return tested


def clock(code):
    flags,phase=GP-0x3704,GP-0x3668
    delivered,current=GP-0x3718,GP-0x3714
    tested=0
    for bits,gate,prev,now in itertools.product((*range(16),0x8000000e,0xffffffff),(0,1),(0,1,0x7fffffff,0xffffffff),(0,1,2,0x80000000,0xffffffff)):
        m=Machine(code,s0=SAVED)
        m.seed(flags,bits,rw=True).seed(phase,gate,1,True).seed(delivered,prev,rw=True).allow(current)
        m.allow(STACK-32,8).allow(STACK-16,8)
        stop=m.run(0x3a9570,0x3a9588,RETURN)
        if bits&1:
            assert stop==RETURN and (current,4) not in m.mem
        else:
            assert stop==0x3a9588
            # Retail time-to-integer helper result on return.
            m['ra']=0x3a96e4
            m['v0']=signed(now,32)
            m.run(0x3a96e4,RETURN)
            assert m.mem[current,4]==now
        tick=not (bits&1 or gate or prev==now)
        mask=(bits|4)&~8 if tick else bits&~4
        assert m.mem[flags,4]==mask and m.mem[phase,1]==0
        assert m.mem[delivered,4]==(now if tick else prev)
        assert m['sp']==STACK and m['s0']==SAVED and m['ra']==RETURN
        tested+=1
    m=Machine(code,sp=STACK-0x60)
    m.allow(phase,1)
    m.run(0x3b542c,0x3a2f10)
    assert m.mem[phase,1]==0
    m['ra']=RETURN
    m.run(0x3b5688,RETURN)
    assert m['sp']==STACK and m.mem[phase,1]==1
    return tested+2


def pulse(code):
    owner=0x56a200
    tested=0
    for start in (0x348a78,0x348a7c,0x348bb4):
        state3=start==0x348bb4
        for n in (*range(1,721),7201,35999,65535,65536,72000):
            for target in ((0,0x567880) if state3 else (0,)):
                m=Machine(code)
                m.seed(GP-0x3d3c,n-int(state3),rw=state3)
                m.seed(GP-0x360c,owner).seed(GP-0x3d68,target)
                if start==0x348a7c: m['a1']=n
                if target: m.seed(target+0x94,-72,2)
                expected=((0x174,4,1),(0x178,2,0),(0x17a,2,6),(0x17c,2,0),
                          (0x17e,2,32),(0x180,4,0x42000000))
                for addr,size,_ in expected: m.allow(owner+addr,size)
                end=m.run(start,0x348aa8,0x348c84,0x348c00)
                assert m.mem[GP-0x3d3c,4]==n
                due=(n*5+2)//36>((n-1)*5+2)//36
                assert (0x3a54d8 in m.trace)==due
                assert sorted((a-owner,z,v) for _,a,z,v in m.writes if owner<=a<owner+0x200)==(list(expected) if due else [])
                if state3:
                    assert end==(0x348c00 if target else 0x348c84)
                    assert m['v0']==target
                    if target: assert signed(m['v1'],64)==-72
                else:
                    assert end==0x348aa8
                tested+=1
    return tested


def particles(code):
    local=STACK
    obj=0x558800
    checked=0
    for age in (*range(0,1801),3599,3600,35999,65535,65536,0x7ffffffd):
        for enabled in (0,1):
            m=Machine(code,s0=obj)
            m.seed(obj+12,age).seed(obj+16,56).seed(GP-0x2ed0,enabled,1)
            m.f[1]=0x43200000
            for offset in (0xe4,0xe8,0xec,0xfc,0x100,0x104):
                m.allow(local+offset)
            m.run(0x2e19a0,0x2e1f78)
            scaled=age if age<900 else 150+(age*5+3)//6
            active=enabled if age<900 or age%6!=4 else 0
            assert m.mem[local+0x100,4]==scaled
            assert m.mem[local+0xfc,4]==active and m['ra']==0x2e19d0
            assert m['sp']==local
            # Check the unchanged wind frame size and the read in the child frame.
            m.run(0x2e1f7c,0x2e1f80)
            assert m['sp']==local-0xb0
            m.seed(GP-0x4218,17)
            end=m.run(0x2e20bc,0x2e20cc,0x2e2128)
            assert end==(0x2e20cc if active else 0x2e2128)
            assert (0x2e20c0,local+0xfc,4) in m.reads
            m['sp']=local
            m['v0']=obj
            m.seed(obj+8,0x42970000)
            end=m.run(0x2e1f08,0x2e1f10,0x2e1f34)
            assert end==(0x2e1f10 if active else 0x2e1f34)
            assert m.f[1]==0x42970000
            if active: assert m['at']==0x42960000
            checked+=1
    return checked


def movies(code):
    import chains
    tested=0
    files=list(csv.DictReader((ROOT/'audit.csv').open()))
    assert len(files)==94
    assert [f['movie'] for f in files if int(f['out_bytes'])==0x037f0004]==['/MOVIE/M1.PSS']
    for f in files:
        width,height=int(f['jp_width']),int(f['jp_height'])
        chains.layout(width,height)
        m=Machine(code,s3=width,s6=height)
        m.run(0x38c648,0x38c6ac)
        assert m['t2']==width and m['a3']==height
        assert not set(m.trace)&set(range(0x38c650,0x38c6a8,4))
        tested+=1
        for frame in sorted({0,1,2993,2994,2995,int(f['jp_frames'])-1}):
            for start,elapsed,eof in itertools.product((0x10203,0x7fffffff,0xf0000001),
                                                       (0,1,0x2fffffff,0x30000000,0x30000001,0x40000000), (0,1)):
                context=0x6a9f00
                m=Machine(code,s0=2,s5=context,v0=2 if eof else 1)
                m.count=start
                m.run(0x38cfc8,0x38cfd8)
                assert m['s2']&U32==start
                m.seed(context+4,int(f['out_bytes'])).seed(GP-0x3818,frame)
                m.count=(start+elapsed)&U32
                stop=m.run(0x38cff0,0x38cfd0,0x38cff8)
                fallback=f['movie']=='/MOVIE/M1.PSS' and frame>=2994 and elapsed>=0x30000000
                assert stop==(0x38cff8 if eof or fallback else 0x38cfd0),(f['movie'],frame,elapsed,eof)
                assert not m.writes and m['s5']==context and m['s2']&U32==start
                tested+=1
    for site in (0x224858,0x2dca64,0x2dcd88,0x2ef988,0x3b5ac4):
        m=Machine(code)
        m.f={i:i+0x40800000 for i in range(12,17)}
        m.run(site,0x39e9b8)
        assert m['ra']==site+8
        assert m.f[14]==0x43e00000 and m.f[16]==0x43600000
        assert m.f[12]==0x4080000c and m.f[13]==0x4080000d and m.f[15]==0x4080000f
        tested+=1
    return tested


def rectangles(code):
    tested=0
    def xy(x,y):return (x<<4)|(y<<20)
    for age,skip in itertools.product(range(130),(0,1)):
        m=Machine(code,s4=age,a2=skip,s3=80)
        stop=m.run(0x2da0f4,0x2edc70,0x2da198)
        assert signed(m['s0'],64)==age-7
        alpha=128 if age==0 else 96 if age<=7 else 80-3*max(0,age-48)
        if alpha>0 and not skip:
            n=max(0,8-max(0,age-48)//2)
            assert stop==0x2edc70 and m['ra']==0x2da194
            assert m.r[4:10]==[xy(n,n),xy(512-n,448-n),xy(1792,1824),xy(2304,2272),alpha,0x4010]
        else:
            assert stop==0x2da198
        tested+=1
    for effect,expand,(gray,alpha) in itertools.product((0,1),range(256),((0,0),(63,128),(128,77),(255,255))):
        m=Machine(code,s0=0x543210,s1=expand,s2=gray,s3=alpha)
        m.seed(m['s0']+12,effect).allow(STACK+16,8)
        def blend(cpu):
            assert cpu['a0']==(0x4010 if effect else 0x4000)
            cpu.clobber()
        m.calls[0x2f2348]=blend
        m.run(0x2e2458,0x2e24cc)
        assert m.mem[STACK+16,8]==xy(511,447)
        assert m['v1']==xy(1791-expand,1823-expand)
        assert m['a1']==xy(2303+expand,2271+expand)
        assert m['a2']==(alpha<<24)|gray*0x10101
        tested+=1
    return tested


def lookups(code):
    tested=0
    for start,age in itertools.product((0x2dca98,0x2dcb28),range(261)):
        m=Machine(code,s5=age)
        m.allow(STACK+0x94)
        if start==0x2dca98:
            # Delay slot on the first render path, then an unchanged block.
            m.run(start,0x2dcaac)
            m.clobber()
            start=0x2dcb1c
        stop=m.run(start,0x2dcb44,0x2dcbdc)
        assert (stop==0x2dcb44)==(88<=age<=96)
        if stop==0x2dcb44:
            m.run(stop,0x2f33c0)
            m.clobber()
            m.run(0x2dcb68,0x2dcb8c)
            index=age-88
            assert m.reads[-1]==(0x2dcb88,0x439e10+4*index,4)
            assert m.f[12] in (0x3f800000,0x40000000,0x40800000)
        m.clobber()
        stop=m.run(0x2dccb0,0x2dcd4c,0x2dcd48,0x2dccd8)
        assert (stop==0x2dccd8)==(89<=age<=98)
        if stop==0x2dccd8:
            assert m.reads[-1]==(0x2dccd4,0x439e38+age-89,1)
            assert 0<m['s0']<=255
        tested+=1
    for age in range(300):
        m=Machine(code,s3=age).allow(STACK+0x10,8)
        stop=m.run(0x2ddc44,0x2ddc54,0x2dddf4)
        assert (stop==0x2ddc54)==(189<=age<197)
        if stop==0x2ddc54:
            m.run(0x2ddc8c,0x2ddcb0)
            assert m.reads[-1]==(0x2ddcac,0x43a030+age-189,1) and 0<m['v0']<=255
            m.clobber()
            m.run(0x2ddcd8,0x2ddcf4)
            assert m.reads[-1]==(0x2ddcf0,0x43a010+4*(age-189),4)
            assert m.f[12] in (0x40400000,0x40a00000,0x40000000)
            m.run(0x2ddd30,0x2ddd34)
            for _ in range(4):
                m.run(0x2ddda4,0x2dddac)
                assert m.reads[-2][1]==0x43a030+age-189
                assert m.reads[-1][1]==0x43a010+4*(age-189)
        tested+=1
    return tested


def burst(code):
    """Exercise both entries to the giant-sword burst and check the live arrays."""
    block=0x720000
    m=Machine(code)
    m.run(0x2d9f68,0x2ecec0)
    alloc=m['a0']
    assert alloc==0x18330
    tested=0
    for age,entry in itertools.product(range(121),('first','second')):
        m=Machine(code,s4=age,s7=block,s3=0x440000)
        for off in (0x138,0x140,0x144,0x148,0x14c): m.allow(STACK+off)
        if entry=='first':
            m.run(0x2da1a8,0x2da1ac)
            m.run(0x2da29c,0x2f5f00)
        else:
            m.run(0x2da2a4,0x2f5f00)
        m.clobber()
        stop=m.run(0x2da2d8,0x2da3cc,0x2ed628)
        spawn=10<=age<26
        assert (stop==0x2ed628)==spawn
        if spawn:
            idx=8*(age-10)
            assert m['a0']==block+0x800+idx*16 and m['t1']==8
            assert m['a0']+8*16<=block+0x1000
            m.clobber()
            m.run(0x2da32c,0x2da340)
            assert m['s1']==block+idx*16
            for k in range(8):
                index=idx+k
                assert index<128 and 0x178b0+index<alloc
                first=block+0x17830+index
                second=block+0x178b0+index
                m.allow(first,1).allow(second,1)
                m.run(0x2da340,0x2f60b0)
                assert m['a0']==m['a1']==block+16*index and m['a2']==block+0x800+16*index
                assert m['a0']%16==0 and m['a0']+16<=block+0x800
                # Bypass unchanged floating-point work, keep both address advances.
                m.clobber()
                m.run(0x2da370,0x2da374)
                m.run(0x2da398,0x2da39c)
                m.run(0x2da3a8,0x2ebc08)
                m.clobber()
                m['v0']=0x1234567b
                end=m.run(0x2da3b4,0x2da340,0x2da3cc)
                assert m.mem[first,1]==128 and m.mem[second,1]==11
                assert end==(0x2da3cc if k==7 else 0x2da340)
        tested+=1
    return tested


def bridge(code):
    """Follow the real comparison trees, including the annulled BEQL paths."""
    expected=(11,20,30,41,50,60,71,80,90,101,110,120,131)
    groups=[]
    releases=[]
    for n in (*range(-1,181),-9999,-1200,1200):
        m=Machine(code,a1=n,v0=signed(w(code,0x2fdf08)))
        m.seed(STACK+0x3b0,0x580000)
        stop=m.run(0x2fdf14,0x2fdf34,0x2fdfd0,0x2fe690,0x2fe0ec)
        if stop==0x2fe0ec:
            i=len(groups)
            assert n==i*30 and i<6
            assert m['s5']==45+i
            assert m['s6']==81+i*3 and m['s1']==82+i*3 and m['s2']==83+i*3
            assert m['a3']==0x4479c0+(45+i)*12
            assert m['a1']==0x4479c0+(81+i*3)*12
            assert m['v0']==0x4481b0+(83+i*3)*4
            groups.append(n)
        m=Machine(code,a1=n)
        m.seed(STACK+0x3e4,STACK+0xb0).seed(STACK+0x3bc,0x588888)
        m.seed(GP-0x4054,n).allow(STACK+0x2c).allow(STACK+0x414)
        stop=m.run(0x2fe710,0x2fe8d0,0x3d58f8)
        if stop==0x3d58f8:
            assert m['a0']==STACK+0xb0 and m['a1']==0 and m['a2']==16
            m.clobber()
            m.run(0x2fe7c4,0x2fe814)
            ordinal=len(releases)+1
            assert m.mem[STACK+0x414,4]==ordinal*2
            assert m['s4']==0x168+ordinal*20
            releases.append(n)
    assert groups==[0,30,60,90,120,150]
    assert tuple(releases)==expected
    return 370


def street_case(code,left,near,random):
    m=Machine(code)
    m.seed(GP-0x3188,left,2,True).seed(GP-0x3180,9,rw=True)
    m.allow(STACK+0x240).allow(STACK+0x244)
    def rnd(cpu):
        cpu.clobber()
        cpu['v0']=random
    m.calls[0x3d5a68]=rnd
    m.run(0x30388c,0x3038cc)
    assert m.f[0]==0x42c80000 and w(code,0x3038cc)==0x4600b036
    m.cc=near
    stop=m.run(0x3038d0,0x303940,0x303a30)
    remain=left-1 if left>=2 else (1080+random%3600)
    if near: remain=min(199,remain)
    assert m.mem[GP-0x3188,2]==remain
    assert m.mem[GP-0x3180,4]==(0 if near else 10)
    drop=remain<200 and (remain*5+2)%48<5
    assert (stop==0x303940)==drop
    if drop:
        # Unchanged projectile creation, now check its rotating index and both exits.
        slot=random%20
        obj=0x53d790
        m.seed(GP-0x3186,slot,2,True)
        m['a0']=slot
        m['s0']=obj
        m['v0']=0x3f800000
        m.allow(obj+16*slot+8).allow(obj+16*slot+12)
        m.run(0x3039d0,0x303a30)
        assert m.mem[GP-0x3186,2]==(slot+1)%20
    # First two floating-point reads of the projectile loop. No implicit RAM mirrors.
    for idx in (0,19):
        m['s1']=idx
        m.run(0x303a6c,0x303a70)
        m.seed(STACK+0x230,0x555500)
        m.seed(0x53d790+16*idx,0x3f000000).seed(0x53d794+16*idx,0x40000000)
        m.run(0x303a84,0x303aa0)
        assert m.f[4]==0x40000000 and m.f[1]==0x3f000000
        assert m['s7']==0x53d790 and m['s6']==0x53d794


def street(code):
    tested=0
    for near in (False,True):
        for n in range(0,4680):
            street_case(code,n,near,n)
            tested+=1
        for residue in range(3600):
            street_case(code,1,near,residue)
            tested+=1
    return tested


def doors(code):
    """All table records, both signs, 2I neighbor writes and the early-release path."""
    tested=0
    for twin in (False,True):
        if twin:
            front,finish=0x31e698,0x31e898
            base,n=0x455440,46
            counter,ptr=GP-0x3f54,GP-0x3100
            assert signed(w(code,0x31e660))==n
        else:
            front,finish=0x316228,0x316320
            base,n=0x453370,29
            counter,ptr=GP-0x3f8c,GP-0x312c
            assert signed(w(code,0x3161f0))==n
        slot,delta=counter-8,counter+4
        def rest(i):
            return signed(w(code,base+i*32+4)>>16)
        for i,direction in itertools.product(range(n),(-1,1)):
            actor=0x4b66c8+0x1ac*(4+i)
            panel={actor+0xa4:(i,1)}
            if twin and i in (1,2):
                partner=actor+(0x1ac if i==1 else -0x1ac)
                panel[partner+0xa4]=(3-i,-1)
            for tick in range(-1,21):
                m=Machine(code,a1=actor,a2=0x561100,s0=SAVED,s1=SAVED)
                for k in (0x10,0x20,0x30):
                    m.allow(STACK-k,8)
                for off in (12,16,20): m.seed(actor+off,0)
                m.seed(counter,tick,rw=True).seed(slot,i).seed(delta,direction)
                m.seed(actor+0xe0,i).allow(ptr)
                for addr in panel: m.allow(addr)
                def sound(cpu):
                    assert tick==12 and cpu['a0']==1
                    cpu.clobber()
                m.calls[0x3bd610]=sound
                m.run(front,finish)
                assert (0x3bd610 in m.trace)==(tick==12)
                next_tick=-1 if tick==-1 or (not twin and tick==20) else tick+1
                assert m.mem[counter,4]==next_tick&U32
                for addr,(index,side) in panel.items():
                    if 0<=tick<5 or 12<=tick<20:
                        amount=tick*4096 if tick<5 else (19-tick)*2048
                        assert m.mem[addr,4]==(rest(index)+side*direction*amount)&U32
                    else:
                        assert (addr,4) not in m.mem
                tested+=1
            for tick,live in itertools.product((16,17,18,19,20,21),(False,True)):
                m=Machine(code,s2=0x580000,a1=0,a2=i,t0=i,a0=0,v0=0,v1=0)
                m.seed(ptr,actor if live else 0).seed(counter,tick).seed(slot,i)
                for addr in panel: m.allow(addr)
                for off in (0x68,0x6c,0x70,0x80): m.allow(m['s2']+off)
                if twin: m.run(0x31edb0,0x31ee24)
                else: m.run(0x3165e4,0x316634)
                for addr,(index,_) in panel.items():
                    if tick==19 and live: assert m.mem[addr,4]==rest(index)&U32
                    else: assert (addr,4) not in m.mem
                tested+=1
    return tested


def counters(code):
    """Exercise thresholds with the actual predicates and load/store widths."""
    tested=0
    for tick in range(0,1851):
        m=Machine(code).seed(GP-0x3e2a,tick,2)
        stop=m.run(0x33427c,0x242c00,0x3343c4)
        assert (stop==0x242c00)==(tick>=36)
        if stop==0x242c00: assert m['a0']==30
        for count in (49,50):
            m=Machine(code)
            m.seed(GP-0x3e2c,count,2).seed(GP-0x30cc,tick).seed(GP-0x3e34,0,2)
            stop=m.run(0x334408,0x334424,0x334454)
            assert (stop==0x334424)==(count>=50 or tick>=1800)
            tested+=1
        tested+=1
    for route,(pc,gate,join,ptr) in enumerate(((0x34001c,0x3400c8,0x3400ec,GP-0x3dbc),
                                               (0x3402f8,0x3403a0,0x3403c4,GP-0x3db8))):
        for age in range(130):
            m=Machine(code,a0=0x500000)
            m.seed(ptr,age,rw=True).seed(0x50000c,0x3f000000)
            m.run(pc,pc+20)
            assert m.mem[ptr,4]==(age+1 if age<108 else age)
            # Assume positional checks passed. The first load is a delay slot.
            stop=m.run(gate,join,0x3bc1a8)
            assert (stop==0x3bc1a8)==(age>=107)
            if age>=107:
                assert m['a0']==route
                m.run(m['ra'],m['ra']+4)
                assert m.mem[ptr,4]==0
            tested+=1
    for tick in (*range(1,5501),65535,65536):
        m=Machine(code).seed(GP-0x4014,tick-1,2,True).seed(GP-0x401c,1)
        events=[]
        def cue(cpu):
            events.append(cpu['a0'])
            cpu.clobber()
        m.calls[0x3bc1a8]=cue
        m.run(0x306af4,0x306b84)
        expected={1800:[0],2700:[1],3300:[2]}.get(tick,[3] if tick>=3900 and (tick-3900)%450==0 else [])
        assert events==expected and m.mem[GP-0x4014,2]==tick&65535
        m=Machine(code).seed(GP-0x4014,tick-1,2,True)
        end=m.run(0x306c7c,0x306cec,0x306d24,0x3d5a68)
        assert end==(0x306cec if (tick&65535)<=1800 else 0x3d5a68 if tick%450==0 else 0x306d24)
        tested+=2
    return tested


def depth(code):
    # The next visibility calculation reads the preceding sample, in a 4x4 Z24 block.
    q=GP-0x422c
    assert w(code,q)==w(code,q+4)==0
    buf=0x763240
    tested=0
    assert w(code,0x49e41c)==112
    m=Machine(code)
    m.seed(GP-0x4134,0x1c20000)
    m.run(0x2f2264,0x3c24b8)
    assert m['a1']==0x4e and m['a2']==0x101000070
    for x,y in itertools.product((-400,-1,0,1,2,3,255,508,509,510,511,512,1023),
                                 (-400,-1,0,1,2,3,223,444,445,446,447,448,512,1023)):
        m=Machine(code)
        for off in (0,2,4,6): m.seed(q+off,0,2,True)
        for off in (0x10,0x14,0x18,0x1c,0x90,0x94): m.seed(STACK+off,1,rw=True)
        for xx,yy in ((x,y),(256,224)):
            m.seed(STACK+0x10,0x8000+(xx-256)*16+7)
            m.seed(STACK+0x14,0x8000+(yy-224)*16+15)
            m.run(0x2e0488,0x2e0548)
            assert m.mem[q+4,2]==max(0,min(511,xx))
            assert m.mem[q+6,2]==max(0,min(447,yy))
        px,py=max(0,min(511,x)),max(0,min(447,y))
        assert (m.mem[q,2],m.mem[q+2,2])==(px,py)
        m.clobber()
        m['v0']=buf
        m.seed(0x552700,0).seed(0x5524a0,0x01000070,8)
        m.seed(STACK+0x70,0xdededeaddeaddead,8,True)
        m.run(0x2e0880,0x3beda0)
        assert m.r[5:12]==[112*32,8,0x31,px&~3,py&~3,4,4]
        assert m['t0']+4<=512 and m['t1']+4<=448
        m.clobber()
        m.run(0x2e08f8,0x3dfde0)
        assert m['a0']==0
        m.clobber()
        m.run(0x2e0900,0x3beee0)
        assert m['a1']==buf and m['a0']==STACK
        for off in range(48): m.seed(buf+off,off,1)
        m.clobber()
        m.run(0x2e090c,0x2e0930)
        pos=buf+((px&3)+4*(py&3))*3
        assert [v[1] for v in m.reads[-3:]]==[pos+1,pos+2,pos]
        assert buf<=pos<=buf+45
        tested+=1
    return tested


def grids(code):
    # AT is initialized before, and must survive, the four iterations.
    from flow import uses
    tested=0
    for delta in (0,0xd790):
        head=0x20afec+delta
        start=0x20b04c+delta
        end=0x20b080+delta
        assert all(1 not in uses(w(code,a))[0] and not (link(a,w(code,a)) or [None]*5)[4]
                   for a in range(head+4,0x20b0c4+delta,4))
        for x,y in itertools.product((-4095,-1,0,1,2,510,511,512,513,4095),
                                     (-4095,-1,0,1,2,446,447,448,449,511,512,4095)):
            m=Machine(code,t2=0x521800)
            m.run(head-24,head+4)
            for i in range(4):
                addr=0x521800+i*8
                m['t3']=addr
                m.allow(addr,8)
                m['a3']=0xd00d0000+i
                m['a0']=x
                m['v1']=y
                m['a1']=0x700
                m['a2']=0x720
                m.run(start,end)
                names=('a0','a1') if delta else ('a1','a2')
                assert (m[names[0]],m[names[1]])==(max(1,min(511,x)),max(1,min(447,y)))
                assert m.mem[addr,8]==0xd00d0000+i
                tested+=1
    return tested


def transform(code):
    # Include negative and sentinel coordinates. Guard the list stride and end.
    base=0x540100
    tested=0
    for size in (0,1,2,3,4,8,9,16):
        m=Machine(code,a0=base,a1=size)
        for i in range(size):
            m.seed(base+8*i,0x7000+i*23-5,2,True)
            m.seed(base+8*i+2,0x7000+i*373-1,2,True)
        m.run(0x2f25e8,RETURN,limit=600)
        assert len(m.writes)==2*size
        for i in range(size):
            assert m.mem[base+8*i,2]==0x7000+int((i*23-5)*512/640)
            assert m.mem[base+8*i+2,2]==0x7200+i*373-1
        tested+=1
    # Actual feedback texture selector, along with both draw/depth page sets.
    m=Machine(code,s0=0x530000)
    m.allow(0x43ec86,2).allow(0x43ec84,2).allow(0x43eda0,8).allow(0x43ed98,8)
    m.allow(0x530000+0xf20+0x1ff0,1)
    m.run(0x2f40a8,0x2f4100)
    for i,addr in enumerate((0x43ed98,0x43eda0)):
        tex=m.mem[addr,8]
        # PSMCT16S in both FRAME and TEX0, as captured during gameplay.
        assert tex&0x3fff==i*56*32 and ((tex>>14)&63)==8 and ((tex>>20)&63)==10
    for a,width,page in ((0x49e3d0,640,70),(0x49e3f8,512,56)):
        assert w(code,a+12)==width and w(code,a+16)==448
        assert w(code,a+32)==page and w(code,a+36)==2*page
        assert 448*width*2==page*8192
    return tested+4


def angles(code):
    # 0x35b938 passes the changed ramp to a sine interpolation lookup.
    tested=0
    table=0x49e4b0
    for tick in (*range(150,301),65535,65536):
        m=Machine(code).seed(STACK+0xa228,tick).allow(STACK+0xa230)
        m.run(0x35b8f4,0x396c50)
        assert m['a0']==min(0x4000,(tick-150)*0x4000//60)
        tested+=1
    for angle in range(65536):
        m=Machine(code,a0=angle)
        stop=m.run(0x396c50,0x396ce4,RETURN)
        if not angle&0x3fff:
            assert stop==RETURN and not m.reads
        else:
            x=abs(signed(angle))
            n=min(x,32768-x)//16
            assert 0<=n<1024 and stop==0x396ce4
            assert [a for _,a,_ in m.reads]==[table+n*4,table+(n+1)*4]
        tested+=1
    return tested


CASES=(caption,clock,pulse,particles,movies,rectangles,lookups,burst,bridge,
       street,doors,counters,depth,grids,transform,angles,extra_table,video,vectors,
       ages,ring,batch)


def reject_faults(five,code):
    """Negative controls. No injected fault is written to a disc or executable."""
    trials=[]
    def check(label,fn,edits=(),image=code,expected=None):
        altered=bytearray(image)
        for a,x in edits: set_word(altered,a,x)
        try:
            fn(altered)
        except AssertionError as e:
            if expected: assert expected in str(e), (label,str(e))
            trials.append(label)
        else:
            raise AssertionError('missed fault '+label)
    check('RC4 skipped pointer load',lambda c: street_case(c,1,False,3200),
          [(0x303908,0x1060003f)],expected='bad address ffffe84c/4 at 303a8c')
    check('RC5 early publication',caption,image=five,expected='published before writeback')
    check('3B skips null guard',pulse,[(0x348bc4,w(code,0x348bc4)+1)],expected='bad address 94/2')
    check('3B reload missing',pulse,[(0x348bc8,0)])
    check('3B owner missing',pulse,[(0x348bec,0)],expected='unset a0')
    check('wrong wind frame',particles,[(0x2e20c0,w(code,0x2e20c0)+4)])
    check('unaligned return',clock,[(0x3a9718,w(code,0x3a9718)+4)],expected='bad address')
    check('C5 extra table element',lookups,[(0x2dcb38,w(code,0x2dcb38)+1)])
    check('burst array limit',burst,[(0x2da2fc,w(code,0x2da2fc)+1)])
    check('bridge wrong divisor',bridge,[(0x2fe7cc,0x24030008)])
    check('M1 counter wrong',movies,[(0x38c668,w(code,0x38c668)-1)])
    check('feedback loses blend constant',rectangles,[(0x2e2470,0)],expected='unset v1')
    check('2I closes beyond rest',doors,[(0x31e7e0,w(code,0x31e7e0)+1)])
    check('depth reads past 447',depth,[(0x2e053c,0x240701ff)])
    check('overlay points to PAL page',depth,[(0x2f2278,0x34c60080)])
    check('distortion grid overruns V',grids,[(0x20b07c,0x0183300a)])
    check('previous frame uses PAL page',transform,[(0x2f40cc,0x34420800)])
    check('2V guard wrong',counters,[(0x3403a4,w(code,0x3403a4)-1)])
    check('6B changes phase beyond the clamp',extra_table,[(0x20a078,0x2403000f)])
    check('wrong movie field width',video,[(0x38ccc4,0x24020280)],expected='unset a2')
    check('burst vector step no longer aligned',vectors,[(0x2ed6b8,0x2694000c)])
    check('effect age never cleared',ages,[(0x2ec6d4,0xac400004)])
    check('ring exceeds row capacity',ring,[(0x209a64,0x2402000b)])
    check('extra 640-vector batch',batch,[(0x2da544,0x2a620a01)])
    print('Faults detected',len(trials))
    return trials


def run(five,six):
    stats={}
    for case in CASES:
        stats[case.__name__]=case(six)
        print(case.__name__,stats[case.__name__],flush=True)
    print('Total cases',sum(stats.values()))
    return stats,reject_faults(five,six)
