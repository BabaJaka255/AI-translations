"""Check the additional address and divisor consumers beyond call boundaries."""
from itertools import product
from ee import *
from machine import Machine, STACK, RETURN, SAVED, U32


def extra_table(code):
    """Follow 6B's changed phase through the actual angle lookup and age clamp."""
    tested=0
    part=0x760000
    table=0x62e4c0
    assert w(code,0x2efec8)==0x2451e4c0 and w(code,0x2efef0)==0x2a020001+0x4000
    assert w(code,0x20a16c)==0x2a82000f
    for active,age in product((0,1),range(18)):
        m=Machine(code,s6=part).seed(GP-0x2ed0,active,1).seed(part+0x23c0,age,rw=True)
        m.seed(STACK+0x2b0,RETURN,8)
        m.run(0x20a204,0x20a230)
        assert m.mem[part+0x23c0,4]==(min(16,age+1) if active else age)
        tested+=1
    for age,index in product(range(17),range(15)):
        m=Machine(code,s6=part,s4=index).seed(part+0x23c0,age)
        for offset in range(0x23ca,0x23cd):
            m.seed(part+offset,0x11,1)
        m.allow(STACK+0x214).allow(STACK+0x60,8).seed(STACK+0x1f8,0x620000)
        m.seed(0x620000+index*4,0)
        m.run(0x20a074,0x20a0f0)
        # The skipped calculations only touch the float color component.
        m.run(0x20a0f4,0x20a104)
        m.run(0x20a10c,0x2f5684)
        angle=max(0,1024*age-40*index)
        assert 0<=angle<=0x4000 and m['a2']==table+4*angle
        m.seed(m['a2'],0x3f800000)
        m.run(0x2f5684,0x20a114)
        assert m['v0']==0x3f800000
        tested+=1
    return tested


def init_frame(m,size,top):
    for r in range(16,24):
        if m.r[r] is None:
            m[r]=SAVED+r
    if m.r[30] is None: m[30]=SAVED+30
    for i in range(0,top+1,16):
        m.allow(m['sp']-size+i,8)


def video(code):
    """Run the changed movie setup through both GS DISPLAY builders, both region branches."""
    area,config=0x560000,0x570000
    total=0
    reached=set()
    for interlace,region,frame in product((0,1),(2,3),(0,1)):
        m=Machine(code)
        m.run(0x38cc88,0x3bdfb0)
        assert [m[i] for i in (4,5,6,7)]==[0,1,2,1]
        m.clobber()
        m.run(0x38cc9c,0x38c1e0)
        assert [m[i] for i in range(4,9)]==[0,0,0,640,448]
        m.clobber()
        m.seed(GP-0x3800,area)
        for i,v in enumerate((interlace,region,frame)):
            m.seed(config+2*i,v,2)
        def get_mode(cpu):
            cpu.clobber()
            cpu[2]=config
        m.calls[0x3be0c0]=get_mode
        init_frame(m,0xd0,0xc0)
        m.allow(STACK-0xd0+0x20)
        m.run(0x38ccb4,0x3be510)
        for ptr in (area,area+0x28):
            m.run(0x3be510 if ptr==area else 0x3be594,0x3bf5f8)
            assert [m[i] for i in range(4,10)]==[ptr,0,640,224,0,0]
            init_frame(m,0x70,0x60)
            for k in range(5):
                m.allow(ptr+8*k,8)
            m.run(0x3bf5f8,0x3be594 if ptr==area else 0x3be5b0)
            assert m['sp']==STACK-0xd0
            assert m.mem[ptr,8]==0x66 and m.mem[ptr+0x10,8]==(10<<9)
            display=m.mem[ptr+0x18,8]
            assert ((display>>23)&15, (display>>32)&4095)==(3,2559)
            assert display>>44==(447 if interlace and frame else 223)
            assert m.mem[ptr+0x20,8]==0
            reached.update(set(m.trace)&{0x3bf6c4,0x3bf718,0x3bf76c,0x3bf7e0})
            total+=1
    assert len(reached)==4
    return total


def vectors(code):
    """Follow all eight burst vectors through their pointer increments and callee stores."""
    tested=0
    touched=set()
    base=0x740000
    # Each helper does aligned vector loads and one store. Verify the encoded
    # addresses independently, modelling no VU arithmetic.
    layouts={
        0x3c4498:((0,5,54),(4,6,54),(16,4,62)),
        0x2f60b0:((0,5,54),(4,6,54),(16,4,62)),
        0x3c44b0:((0,5,54),(20,4,62))}
    def check(cpu,entry,addresses):
        for (delta,reg,op),expected in zip(layouts[entry],addresses,strict=True):
            x=w(code,entry+delta)
            assert (x>>26,x>>21&31)==(op,reg)
            a=(cpu[reg]+signed(x))&U32
            assert a==expected and a%16==0
            if op==62: touched.add(a)
    for age,bits in product(range(10,26),(0,1,0x7ffe,0xffffffff)):
        m=Machine(code,s4=age,s7=base)
        # Start with the second entry. paths.burst checks both and their allocation.
        m.run(0x2da2c0,0x2da2c4)
        m['s6']=base+0x800
        m.allow(STACK+0x138)
        m.run(0x2da2d8,0x2ed628)
        index=8*(age-10)
        first=base+0x800+index*16
        assert [m[i] for i in range(4,10)]==[first,0,0,0x7fff,0x7fff,8]
        init_frame(m,0xa0,0x90)
        m.f[20]=0x40200000
        vsp=STACK-0x100
        for off in (0,4,8,12,0x50): m.allow(vsp+off)
        for off in (0x10,0x20,0x30,0x40): m.allow(vsp+off,8)
        for j in range(8):
            for off in (0,4,8,12): m.allow(first+16*j+off)
        def random(cpu):
            cpu.clobber()
            cpu[2]=bits
        def rotate(cpu):
            addr=first+16*len(initialized)
            assert addr<base+0x1000
            check(cpu,0x3c4498,(addr,vsp,addr))
            initialized.append(addr)
            cpu.clobber()
        m.calls[0x2ebc08]=random
        m.calls[0x3c4498]=rotate
        initialized=[]
        # Also cover the unmodified sine routine's one-word look-behind at
        # phase 0x7fff. That address is in BSS. Do not infer a sine value.
        for a in (-1,0,1,2,0x3ffe,0x3fff,0x4000):
            m.seed(0x62e4c0+4*a,0)
        m.run(0x2ed628,0x2da32c,limit=1600)
        assert initialized==list(range(first,first+128,16))
        assert m['sp']==STACK
        m.run(0x2da32c,0x2da340)
        for k in range(8):
            j=index+k
            p=base+j*16
            q=p+0x800
            assert p<base+0x800 and q<base+0x1000
            m.run(0x2da340,0x2f60b0)
            check(m,0x2f60b0,(p,q,p))
            m.clobber()
            m.run(0x2da354,0x2da364)
            m.run(0x2da36c,0x2da374)
            check(m,0x3c44b0,(p,p))
            m.clobber()
            m.run(0x2da37c,0x2da38c)
            m.run(0x2da394,0x2da39c)
            check(m,0x3c44b0,(q,q))
            m.clobber()
            m.allow(base+0x17830+j,1).allow(base+0x178b0+j,1)
            end=m.run(0x2da3a8,0x2da340,0x2da3cc)
            assert end==(0x2da3cc if k==7 else 0x2da340)
            assert m.mem[base+0x17830+j,1]==128 and m.mem[base+0x178b0+j,1]==bits&15
            tested+=1
    assert touched==set(range(base,base+0x1000,16))
    return tested
