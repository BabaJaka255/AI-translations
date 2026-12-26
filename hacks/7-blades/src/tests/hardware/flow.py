"""Instruction and register-use audit of the actual retail, RC5 and RC6 ELFs.

This is a conservative screen of local integer uses. It does not infer arbitrary
memory aliases or the semantics of vector microprograms and called functions.
"""
from collections import Counter,defaultdict,deque
from functools import lru_cache
from ee import *


@lru_cache(None)
def uses(x):
    """Return defined registers, input registers and conditional definition flag."""
    o,s,t,d,a,f = parts(x)
    if x == 0:
        return (),(),False
    if o in MEM:
        name,_ = MEM[o]
        if name[0] == 's':
            return (),(s,t) if o not in (57,62) else (s,),False
        if o in (49,54):
            return (),(s,),False
        return (t,),(s,t) if o in (26,27,34,38) else (s,),False
    if o == 0:
        if f in (0,2,3,56,58,59,60,62,63):
            return (d,),(t,),False
        if f in (10,11):
            return (d,),(s,),True
        if f in (16,18):
            return (d,), (33 if f==16 else 32,),False
        if f in (17,19):
            return (33 if f==17 else 32,), (s,),False
        if f in (24,25,26,27):
            return ((d,32,33) if f<26 else (32,33)),(s,t),False
        if f in (8,9):
            return ((d,) if f==9 else ()),(s,),False
        if f in (12,13,15):
            return (),(),False
        return (d,),(s,t),False
    if o == 28:
        return (d,), (s,t),False
    if o == 15:
        return (t,),(),False
    if o in (8,9,10,11,12,13,14,24,25):
        return (t,), (s,), False
    if o in (16,17,18):
        if s in (0,1,2):
            return (t,),(),False
        if s in (4,5,6):
            return (),(t,),False
    return (),(),False


def graph(image):
    jumps = {}
    xrefs = defaultdict(list)
    delayed = {}
    loops = set()
    for pc,(x,) in enumerate(struct.iter_unpack('<I', image[START-D:END-D]),START//4):
        pc *= 4
        flow = link(pc,x)
        if flow:
            jumps[pc] = flow
            delayed[pc+4] = pc
            if flow[0] != -1:
                xrefs[flow[0]].append(pc)
    for pc,(dest,op,likely,always,ra) in jumps.items():
        if always or not pc-16<=dest<=pc or w(image,pc+4)==0:
            continue
        if not any(a in jumps for a in range(dest,pc,4)):
            loops.add((dest,pc))
    return jumps,xrefs,delayed,loops


def downstream(img, graph_data, origin, *, seed=None):
    """Walk register definitions to integer address uses. Follow both branch arms.

    A likely branch annuls its slot on the untaken edge. Calls record argument
    escape, kill caller-saved values and resume at the link address. Memory and
    floating-point uses terminate that path unless the input register survives.
    """
    jumps,_,delayed,_ = graph_data
    agenda = deque()
    seen = set()
    hits = set()
    def use(pc,r):
        x = w(img,pc)
        o,s,t,d,_,f = parts(x)
        dst,src,conditional = uses(x)
        if o in MEM and s==r:
            hits.add(('base',pc))
        if o in MEM and MEM[o][0].startswith('s') and r==t and o not in (57,62):
            hits.add(('store',pc))
        if o==0 and f in (8,9) and s==r:
            hits.add(('indirect',pc))
        if o==0 and f in (26,27) and t==r:
            hits.add(('divisor',pc))
        if o==17 and s==4 and t==r:
            hits.add(('float',pc))
        if pc in jumps and o in (1,4,5,6,7,20,21,22,23) and (s==r or (o in (4,5,20,21) and t==r)):
            hits.add(('branch',pc))
        nxt = {r} if r not in dst or conditional else set()
        if r in src and (o not in MEM or o in (26,27,34,38) and r==t):
            nxt.update(d for d in dst if d)
        return nxt

    def edge(pc,r,slot_done=False):
        dest,_,likely,always,ra = jumps[pc]
        if ra==r and not slot_done:
            return
        if not always and (not likely or not slot_done):
            # Ordinary untaken branches still execute their delay instruction.
            for nr in ({r} if likely or slot_done else use(pc+4,r)):
                agenda.append((pc+8,nr))
        for nr in ({r} if slot_done else use(pc+4,r)):
            if ra:
                if 4<=nr<=11:
                    hits.add(('argument',pc))
                    hits.add(('arg_'+regs[nr],pc))
                if 16<=nr<=23 or nr in (28,29,30):
                    agenda.append((pc+8,nr))
            elif dest!=-1:
                agenda.append((dest,nr))
            elif nr in (2,3):
                hits.add(('return',pc))
    if seed is None:
        x=w(img,origin)
        for r in uses(x)[0]:
            if not r:
                continue
            if origin in delayed:
                edge(origin-4,r,True)
            else:
                agenda.append((origin+4,r))
    elif origin in delayed:
        # Include both successors of the branch whose delay slot is under test.
        edge(delayed[origin],seed)
    else:
        agenda.append((origin,seed))
    while agenda:
        pc,r=agenda.popleft()
        if (pc,r) in seen:
            continue
        if not START<=pc<END or len(seen)>80000:
            hits.add(('limit',pc))
            continue
        seen.add((pc,r))
        if pc in jumps:
            use(pc,r)
            edge(pc,r)
        else:
            for nr in use(pc,r):
                agenda.append((pc+4,nr))
    return hits


def data_references(img, regions):
    hits = set()
    inside = {a for start,end in regions for a in range(start,end,4)}
    upper = {}
    for a in range(END,0x51d5d4,4):
        x = w(img,a)
        if x in inside:
            hits.add(('literal',a,x))
    for a in range(START, END, 4):
        x=w(img,a)
        if x>>26 != 15:
            continue
        high=x<<16 & 0xffffffff
        r=x>>16 & 31
        if not 0x200000<=high<=0x3f0000 or not r:
            continue
        for b in range(a+4,min(END,a+52),4):
            y=w(img,b)
            if (y>>21)&31==r and y>>26 in (9,13,25):
                ptr=(high+(y&65535 if y>>26==13 else signed(y)))&0xffffffff
                if ptr in inside:
                    hits.add(('formed',b,ptr))
            if r in uses(y)[0]:
                break
    return sorted(hits)


def screen(original, image, labels):
    graph_new=graph(image)
    j,xrefs,slots,loops=graph_new
    orig_j,_,orig_slots,old_loops=graph(original)
    changes=set(labels)
    print('Direct jumps and branches including calls and register returns',len(j))
    print('Changed words',len(changes), 'code',sum(a<END for a in changes),'data',sum(a>=END for a in changes))
    print('New short loop candidates',sorted(loops-old_loops))
    print('Touched short loops',[(hex(a),hex(b))for a,b in sorted(loops) if any(v in changes for v in range(a,b+8,4))])
    print('Changed/removed control instructions',len(changes&j.keys()),len(changes&orig_j.keys()-j.keys()))
    for a in changes & j.keys():
        assert a not in slots and a+4 not in j, hex(a)
        assert j[a][0]==-1 or START<=j[a][0]<END, hex(a)
    rows=[]
    for a in sorted(changes):
        x,y=w(image,a),w(original,a)
        text=a<END
        dest=j[a][0] if a in j else None
        hits = downstream(image,graph_new,a) if text else set()
        mem = x>>26 in MEM and text
        def addresses(key):
            return ' '.join(f'{x:06x}' for tag,x in sorted(hits) if tag==key)
        row=dict(pc=f'{a:06x}',group=labels[a],old=opname(y) if text else 'literal',new=opname(x) if text else 'literal',
                 word_change=f'{x^y:08x}',slot='yes' if a in slots else '',target='register' if dest==-1 else f'{dest:06x}' if dest else '',
                 incoming=' '.join(f'{b:06x}' for b in xrefs[a]),
                 memory=regs[x>>21&31]+f'{signed(x):+#x}' if mem else '',
                 address_use=addresses('base'),indirect=addresses('indirect'),divisor=addresses('divisor'),
                 stores=addresses('store'),integer_arguments=addresses('argument'),limits=addresses('limit'))
        rows.append(row)
    return rows
