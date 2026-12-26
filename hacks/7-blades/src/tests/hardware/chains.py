"""Read-only checks against two complete movie queue entries in EE RAM."""
import struct

STRIDE=0x35640
HALF=0x1ab00
FRAME=0x118000
SLOT=32768


def layout(width,height):
    assert width==640 and height in (320,448)
    blocks=(width//16)*(height//16)
    assert blocks*1024==4*width*height<=FRAME
    chain=64+blocks*96+160
    assert chain<=HALF and 64+2*HALF==STRIDE
    assert 0x63e9e0+STRIDE*2<=0x6a9680
    assert FRAME*2==0x230000
    return blocks,chain


def check_tag_buffers(data,base,width,height):
    """Validate CNT / REF / END, GIF transfers, source span and field vertices."""
    blocks,chain=layout(width,height)
    assert len(data)==STRIDE*2 and base%64==0
    assert 0x100000<=base<=0x02000000-2*FRAME
    def read(off):
        return struct.unpack_from('<QQ',data,off)
    def draw(at):
        assert read(at)==(0x70000009,0)
        assert read(at+16)==(0x1000000000008008,0xe)
        assert read(at+32)==(0,0x3f)
        assert read(at+48)==(0x60,0x14)
        tex0,reg=read(at+64)
        assert reg==6 and (tex0&0x3fff)==FRAME//256
        assert (tex0>>14)&63==10 and (tex0>>20)&63==0
        assert read(at+80)==(0x116,0)
        assert read(at+96)==(0x80008,3)
        assert read(at+112)==(((2048-height//4)*16<<16)|(2048-width//2)*16,5)
        assert read(at+128)==(((height*16+8)<<16)|(width*16+8),3)
        assert read(at+144)==(((2048+height//4)*16<<16)|(2048+width//2)*16,5)
    for slot in (0,1):
        offset=slot*STRIDE+64
        assert read(offset)==(0x10000003,0)
        assert read(offset+16)==(0x1000000000000002,0xe)
        assert read(offset+32)==(((10<<16)|(FRAME//256))<<32,0x50)
        assert read(offset+48)==(16<<32|16,0x52)
        for block in range(blocks):
            start=offset+64+96*block
            assert read(start)==(0x10000004,0)
            assert read(start+16)==(0x1000000000000002,0xe)
            col,row=divmod(block,height//16)
            assert read(start+32)==((row*16<<48)|(col*16<<32),0x51)
            assert read(start+48)==(0,0x53)
            assert read(start+64)==(0x0800000000000040,0)
            src=base+slot*FRAME+block*1024
            assert read(start+80)==(0x30000040|(src<<32),0)
            assert src+1024<=base+(slot+1)*FRAME
        draw(offset+chain-160)
        draw(offset+HALF)
    return blocks,chain


def check_captions(data):
    """Follow an inlined GIF stream from its DMA CNT tag through the final END."""
    assert 128<=len(data)<=SLOT and len(data)%16==0
    def words(p):
        return struct.unpack_from('<QQ',data,p)
    first=words(0)
    assert first==((0x10000000|((len(data)-32)//16)),0),first
    assert words(len(data)-16)==(0x70000000,0)
    p=16
    stop=len(data)-16
    packets=[]
    while p<stop:
        tag,regs=words(p)
        count=tag&0x7fff
        eop=tag>>15&1
        nreg=tag>>60 or 16
        mode=tag>>58&3
        if mode==0:
            n=count*nreg
        elif mode==1:
            n=(count*nreg+1)//2
        else:
            n=count
        end=p+(n+1)*16
        assert end<=stop,(p,end,stop,hex(tag),hex(regs))
        packets.append((mode,nreg,regs,eop,count))
        p=end
    assert p==stop and packets[-1][3],(p,stop,packets[-1])
    return packets
