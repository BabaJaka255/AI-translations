"""Executable attribution, register and structural checks. Requires unmodified Europe and RC6."""
import math
from collections import Counter
from flow import *

PAL_ELF='72f85898525da0d0f1e0722be27d1b6ef7cc45543815c59bb456d6a24c727bc9'
FIVE_ELF='0124681b31180ab4e2f8e0263051c66869dde5b5bd9080b0b7b62de97054cd73'
SIX_ELF='29158840f0fd820f2fce8ff8f5f64c0991a249b590b78bcd890820917f5ffab4'
REGIONS=((0x2f3dcc,0x2f3de0),(0x2f3ecc,0x2f3ed8),(0x30389c,0x303940),(0x3e92b0,0x3e92fc),
         (0x348a7c,0x348aa8),(0x348bb4,0x348bf4),(0x38c650,0x38c6a8),(0x3a96e8,0x3a9728),
         (0x3b5688,0x3b5698),(0x2da14c,0x2da18c),(0x2e2470,0x2e24c4),(0x2e1f08,0x2e1f10),
         (0x2fe7cc,0x2fe7f0),(0x38cfcc,0x38cfd0),(0x38cff0,0x38cff8))
ORDER=(0x2f3ecc,0x2f3ed0,0x2f3ed4)


def direct(code,regions=REGIONS):
    j,xrefs,slots,loops=graph(code)
    edges=set()
    for a,b in regions:
        for pc in range(a,b,4):
            for source in xrefs[pc]:
                if not a<=source<b:
                    edges.add((source,pc))
    return sorted(edges)


def audit(original,five,six):
    from b7_pal60_control_test import check
    assert sha(original)==PAL_ELF and sha(five)==FIVE_ELF and sha(six)==SIX_ELF
    assert len(original)==len(five)==len(six)
    ph=struct.unpack_from('<8I',six,52)
    assert ph[:4]==(1,4096,START,START) and ph[4]+START==0x51d5d5
    assert ph[5]+START==0x6f2f20 and ph[6:]==(7,4096)
    assert original[:4096]==six[:4096] and original[ph[4]+4096:]==six[ph[4]+4096:]
    assert original[0x3e92b0-D:END-D]==bytes(80)
    assert six[END-D:0x3ff400-D]==original[END-D:0x3ff400-D]
    assert [w(six,a) for a in ORDER]==[w(five,a) for a in (ORDER[1],ORDER[2],ORDER[0])]
    assert five[:ORDER[0]-D]==six[:ORDER[0]-D] and five[ORDER[-1]+4-D:]==six[ORDER[-1]+4-D:]
    labels,expected=stages(original)
    assert six==expected
    assert len(labels)==575
    assert sum(a>=END for a in labels)==25
    for data,n,b in ((five,572,1055),(six,575,1067)):
        assert len([a for a in range(START,D+len(data),4) if w(data,a)!=w(original,a)])==n
        assert sum(a!=b for a,b in zip(data,original))==b
    check(original,six)
    edges={(site,0x38c694) for site in (0x224858,0x2dca64,0x2dcd88,0x2ef988,0x3b5ac4)}
    edges|={(0x2e19c8,0x3e92b0),(0x2e1f08,0x3e92e4),(0x2e245c,0x2e2474),(0x2e246c,0x2e2480),
            (0x303898,0x3038c4),(0x348964,0x348a7c),(0x348a0c,0x348a7c),(0x348a7c,0x348bcc),
            (0x348be8,0x348a8c),(0x38cff0,0x38c650),(0x3a9580,0x3a9708)}
    for data in (five,six):
        assert set(direct(data))==edges
        assert data_references(data,REGIONS)==[('literal',0x50b66c,0x348bb4)]
        jumps,refs,slots,loops=graph(data)
        assert not loops
        assert refs[0x2e1f78]==[0x3e92dc] and refs[0x3b5400]==[0x3b533c]
        assert refs[0x2f3db8]==[0x38ea94]
        changed={a for a in labels if w(data,a)!=w(original,a)}
        assert not any(refs[a] for a in changed&slots.keys())
        assert len(changed&jumps.keys())==(40 if data is five else 41)
        assert sum(a in slots and a-4 not in changed for a in changed)==60
        assert all(START<=a<ph[4]+START-3 and a%4==0 for a in changed)
        for a in changed&jumps.keys():
            assert a not in slots and a+4 not in jumps
            assert jumps[a][0]==-1 or START<=jumps[a][0]<END
        for a in changed:
            if a>=END:
                if a>=0x51a000:
                    x,=struct.unpack_from('<f',data,a-D)
                    assert math.isfinite(x) and 0<x<16
                else:
                    assert a in (0x49e3d4,0x49e3e0,0x49e3f0,0x49e3f4,0x49e3fc,0x49e408,0x49e418,0x49e41c)
                continue
            x=w(data,a)
            o,s,t,d,k,f=parts(x)
            assert opname(x) not in ('break','syscall','other','special','mmi','cop1')
            if o in MEM:
                _,size=MEM[o]
                assert signed(x)%size==0
                if s==28:
                    assert START<=GP+signed(x)<=START+ph[5]-size
                elif s==29:
                    assert signed(x) in (0,0x10,0xfc,0x100,0x1ac)
                else:
                    assert (a,s,signed(x)) in ((0x3e92e8,2,8),(0x38c654,21,4))
    rows=screen(original,six,labels)
    assert all(not row['limits'] for row in rows)
    assert {int(r['pc'],16) for r in rows if r['address_use']}=={
        0x2da1a8,0x2da2c0,0x2dca98,0x2dcb2c,0x2dccbc,0x2ddc44,0x2fe060,0x303934,0x348bc8,0x348bec}
    assert [(r['pc'],r['indirect']) for r in rows if r['indirect']]==[('3a9718','3a9720')]
    assert sum(bool(r['memory']) for r in rows)==32
    divisors=[int(row['pc'],16) for row in rows if row['divisor']]
    assert len(divisors)==27
    for a in divisors:
        x=w(six,a)
        assert parts(x)[:2]==(9,0) and abs(signed(x))>=2
    for row in rows:
        a=int(row['pc'],16)
        row['also_in_rc5']='yes' if a not in ORDER else ''
    print('Direct entries',len(edges),'indirect literal entries 1, changed divisor producers',len(divisors))
    print('Attribution',dict(sorted(Counter(labels.values()).items())))
    return rows
