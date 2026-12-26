"""Follow integer register arguments beyond call instructions into direct callees."""
from flow import *


def inspect(code):
    g=graph(code)
    j=g[0]
    chosen={}
    for item in csv.DictReader((HERE/'words.csv').open(encoding='utf-8-sig')):
        if not item['integer_arguments']:
            continue
        src=int(item['pc'],16)
        for tag,pc in downstream(code,g,src):
            if tag.startswith('arg_'):
                key=(pc,j[pc][0],regs.index(tag[4:]))
                chosen.setdefault(key,[]).append(src)

    @lru_cache(None)
    def follow(func,r):
        return sorted(downstream(code,g,func,seed=r))
    out=[]
    for (pc,func,r),sources in sorted(chosen.items()):
        seen=set()
        agenda=[(func,r)]
        hits=set()
        while agenda:
            start,number=agenda.pop()
            if (start,number) in seen:
                continue
            seen.add((start,number))
            if start==-1:
                hits.add(('unknown',start))
                continue
            for kind,at in follow(start,number):
                if kind.startswith('arg_'):
                    sub=j[at][0]
                    agenda.append((sub,regs.index(kind[4:])))
                    if sub<0:
                        hits.add(('indirect_call',at))
                else:
                    hits.add((kind,at))
        def getkey(kinds):
            return ' '.join(f'{a:06x}' for a in sorted(set(x for k,x in hits if k in kinds)))
        out.append(dict(site=f'{pc:06x}',callee=f'{func:06x}',register=regs[r],
                        producers=' '.join(f'{a:06x}' for a in sorted(sources)),
                        entries=len(seen),addresses=getkey(['base']),indirect=getkey(['indirect']),
                        divisors=getkey(['divisor']),arguments=getkey(['argument']),
                        returns=getkey(['return']),stores=getkey(['store']),limits=getkey(['limit','unknown','indirect_call'])))
    return out

if __name__=='__main__':
    rows=inspect(get(sys.argv[1]))
    print(len(rows),len(set(r['site'] for r in rows)),len(set(r['callee']for r in rows)))
    for r in rows:
        if r['addresses'] or r['divisors'] or r['limits']or r['indirect']:
            print(r['site'],r['callee'],r['register'],r['producers'][:32],'base',r['addresses'][:100],'div',r['divisors'][:16],r['indirect'],r['limits'][:32])
    if len(sys.argv)>2:
        export(sys.argv[2],rows)
