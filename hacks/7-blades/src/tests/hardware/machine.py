"""Execute selected integer paths directly from the EE executable.

This deliberately small model handles the encodings used by paths.py, both
branch delay rules and scalar register widths. A read must be initialized.
Every store has to be explicitly permitted. Called functions can be replaced
with documented test doubles. It is not a cycle, cache, FPU or DMAC simulator.
"""
import struct
from ee import w, signed, parts, link, MEM, GP, regs, START, END, D

U32 = (1<<32)-1
U64 = (1<<64)-1
STACK = 0x01f80000
RETURN = 0x002087e0
SAVED = 0x50607080c0d0e0f0


class Machine:
    def __init__(self, code, **values):
        self.code = code
        self.r = [None]*34
        self.r[0],self.r[28],self.r[29],self.r[31] = 0,GP,STACK,RETURN
        self.f = {}
        self.pc = 0
        self.cc = None
        self.count = None
        self.mem = {}
        self.allowed = set()
        self.reads = []
        self.writes = []
        self.trace = []
        self.calls = {}
        for k,v in values.items():
            self[k] = v

    def __getitem__(self, name):
        i = name if isinstance(name,int) else regs.index(name)
        v = self.r[i]
        assert v is not None, f'unset {regs[i]} at {self.pc:x}'
        return v

    def __setitem__(self, name, v):
        i = name if isinstance(name,int) else regs.index(name)
        if i: self.r[i] = v & U64

    def clobber(self):
        for i in [*range(1,16),24,25,32,33]:
            self.r[i] = None
        self.f = {i:v for i,v in self.f.items() if i>=20}

    def address(self, a, size):
        assert a%size==0 and 0x100000<=a<=0x2000000-size, f'bad address {a:x}/{size} at {self.pc:x}'

    def allow(self,a,size=4):
        self.address(a,size)
        self.allowed.add((a,size))
        return self

    def seed(self,a,v,size=4,rw=False):
        self.address(a,size)
        self.mem[a,size] = v & ((1<<(size*8))-1)
        if rw:
            self.allow(a,size)
        return self

    def read(self,a,n):
        self.address(a,n)
        self.reads.append((self.pc,a,n))
        if (a,n) in self.mem:
            return self.mem[a,n]
        assert END<=a<=0x51d5d5-n and a-D+n<=len(self.code), f'unseeded {a:x}/{n} at {self.pc:x}'
        return int.from_bytes(self.code[a-D:a-D+n],'little')

    def store(self,a,n,v):
        self.address(a,n)
        assert (a,n) in self.allowed, f'store {a:x}/{n} at {self.pc:x}'
        self.seed(a,v,n)
        self.writes.append((self.pc,a,n,self.mem[a,n]))

    def execute(self,pc):
        self.pc=pc
        self.trace.append(pc)
        x=w(self.code,pc)
        if not x: return
        o,s,t,d,k,f=parts(x)
        imm=signed(x)
        if o in MEM:
            op,n=MEM[o]
            addr=(self[s]+imm)&U32
            assert op in ('ld','lw','lwu','lh','lhu','lb','lbu','sd','sw','sh','sb','lwc1','swc1'),op
            if op[0]=='s':
                self.store(addr,n,self.f[t] if op=='swc1' else self[t])
            elif op=='lwc1':
                self.f[t]=self.read(addr,n)
            else:
                v=self.read(addr,n)
                self[t]=v if op.endswith('u') else signed(v,8*n)
        elif o==0 and f in (0,2,3,56,58,59,60,62,63):
            v=self[t]
            if f in (56,60): self[d]=v<<(k+(32 if f==60 else 0))
            elif f in (58,62): self[d]=v>>(k+(32 if f==62 else 0))
            elif f in (59,63): self[d]=signed(v,64)>>(k+(32 if f==63 else 0))
            elif f==0: self[d]=signed(v<<k,32)
            elif f==2: self[d]=signed((v&U32)>>k,32)
            else: self[d]=signed(v,32)>>k
        elif o==0 and f in (10,11):
            if bool(self[t])==bool(f&1):
                self[d]=self[s]
        elif o==0 and f in (16,18):
            self[d]=self[33 if f==16 else 32]
        elif o==0 and f in (24,25,26,27):
            a,b=(self[i]&U32 if f&1 else signed(self[i],32) for i in (s,t))
            if f in (26,27):
                assert b!=0 and not (a==-0x80000000 and b==-1), f'bad DIV at {pc:x}'
                q=(abs(a)//abs(b))*(-1 if (a<0)!=(b<0) else 1)
                lo,hi=q,a-b*q
            else:
                lo=a*b
                hi=lo>>32
                self[d]=signed(lo,32)
            self[32]=signed(lo,32)
            self[33]=signed(hi,32)
        elif o==28 and f==24:
            # MULT1. Only the GPR destination is consumed on the GS setup paths.
            self[d]=signed(self[s]*self[t],32)
        elif (o==0 and f==34) or o==8:
            v=signed(self[s],32)+(-signed(self[t],32) if o==0 else imm)
            assert -(1<<31)<=v<1<<31,'trapping arithmetic overflow'
            self[d if o==0 else t]=v
        elif o==0 and f in (33,35,36,37,38,42,43,45,47):
            a,b=self[s],self[t]
            if f==33: self[d]=signed(a+b,32)
            elif f==35: self[d]=signed(a-b,32)
            elif f==36: self[d]=a&b
            elif f==37: self[d]=a|b
            elif f==38: self[d]=a^b
            elif f==42: self[d]=int(signed(a,64)<signed(b,64))
            elif f==43: self[d]=int(a<b)
            elif f==45: self[d]=a+b
            else: self[d]=a-b
        elif o==9: self[t]=signed(self[s]+imm,32)
        elif o==10: self[t]=int(signed(self[s],64)<imm)
        elif o==11: self[t]=int(self[s]<(imm&U64))
        elif o==12: self[t]=self[s]&(x&65535)
        elif o==13: self[t]=self[s]|(x&65535)
        elif o==14: self[t]=self[s]^(x&65535)
        elif o==15: self[t]=signed(x<<16,32)
        elif o==25: self[t]=self[s]+imm
        elif o==16 and s==0 and d==9:
            assert self.count is not None
            self[t]=signed(self.count,32)
        elif o==17 and s==4:
            self.f[d]=self[t]&U32
        elif o==17 and s==16 and f==6:
            self.f[k]=self.f[d]
        elif o==17 and s==20 and f==32:
            val=signed(self.f[d],32)
            assert -0x1000000<=val<=0x1000000
            self.f[k]=struct.unpack('<I',struct.pack('<f',val))[0]
        else:
            raise AssertionError(f'unsupported instruction {x:08x} at {pc:x}')

    def run(self,pc,*stops,limit=160):
        for _ in range(limit):
            assert not pc&3,hex(pc)
            self.pc=pc
            if pc in stops: return pc
            if pc in self.calls:
                self.trace.append(pc)
                self.calls[pc](self)
                pc=self[31]&U32
                continue
            assert START<=pc<END, f'bad execution target {pc:x}'
            x=w(self.code,pc)
            j=link(pc,x)
            if not j:
                self.execute(pc)
                pc+=4
                continue
            self.trace.append(pc)
            dest,_,likely,always,ra=j
            o,s,t,d,k,f=parts(x)
            if dest==-1: dest=self[s]&U32
            if always: take=True
            elif o==1: take=(signed(self[s],64)>=0)==bool(t&1)
            elif o in (4,5,20,21): take=(self[s]!=self[t])==bool(o&1)
            elif o in (6,7,22,23): take=(signed(self[s],64)>0)==bool(o&1)
            elif o==17 and s==8 and self.cc is not None: take=self.cc==bool(t&1)
            else: raise AssertionError(f'bad branch {pc:x}')
            if ra: self[ra]=pc+8
            if take or not likely:
                assert link(pc+4,w(self.code,pc+4)) is None,hex(pc)
                self.execute(pc+4)
            pc=dest if take else pc+8
        raise AssertionError(f'path did not terminate near {pc:x}')
