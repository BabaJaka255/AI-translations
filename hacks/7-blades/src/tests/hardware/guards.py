"""Address checks on the inputs of changed comparisons, including unchanged consumers."""
from flow import *
from machine import Machine, STACK, RETURN, SAVED


def compare_inputs(code):
    # Do not just follow the boolean result of SLTI/SLTIU. The tested register
    # can itself be used to index an unchanged table farther down the path.
    g=graph(code)
    zones=((0x209a98,0x209c18,'6B ring'),(0x2da340,0x2da3cc,'8-vector burst'),
           (0x2da520,0x2da610,'640-vector batch'),(0x2dcb80,0x2dccd8,'C5'),
           (0x2ddca0,0x2dddb0,'age 189-196'),(0x2fe0ec,0x2fe690,'bridge groups'))
    result=[]
    for row in csv.DictReader((HERE/'words.csv').open(encoding='utf-8-sig')):
        if row['new'] not in ('slti','sltiu'): continue
        pc=int(row['pc'],16)
        x=w(code,pc)
        s=parts(x)[1]
        hits=downstream(code,g,pc,seed=s)
        assert not any(k in ('limit','indirect','divisor') for k,a in hits)
        uses=sorted(set(a for k,a in hits if k=='base'))
        labels=set()
        for use in uses:
            label=[name for a,b,name in zones if a<=use<b]
            assert len(label)==1,(hex(pc),hex(use))
            labels.update(label)
        result.append(dict(pc=row['pc'],group=row['group'],source=regs[s],threshold=signed(x),
                           addresses=' '.join(f'{a:06x}'for a in uses),cases=' + '.join(sorted(labels))))
    return result


def ages(code):
    """Effect ages are initialized to zero, then advance by zero or one."""
    count=0
    for index in range(512):
        record=0x61a020+index*0x90
        m=Machine(code,a2=index,v0=0x440000,s0=0x68,s1=0)
        m.allow(record).allow(record+4).seed(record+12,0x12345678,rw=True).seed(record+8,0xffff,2,True)
        m.run(0x2ec6a8,0x2ec78c)
        assert m.mem[record+12,4]==0 and m.mem[record+8,2]==0
        count+=1
    for active in (0,1,2,255):
        m=Machine(code).seed(GP-0x2ed0,active,1)
        m['s5']=SAVED
        m['s4']=SAVED
        m['s3']=SAVED
        for off in (0x30,0x40,0x50):
            m.allow(STACK-0x70+off,8)
        m.run(0x2ecd00,0x2ecd20)
        assert m['s4']==int(active!=0)
        for age in range(78):
            for update in (0x2ecd8c,0x2ece0c):
                m['s0']=0x61a030
                m.seed(0x61a02c,age,rw=True)
                m.run(update,update+12)
                assert m.mem[0x61a02c,4]==age+int(active!=0)
                count+=1
    return count


def ring(code):
    """Effect 6B uses the age modulo 10 in eight rows of ten 32-byte records."""
    count=0
    m=Machine(code)
    m.run(0x20919c,0x2ecec0)
    assert m['a0']==0x23d0
    part=0x710000
    end=part+0x22d0
    visited=set()
    for age in range(79):
        m=Machine(code,fp=age,s0=0x61a020,s6=part)
        m.seed(0x61a024,part).allow(0x61a028,2)
        stop=m.run(0x209538,0x209558,0x2ecfa0)
        assert (stop==0x209558)==(age<77)
        count+=1
        if age>=77:
            assert m['a0']==part and m.mem[0x61a028,2]==65535
            continue
        m.seed(STACK+0x204,1)
        m.run(0x209a5c,0x209a98)
        assert m['s7']==age%10
        for row in range(8):
            start=part+0x18d0+(row*10+age%10)*32
            assert start+32<=end
            visited.add(start)
            for off in (16,20,24,28): m.allow(start+off)
            m.seed(start,0,1,True)
            m.run(0x209a98,0x209ab4)
            assert m['s1']+0x18d0==start
            m['a0']=1
            m[2]=0
            m.f.update({0:0,1:0})
            # Check stores and loop branches. The values are placeholders.
            m.execute(0x209b24)
            m.execute(0x209b90)
            m.execute(0x209bf8)
            m.execute(0x209c00)
            m.execute(0x209c0c)
            assert {a for _,a,_,_ in m.writes[-5:]}=={start,start+16,start+20,start+24,start+28}
            stop=m.run(0x209c10,0x209a98,0x209c1c)
            assert (stop==0x209c1c)==(row==7)
            count+=1
    assert len(visited)==80 and max(visited)+32==end
    return count


def batch(code):
    """The large particle batch uses a second, distinct age-dependent allocation range."""
    part=0x730000
    count=0
    covered=set()
    for age in range(73):
        m=Machine(code,s4=age,s7=part)
        m.seed(STACK+0x144,part+0x1000)
        stop=m.run(0x2da520,0x2ed628,0x2da610)
        assert (stop==0x2ed628)==(age<4)
        count+=1
        if age>=4: continue
        assert m['a0']==part+0xb000+age*640*16 and m['t1']==640
        assert m['a0']+16*640<=part+0x15000
        m.clobber()
        m.run(0x2da574,0x2da584)
        for j in range(640):
            k=age*640+j
            assert m['s3']==k
            covered.add(k)
            m.run(0x2da584,0x2ebc08)
            m.clobber()
            m.run(0x2da5a0,0x2da5ac)
            assert m['a0']==m['a1']==part+0xb000+k*16
            m.clobber()
            m.run(0x2da5b8,0x2f60b0)
            assert m['a0']==m['a1']==part+0x1000+k*16
            assert m['a2']==part+0xb000+k*16
            assert m['a0']+16<=part+0xb000 and m['a2']+16<=part+0x15000
            m.clobber()
            flag=part+0x17930+k
            alpha=part+0x15000+4*k
            assert flag<part+0x18330 and alpha+4<=part+0x17800
            m.allow(flag,1).allow(alpha)
            m.run(0x2da5cc,0x2ebc08)
            m.clobber()
            m.run(0x2da5f0,0x2da600)
            m.f[0]=0
            stop=m.run(0x2da608,0x2da584,0x2da610)
            assert (stop==0x2da610)==(j==639)
            assert m.mem[flag,1]==0x80 and m.mem[alpha,4]==0
            count+=1
    assert covered==set(range(2560))
    return count


if __name__=='__main__':
    code=get(sys.argv[1])
    rows=compare_inputs(code)
    print('Guards',len(rows),'with address use',sum(bool(r['addresses'])for r in rows))
    if len(sys.argv)>2:export(sys.argv[2],rows)
    for fn in (ages,ring,batch):
        print(fn.__name__,fn(code))
