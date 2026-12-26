"""Experimental PAL bridge for the English reflections build. Requires both discs."""
import argparse
import hashlib
from pathlib import Path
import shutil
import struct

from b7_build_jp import addiu, lui
from b7_flare import Iso, bp, br, unpack, write_exe

# The English build bypasses the Japanese tutorial message switches,
# text renderer, two sword effects and status renderer. Keep the heap intact.
# (PAL start, SLPM destination, exclusive end of available space).
BLOCKS = (
    (0x2fdb80, 0x2f3900, 0x2f39b0),
    (0x2fdc00, 0x203230, 0x203380),
    (0x2fdd00, 0x22fda0, 0x2311a8),
    (0x2ff040, 0x231280, 0x232618),
    (0x300368, 0x2e7740, 0x2e7798),
    (0x300390, 0x2dffc8, 0x2e02bc),
)
STATE = 0x2f3890
OFFSET = 0x1ff000
MOVIES = ('G1040_1D', 'G0050_1E')
# SLES -> SLPM engine functions used by the bridge and camera.
CALLS = {
    0x25cee0:0x260990, 0x2ec668:0x2f1820, 0x389370:0x382cb0,
    0x394dd8:0x3902a0, 0x394e28:0x3902f0, 0x395a70:0x390f38,
    0x396b98:0x3920b8, 0x396c50:0x392170, 0x3a54d8:0x3a3730,
    0x3a5508:0x3a3760, 0x3a75f8:0x3a5828, 0x3aa058:0x3a8140,
    0x3aef80:0x3acef0, 0x3b3660:0x3b1a58, 0x3b3ba0:0x3b1f98,
    0x3bd308:0x3baed0, 0x3bd610:0x3bb1d8, 0x3bd6e0:0x3bb2a8,
    0x3cfca0:0x3cd0d0, 0x3d0410:0x3cd840, 0x3d58f8:0x3d3318,
    0x3d5a68:0x3d3488,
}


def jump(addr, link=False):
    return (0x0c000000 if link else 0x08000000) | (addr >> 2)


def branch(w):
    return w >> 26 in (1,4,5,6,7,20,21,22,23) or w >> 21 == 0x228


def signed(w):
    return (w & 65535) - (65536 if w & 32768 else 0)


def relocate(pal):
    start, end = 0x2fdb80, 0x300648
    code = dict(zip(range(start,end,4),struct.unpack('<%dI'%((end-start)//4),pal[start-OFFSET:end-OFFSET])))
    prefix = set()
    # Convert private GP references to absolute accesses. For delay slots
    # insert LUI before the branch, leaving its delay instruction in place.
    for pc,w in code.items():
        if w >> 21 & 31 == 28 and w >> 26 in (35,43,49,57):
            if signed(w) not in (-0x360c,-0x4070):
                prev = code[pc-4]
                prefix.add(pc-4 if branch(prev) or prev >> 26 == 3 else pc)
    blocks, loc = {}, {}
    starts = {pc:addr for pc,addr,_ in BLOCKS}
    for pc,w in code.items():
        if pc in starts:
            if pc in (0x2fdc00,0x2ff040,0x300390):
                out.extend((jump(starts[pc]),0))
            base = starts[pc]
            out = blocks[base] = []
        loc[pc] = base + 4*len(out)
        if pc in prefix:
            out.append(lui(1,0x2f))
        op, lo = w >> 26, w & 65535
        if op == 3:
            w = jump(CALLS[(w & 0x3ffffff)*4],True)
        elif op == 15 and lo in (0x44,0x45,0x4b,0x4e):
            w = (w & ~65535) | {0x44:0x20,0x45:0x2f,0x4b:0x49,0x4e:0x4c}[lo]
        elif op in (9,49,57) and lo in (0x79c0,0x79c4,0x79c8,0x7e80,0x7e82,0x7e84,0x80e0,0x81b0,0x8350):
            w = (w & ~65535) | (0x2b10 + lo - 0x79c0 if lo < 0x8000 else 0x3610 + lo - 0x80e0)
        elif pc in (0x2fee14,0x2ff118,0x2fde28):
            w = (w & ~65535) | (0x8a50 if pc == 0x2fde28 else 0x4620)
        elif w >> 21 & 31 == 28 and op in (35,43,49,57):
            off = signed(w)
            if off in (-0x360c,-0x4070):
                w = (w & ~65535) | (0xbfe4 if off == -0x360c else 0xb7f0)
            else:
                if -0x6304 <= off <= -0x62e0:
                    addr = STATE + off + 0x6304
                else:
                    addr = STATE + 0x30 + {-0x4054:0,-0x4050:4,-0x404c:8,-0x4068:12}[off]
                w = (w & 0xfc1f0000) | 1<<21 | (addr & 65535)
        out.append(w)
    for pc,w in code.items():
        if pc in starts:
            base = starts[pc]
            out = blocks[base]
        if branch(w):
            i = (loc[pc]-base)//4 + int(pc in prefix)
            dest = loc[pc+4+4*signed(w)]
            if not -32768 <= (dest-base)//4-i-1 <= 32767:
                raise ValueError(f"Branch out of range at {pc:#x}")
            out[i] = (w & ~65535) | ((dest-base)//4-i-1) & 65535
    return blocks,loc


def install(elf,pal):
    if hashlib.sha1(elf).hexdigest() != '0c5b2e5fa714560404a8e6c9b6cbd5221fb43dd3' or hashlib.md5(pal).hexdigest() != 'c5192dc8a977ea95968cca2577bb679d':
        raise ValueError('Expected the reflections test build and SLES-50109')
    d = bytearray(elf)
    def edit(a,old,new):
        if struct.unpack_from('<I',d,a-OFFSET)[0] != old:
            raise ValueError(hex(a))
        struct.pack_into('<I',d,a-OFFSET,new)
    blocks,loc = relocate(pal)
    out = []
    def emit(*words):
        addr = 0x2e7680+4*len(out)
        out.extend(words)
        return addr
    # Call original stage loader/draw, restore return address and tail-call the bridge.
    def wrap(orig,func,args):
        return emit(0x27bdffe0,0xffbf0010,jump(orig,True),0,0xdfbf0010,
                    *args,jump(loc[func]),0x27bd0020)
    init = wrap(0x3b5d58,0x2fdb80,[])
    for a in (0x2fec18,0x2fed8c,0x300fc8,0x301134):
        edit(a,jump(0x3b5d58,True),jump(init,True))
    for a,r,s,n in ((0x2fe7f4,17,16,46),(0x300b60,19,18,173)):
        tick = wrap(0x3b63f8,0x2fdd00,[addiu(4,r,0),addiu(5,s,0),addiu(6,0,n)])
        edit(a,jump(0x3b63f8,True),jump(tick,True))
    # PAL installs a camera callback only on 1E. Gate on the active stage.
    cam = emit(lui(2,0x49),0x8c424620,addiu(3,0,4),0x14430005,0,
               addiu(4,29,0),addiu(5,16,0),jump(loc[0x300368],True),addiu(6,17,0),
               0xc6010040,jump(0x3ad554),0x3c140055)
    edit(0x3ad54c,0xc6010040,jump(cam))
    edit(0x3ad550,0x3c140055,0)
    for pc,addr,limit in (*BLOCKS,(0,0x2e7680,0x2e7740)):
        words = blocks[addr] if pc else out
        blob = struct.pack('<%dI'%len(words),*words)
        if addr+len(blob)>limit:
            raise ValueError(f'Bridge block overflow at {addr:#x}')
        d[addr-OFFSET:addr-OFFSET+len(blob)] = blob
    for addr,end in ((0x202b10,0x203230),(0x2f3610,0x2f3900)):
        d[addr-OFFSET:end-OFFSET] = bytes(end-addr)
    d[STATE-OFFSET:STATE-OFFSET+40] = pal[0x51a86c-OFFSET:0x51a894-OFFSET]
    return d


# Pin both layouts. Stage 1D also repairs four references to missing tile 6D.
SOURCES = {
    '1D': ('b5e7a8ff06e424c9385c805278f0fe522cbeda96dabb55e1878cb0c6bc6f39be',
           '83c96b8e408ffd64612ef77397133252bd36494d3c378342b9c5cab255c5a063'),
    '1E': ('d515cc3045021029658b60e1c27d048aeaaa7cc726fef64f5f1e4279318adc78',
           'df1c0ec02600d0ab3299981a1f8fa5e1fa24f0ea2bbcaaad481c43c1df4ef547'),
}


def repack(movie,remote,stage):
    if tuple(hashlib.sha256(d).hexdigest() for d in (movie,remote)) != SOURCES[stage]:
        raise ValueError(f'Unexpected {stage} stage archives')
    payload = br.extract(movie)
    parts = unpack(payload)
    other = unpack(br.extract(remote))
    for name in ('config.txt','STAGE1D_4G.rh0','STAGE1D_5G.rh0','stage'+stage.lower()+'.grp'):
        parts[name] = other[name]
    names = set(other)-set(parts)
    for name in sorted(names):
        if name.startswith('STAGE1D_') and name.endswith('.rh0'):
            parts[name] = other[name]
    result = bp.ncb_build(parts.items(),bp.ncb_list(payload)[0][1])
    print(stage,len(result),len(payload),flush=True)
    if len(result)>len(payload):
        raise ValueError('Exceeded movie capacity')
    new = br.remux(movie,result)
    if unpack(br.extract(new))!=parts or br.remux(movie,b'')!=br.remux(new,b''):
        raise ValueError('Movie verification failed')
    return new


def build(src,eu,dst):
    with Iso(str(src)) as jp,Iso(str(eu)) as pal:
        exe = jp.find('/SLPM_650.08')
        code = install(jp.read_file(exe),pal.read_file('/SLES_501.09'))
        changes = []
        for name in MOVIES:
            path = '/MOVIE/G1/'+name+'.PSS'
            e = jp.find(path)
            changes.append((e.lba*2048,repack(jp.read_file(e),pal.read_file(path),name[-2:])))
        with dst.open('xb') as out,src.open('rb') as source:
            shutil.copyfileobj(source,out,8<<20)
            for off,data in changes:
                out.seek(off)
                out.write(data)
            write_exe(out,exe,code)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('reflections','europe_iso','output'):
        parser.add_argument(arg,type=Path)
    args = parser.parse_args()
    build(args.reflections,args.europe_iso,args.output)
