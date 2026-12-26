"""Readback and bounded archive loading checks against the actual disc.

Follow the PAL stage-data callback at 38D358/3A43F8 using every data PES in
the converted files. File, heap and stack addresses are EE virtual addresses.
The model checks memcpy arguments and allocation bounds. It does not emulate
PSS decoding, audio playback or the IOP. Storage devices may use other
read-ahead policies, and hardware read failures are outside this model.
"""
from ee import *
from machine import Machine, STACK, SAVED, RETURN, U32
from chains import layout
import b7_remux as pss

TOP=0x1740000
FIRST=0x750000
MAP_SPACE=0x2a340
MOVIE_SPACE=0x240000
SCRIPT_LIMIT=2048
RING=0x1f3b800
TABLE=0x720000
SECTOR=2048


def parse(movie,expected):
    assert movie[-4:]==b'\0\0\1\xb9' and len(movie)%16384==4
    assert sha(movie)==expected['output_sha256']
    spans=[]
    payload=bytearray()
    for pos in range(0,len(movie)-4,16384):
        block=movie[pos:pos+16384]
        assert block[:4]==b'\0\0\1\xba'
        for offset,size in pss.data_pes(block)[0]:
            assert size>0 and 4<=offset<16384 and offset+size<=16384
            assert block[offset-4:offset]==b'\xff\x90\0\0'
            assert (pos+offset)%0x20000+size<=0x20000
            spans.append((pos+offset,size))
            payload.extend(block[offset:offset+size])
    n=int(expected['members'])
    if not n:
        assert not spans
        return [],payload,[]
    PAL_size=int(expected['eu_data'])
    assert sha(payload[:PAL_size])==expected['data_sha256']
    assert len(payload)==PAL_size+int(expected['zero_tail'])
    assert struct.unpack_from('<I',payload)[0]==n
    entries=[struct.unpack_from('<II',payload,4+32*i+24) for i in range(n)]
    end=entries[-1][0]+entries[-1][1]
    assert end==int(expected['last_end'])
    assert end<=PAL_size<len(payload) and not any(payload[end:])
    assert entries[0][0]==(4+n*32+2047)&~2047
    for i,(offset,size) in enumerate(entries):
        assert offset%2048==0 and offset+size<=end
        if i: assert entries[i-1][0]+entries[i-1][1]<=offset
    return spans,payload,entries


class Load:
    """Use the code for table sizing, sector conversion, heap allocation and end-of-archive."""
    def __init__(self,code,entries,payload,existing=False,mapped=False):
        self.code=code
        self.m=m=Machine(code)
        self.existing=existing
        self.count=len(entries)
        self.slot=(-1 if existing else 1)*(61 if mapped else 1)
        self.ptr=0x566ce4+60*abs(self.slot)
        self.state=0
        self.table_written=0
        self.total_written=0
        self.pending=0
        self.terminal=None
        self.data_offset=entries[0][0]
        self.length=sum(entries[-1])-self.data_offset
        self.top=TOP-(MAP_SPACE if mapped else 0)
        self.limit=self.top+0x300000
        self.lower=FIRST+MOVIE_SPACE+(SCRIPT_LIMIT if mapped else 0)
        self.addr=self.limit-((self.length+63)&~63)
        assert self.length>0x300000 and self.lower<self.addr<self.addr+self.length<=self.limit
        for off in range(16,129,16):m.allow(STACK-off,8)
        for i in range(16,22):m[i]=SAVED+i
        for off in (0x2f88,0x2f90,0x2f8c):
            m.allow(GP-off)
        # The existing-index branch loads the prior destination in its
        # delay slot. It must not use that value as a copy destination.
        if existing: m.seed(GP-0x2f90,0xdeadbeef)
        # The map run reserves the largest permitted script, plus the
        # extra high-heap reservation measured in the transition trials.
        m.seed(GP-0x3788,self.lower).seed(GP-0x3784,self.top,rw=True)
        m.seed(self.ptr+0x18,self.count if existing else 0,rw=True)
        m.seed(self.ptr+0x1c,TABLE,rw=True).allow(self.ptr+0x20)
        for i,(o,z) in enumerate(entries):
            m.seed(TABLE+i*32+24,o//2048 if existing else o,rw=True)
            m.seed(TABLE+i*32+28,z)
        m.calls[0x3d4e40]=self.alloc
        m.calls[0x3d5848]=self.copy
        m.seed(GP-0x2fc7,self.slot,1)
        m.allow(GP-0x2fc8,1)
        self.header=payload[:4]
        assert TABLE+32*self.count<0x730000
        self.descriptor=0x736000

    def alloc(self,m):
        assert not self.existing and m['a0']==32*self.count
        m.clobber()
        m['v0']=TABLE

    def copy(self,m):
        dst,src,n=m.r[4:7]
        assert self.begin<=src<=src+n<=self.end
        assert RING<=src and src+n<=RING+0x20000
        logical=self.at+src-self.begin
        if TABLE<=dst<TABLE+32*self.count:
            assert not self.existing
            assert dst==TABLE+self.table_written and logical==self.table_written+4
            self.table_written+=n
            assert self.table_written<=self.count*32
        else:
            assert self.existing or self.table_written==self.count*32
            assert dst==self.addr+self.total_written and logical==self.data_offset+self.total_written
            self.total_written+=n
            assert self.total_written<=self.length and dst+n<=self.limit
        m.clobber()
        m['v0']=dst

    def feed(self,position,size):
        m=self.m
        self.begin=RING+position%0x20000
        self.end=self.begin+size
        self.at=self.pending
        self.pending+=size
        if self.at==0:
            assert size>=4
            for i,v in enumerate(self.header): m.seed(self.begin+i,v,1)
        m.seed(GP-0x2fc8,self.state,1,True)
        m.seed(self.descriptor+8,self.begin-4).seed(self.descriptor+12,size+4)
        m['a1']=self.descriptor
        m['ra']=RETURN
        m.run(0x38d358,RETURN,limit=8000)
        assert m['sp']==STACK and m['v0']==1
        assert all(m[i]==SAVED+i for i in range(16,22))
        self.state=m.mem[GP-0x2fc8,1]
        assert self.state in (1,2,3,4,5,255),f'unexpected loader state {self.state} at {position:x}'
        if self.state==255 and self.terminal is None:
            self.terminal=position+size
        m.trace.clear()
        m.reads.clear()
        m.writes.clear()

    def finish(self):
        m=self.m
        assert self.total_written==self.length and self.state==255 and self.terminal
        assert m.mem[GP-0x3784,4]==self.top and m.mem[self.ptr+0x20,4]==self.addr
        return self.addr,self.terminal


def check_one(code,movie,row,cached=False,mapped=False):
    spans,data,entries=parse(movie,row)
    if not spans: return 0,0,0,0,0
    load=Load(code,entries,data,cached,mapped)
    for pos,n in spans:
        load.feed(pos,n)
    start,done=load.finish()
    return len(spans),len(data),start,done,len(data)-int(row['last_end'])


def allocator(code,top,request,address):
    """Check the exact allocation boundary without continuing to a null copy."""
    for bottom,success in ((FIRST+MOVIE_SPACE+SCRIPT_LIMIT,True),
                           (address,True),(address+64,False)):
        assert bottom<top and bottom%64==0
        m=Machine(code,a0=request)
        m.seed(GP-0x3788,bottom).seed(GP-0x3784,top,rw=True)
        m.run(0x3a2fa8,RETURN)
        assert m['v0']==(address if success else 0)
        assert m.mem[GP-0x3784,4]==(address if success else top)


def test_disc(iso):
    from b7_pal60_udf import _volume,_files
    sys.path.insert(0,str(ROOT/'tests'))
    from filesystems import names
    with Path(iso).open('rb') as fp, Iso(str(iso)) as game:
        udf=sorted(names(fp))
        entries=sorted(game.files(),key=lambda f:f.lba)
        assert sorted((f.path,f.lba,f.size)for f in entries)==udf and len(entries)==155
        assert len(list(_volume(game)))==3 and len(list(_files(game)))==155
        assert game.volume_sectors==2273890
        assert game.file_size==game.volume_sectors*2048
        assert struct.unpack_from('>I',game.read(16,2048),84)[0]==game.volume_sectors
        files={e.path:e for e in entries}
        for i,e in enumerate(entries):
            n=(e.size+2047)//2048
            assert e.lba+n<game.volume_sectors and e.lba>=463
            if i+1<len(entries):assert e.lba+n<=entries[i+1].lba
            fp.seek(e.rec_pos+2)
            sector,sectorBE,length,lengthBE=struct.unpack('<4I',fp.read(16))
            assert (sector,length)==(e.lba,e.size)
            assert struct.unpack('>II',struct.pack('<II',sectorBE,lengthBE))==(sector,length)
        boot=list(csv.DictReader((HERE/'boot-index.csv').open()))
        assert len(boot)==144 and len({r['name'] for r in boot})==144
        assert sum(r['name'].endswith('.PSS') for r in boot)==94
        for r in boot:
            e=files[r['name']]
            assert (e.lba,e.size)==(int(r['lba']),int(r['size']))
        assert files['/MOVIE/G2/G1110_2S.PSS'].lba==2260128
        assert files['/MOVIE/Y0/Y0150.PSS'].lba==2267873
        return entries


def run(out):
    entries=test_disc(out)
    manifest={r['movie']:r for r in csv.DictReader((ROOT/'audit.csv').open())}
    code=get(out)
    assert w(code,0x38d700)==0x24040050 and w(code,0x38d704)==0x24050005
    assert w(code,0x38cebc)==0x3c060001 and w(code,0x38d7d4)==0x000622c3
    assert w(code,0x38d558)==0x3c020002
    result=[]
    with Iso(str(out)) as game:
        for e in entries:
            if e.path not in manifest: continue
            k=manifest[e.path]
            blocks,size=layout(int(k['jp_width']),int(k['jp_height']))
            d=game.read_file(e)
            items,n,start,done,tail=check_one(code,d,k)
            if items:
                assert check_one(code,d,k,True)==(items,n,start,done,tail)
                mapped=start-MAP_SPACE
                expected=(items,n,mapped,done,tail)
                assert check_one(code,d,k,False,True)==expected
                assert check_one(code,d,k,True,True)==expected
                first=(int(k['members'])*32+4+2047)&~2047
                request=int(k['last_end'])-first-0x300000
                allocator(code,TOP,request,start)
                allocator(code,TOP-MAP_SPACE,request,mapped)
            assert e.size==int(k['out_bytes'])
            end=e.lba+(e.size+2047)//2048
            assert game.read(end-1,2048)[4:]==bytes(2044)
            rounded=e.lba+32*((e.size+65535)//65536)
            margin=game.volume_sectors-1-(rounded+80)
            assert margin>=0
            result.append(dict(movie=e.path,lba=e.lba,sectors=end-e.lba,read_margin=margin,
                               members=k['members'],packets=items,payload=n,extra=tail,
                               destination=f'{start:08x}' if start else '',end_packet_offset=done,
                               mapped=f'{mapped:08x}' if items else '',
                               map_margin=mapped-FIRST-MOVIE_SPACE-SCRIPT_LIMIT if items else '',
                               field_bytes=size,field_free=0x1ab00-size))
            if len(result)%10==0:print('Media readback',len(result),flush=True)
            del d
    assert len(result)==94 and sum(r['packets']>0 for r in result)==66
    assert sum(int(r['members']) for r in result)==14838
    print('Minimum modeled map gap',min(r['map_margin']for r in result if r['packets']))
    print('Files',len(result),'packets per pass',sum(r['packets'] for r in result),
          'minimum read margin',min(r['read_margin'] for r in result))
    return result


if __name__=='__main__':
    assert __debug__
    if sys.flags.optimize: raise SystemExit('Use normal Python without -O')
    rows=run(sys.argv[1])
    if len(sys.argv)>2:export(sys.argv[2],rows)
