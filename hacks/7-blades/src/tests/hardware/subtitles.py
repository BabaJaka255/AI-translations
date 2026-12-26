"""Test caption memory bounds with every language in the user's disc.

The runner executes the original packet, cue, string copy, glyph and GIF code,
including the changed instructions. Only measurements leave the test.
"""
import zlib
from collections import Counter
from ee import *
from machine import Machine, STACK, RETURN, SAVED, U32
from chains import check_captions

TEXT=0x720000
SCRATCH=0x53d120
PACKET=0x750000
GSSTATE=0x51dce4


def decode(data):
    assert data[:4]==b'1.\\.'
    end=int.from_bytes(data[4:8],'big')
    assert 0<end<=2048
    out=bytearray()
    n=8
    while len(out)<end:
        token=data[n]
        n+=1
        assert token
        if token<128:
            assert n+token<=len(data)
            out.extend(data[n:n+token])
            n+=token
        else:
            offset=data[n]+1
            n+=1
            assert offset<=len(out)
            for _ in range(258-token):
                out.append(out[-offset])
    assert len(out)==end
    assert not any(data[n:])
    return out


def extract(path):
    archive=get(path,'/EFF/SUBTITLE.NCB')
    count=struct.unpack_from('<I',archive)[0]
    assert count==216
    entries={}
    for i in range(count):
        name,offset,size=struct.unpack_from('<24sII',archive,4+32*i)
        key=name.partition(b'\0')[0].decode('ascii')
        assert key not in entries and key[-3:] in ('GSC','GSF','GSG')
        assert offset==8192+i*2048 and 0<size<=2048 and offset+size<=len(archive)
        entries[key]=decode(archive[offset:offset+size])
    return entries


class Packet(Machine):
    def __init__(self,code,data,index,tick,upper):
        super().__init__(code)
        self.prev=PACKET+(0 if upper else 32768)
        self.first=PACKET+(32768 if upper else 0)
        self.script=data
        self.output=bytearray(32768)
        self.dirty=bytearray(32768)
        self.highest=0
        self.written=False
        self.upper=None
        self.seed(GP-0x2e68,PACKET).seed(GP-0x2e6c,self.prev,rw=True)
        self.seed(GP-0x3818,tick)
        self.seed(GP-0x31a4,TEXT+index*12 if data else 0,rw=True).seed(GP-0x31a0,TEXT if data else 0)
        self.seed(GP-0x4120,GSSTATE).seed(GSSTATE,0,rw=True).seed(GP-0x31c0,1,2)
        self.seed(GP-0x31ac,0).seed(GP-0x31a8,0)
        # TEX0 at playback, taken from the movie environment after initialization.
        self.seed(0x43ed88,0x2017d84621413f80,8)
        for off in (0x319c,0x31ac,0x31a8,0x41c0,0x41bc,0x41b8,0x41b4):
            self.allow(GP-off)
        self.seed(SCRATCH,0,1).seed(SCRATCH+128,0,1)
        for i in range(16,24): self[i]=SAVED+i
        # Non-caption drawing state routines are replaced with ABI-clobbering calls.
        for target in (0x2f33c0,0x2f33a0,0x2f4228):
            self.calls[target]=lambda m:m.clobber()
        self.calls[0x3dfde0]=self.flush
        self.peak=0

    def read(self,a,n):
        if self.first<=a<self.first+32768:
            self.address(a,n)
            i=a-self.first
            assert i+n<=32768 and all(self.dirty[i:i+n])
            return int.from_bytes(self.output[i:i+n],'little')
        if TEXT<=a<TEXT+2048:
            self.address(a,n)
            i=a-TEXT
            assert i+n<=len(self.script),(i,n,len(self.script))
            return int.from_bytes(self.script[i:i+n],'little')
        return super().read(a,n)

    def store(self,a,n,v):
        if self.first<=a<self.first+32768:
            self.address(a,n)
            i=a-self.first
            assert i+n<=32768 and not self.written
            self.output[i:i+n]=(v&((1<<(n*8))-1)).to_bytes(n,'little')
            self.dirty[i:i+n]=b'\x01'*n
            self.highest=max(self.highest,i+n)
        elif TEXT<=a<TEXT+2048:
            # The retail copy routine re-writes the second line's NUL terminator.
            assert n==1 and v==self.read(a,1)==0
        else:
            if STACK-0x200<=a<STACK:
                assert a>=self['sp'] and a+n<=STACK,(hex(a),hex(self['sp']))
                self.peak=max(self.peak,STACK-self['sp'])
                self.allow(a,n)
            if SCRATCH<=a<SCRATCH+256:
                assert n==1
                if self.pc in (0x2ebcd0,0x2ebcdc):
                    assert a<SCRATCH+128
                else:
                    assert a>=SCRATCH+128
                self.allow(a,n)
            if a==GP-0x2e6c:
                assert self.written and v==self.first
            super().store(a,n,v)

    def execute(self,pc):
        self.pc=pc
        x=w(self.code,pc)
        o,s,t,d,k,f=parts(x)
        if pc==0x2f3e18:
            assert (o,s,t)==(30,2,5)
            self.upper=self.read(self[s]+signed(x),16)
            self[t]=self.upper
        elif pc==0x3c21a8:
            assert (o,s,t)==(31,2,5) and self.upper is not None
            self.store(self[s]+signed(x),16,self.upper)
        elif o==17 and s==16 and f==2:
            assert self.f[t]==0x3f800000
            self.f[k]=self.f[d]
        elif o==17 and s==16 and f==36:
            v=struct.unpack('<f',struct.pack('<I',self.f[d]))[0]
            assert 0<=v<1<<24 and v==int(v)
            self.f[k]=int(v)
        elif o==17 and s==0:
            self[t]=signed(self.f[d],32)
        else:
            super().execute(pc)

    def flush(self,m):
        assert self['a0']==0 and not self.written and self.mem[GP-0x2e6c,4]==self.prev
        assert self.mem[STACK-0x30,4]==self.first+self.highest
        assert all(self.dirty[:self.highest])
        self.written=True
        self.clobber()

    def build(self):
        self.run(0x2f3db8,RETURN,limit=24000)
        assert self['sp']==STACK and self.mem[GP-0x2e6c,4]==self.first and self.written
        assert all(self[i]==SAVED+i for i in range(16,24))
        buf=self.output[:self.highest]
        shape=check_captions(buf)
        assert len(shape)==1 and shape[0][:4]==(0,1,14,1)
        tags=shape[0][-1]
        assert (tags-5)%5==0 and len(buf)==128+16*(tags-5)
        glyphs=(tags-5)//5
        for i in range(glyphs):
            block=list(struct.iter_unpack('<QQ',buf[112+i*80:192+i*80]))
            assert [reg for val,reg in block]==[1,3,5,3,5]
            u,v=[(block[k][0]&65535,block[k][0]>>16)for k in (1,3)]
            assert 0<=u[0]<v[0]<4096 and 0<=u[1]<v[1]<4096
            a,b=[((block[k][0]&65535)-0x6c00,(block[k][0]>>16)-0x7900)for k in (2,4)]
            assert 0<=a[0]<b[0]<=640*16 and 0<=a[1]<b[1]<=224*16
            assert b[0]-a[0]==b[1]-a[1]==14*16 and a[1]//16 in (192,198,205)
        return len(buf),zlib.crc32(buf),self.peak


def replay_watch(rows,blank):
    with (HERE/'rc6-watch.csv').open(newline='') as f:
        data=list(csv.DictReader(f))
    total=0
    for scene,name in (('93','G0060.GSC'),('33','G0070.GSC')):
        timings=[r for r in rows if r['script']==name]
        assert timings
        for c in data:
            if c['enabled']!='1' or c['st']!=scene or c['width']!='640': continue
            frame=int(c['movie'])
            match=[r for r in timings if r['start']<=frame<r['end']]
            assert len(match)<=1
            expected=match[0]['crc'] if match else blank
            assert int(c['hash'],16)==int(expected,16),(scene,frame,expected,c['hash'])
            total+=1
    assert total==4996
    print('Matched packet CRCs for',total,'active watch samples',flush=True)


def check_heap(scripts):
    """Compare the script allocation model with the English packet base on the EE."""
    from streams import FIRST, SCRIPT_LIMIT, MOVIE_SPACE
    from evidence import rows
    seen=set()
    for table in ('movies','early-files','watch-files','maps-files'):
        for row in rows(table):
            stem=Path(row.get('movie',row.get('file'))).stem.upper().split('_')[0]
            sizes=[]
            for suffix in ('.GSC','.GSF','.GSG'):
                key=stem+suffix
                data=scripts.get(key,b'')
                if data:
                    seen.add(key)
                sizes.append((len(data)+63)&~63)
            assert max(sizes)<=SCRIPT_LIMIT and all(sizes)==any(sizes)
            assert int(row['base'],16)==FIRST+sizes[0],(table,stem)
            if row.get('load')=='1':
                assert int(row['dest'],16)-FIRST-MOVIE_SPACE>max(sizes)
    assert seen==scripts.keys()
    longest=[max(len(data)for name,data in scripts.items()if name.endswith(k)) for k in 'CFG']
    assert longest==[1772,1847,1876]
    print('Checked measured caption bases. Largest unpacked scripts by language',longest)


def run(path):
    scripts=extract(path)
    check_heap(scripts)
    code=get(path)
    blank_n,blank_crc,_=Packet(code,None,0,0,False).build()
    assert blank_n==128
    reference={}
    for r in csv.DictReader((ROOT/'caption-bounds.csv').open()):
        key=Path(r['movie']).stem.split('_')[0]+'.'+r['language']
        reference[key,int(r['cue'])]=r
    assert len(reference)==3650 and {k for k,i in reference}==scripts.keys()
    rows=[]
    for name,data in sorted(scripts.items()):
        if name=='G0010.GSC' or name=='Y0010.GSC':
            print('Subtitle check',len(rows),'of 3650',flush=True)
        first=struct.unpack_from('<I',data,8)[0]
        assert first>=24 and first%12==0 and first<len(data)
        assert struct.unpack_from('<I',data,first-4)[0]==U32
        prior=0
        for j in range(first//12-1):
            start,end,off=struct.unpack_from('<III',data,j*12)
            assert first<=off<len(data) and start<end
            ref=reference[name,j+1]
            assert [start,end]==[int(ref[t]) for t in ('start','end')]
            text=bytes(data[off:data.index(0,off)])
            assert text.endswith(b'\t') and all(c>=32 or c==9 for c in text)
            lines=text[:-1].split(b'\t')
            assert len(lines)==int(ref['lines']) and len(lines) in (1,2)
            lengths=list(map(len,lines))
            assert 0<lengths[0]<80 and max(lengths)<127
            count=sum(c>32 for c in text)
            size,crc,peak=Packet(code,data,j,start,j%2).build()
            assert size==128+80*count
            rows.append(dict(movie=ref['movie'],script=name,cue=j+1,start=start,end=end,lines=len(lines),
                             longest=max(lengths),glyphs=count,bytes_used=size,peak_local=peak,
                             crc=f'{crc:08x}',overlap=int(start<prior),past_end=int(int(ref['end_minus_frames'])>0)))
            prior=end
    assert len(rows)==3650
    assert Counter(r['script'][-1] for r in rows)=={'C':1217,'F':1209,'G':1224}
    assert sum(r['past_end']for r in rows)==9 and sum(r['overlap']for r in rows)==4
    replay_watch(rows,f'{blank_crc:08x}')
    print('Cues',len(rows),'maximum bytes',max(r['bytes_used']for r in rows),
          'max stack in modeled calls',max(r['peak_local']for r in rows))
    return rows


if __name__=='__main__':
    if not __debug__: raise SystemExit('Assertions required')
    output=run(sys.argv[1])
    if len(sys.argv)>2:export(sys.argv[2],output)
