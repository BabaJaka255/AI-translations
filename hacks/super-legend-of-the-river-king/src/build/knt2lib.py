import paths as P
import struct, pickle, os
from pathlib import Path
ROMPATH=P.ROM
TABLE_OFF=0x2BAD5; TABLE_N=537; TEXT_END=0x2F379
def p2r(p): return 0x28000+(p&0x7FFF)
def load_single(path=P.b('knt2_single_byte.tbl')):
    t={}
    for l in Path(path).read_text(encoding='utf-8').splitlines():
        if l.startswith('#') or '=' not in l: continue
        k,v=l.rstrip('\n').split('=',1); t[int(k,16)]=v
    return t
def load_kanji(match=P.data('match_res2.pkl'),over=P.b('kanji_overrides.txt')):
    with open(match, 'rb') as source:
        res = pickle.load(source)
    k={}
    for g,v in res.items():
        if v: k[g]=v[0][0]
    if os.path.exists(over):
        for l in Path(over).read_text(encoding='utf-8').splitlines():
            l=l.strip()
            if not l or l.startswith('#'): continue
            a,b=l.split('=',1); k[int(a,16)]=b
    return k
def string_end(rom, start):
    """A 00 inside E0..EF xx is a kanji byte, including E1 00 (化)."""
    limit = min(len(rom), (start | 0x7FFF) + 1)
    p = start
    while p < limit:
        if rom[p] == 0:
            return p
        p += 2 if 0xE0 <= rom[p] <= 0xEF else 1
    raise ValueError(f'No terminator in the source bank at {start:#x}')


def japanese(rom, start, single, kanji):
    return decode(rom, start, string_end(rom, start), single, kanji)


def strings(rom):
    ptrs=[struct.unpack('<H',rom[TABLE_OFF+2*i:TABLE_OFF+2*i+2])[0] for i in range(TABLE_N)]
    tg=[p2r(p) for p in ptrs]
    return ptrs,tg,{r:string_end(rom,r) for r in set(tg)}
def decode(rom,start,end,single,kanji):
    out=[];i=start
    while i<end:
        b=rom[i]
        if b==0xCC: out.append("\n")
        elif b>=0xCD and b<0xE0: out.append("{%02X}"%b)
        elif 0xE0<=b<=0xEF:
            g=((b&0xF)<<8)|rom[i+1]; out.append(kanji.get(g,"<K%03X>"%g)); i+=1
        else: out.append(single.get(b,"<%02X>"%b))
        i+=1
    return "".join(out)
