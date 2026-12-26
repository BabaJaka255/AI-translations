"""Recheck the RC6 measurements, optionally repeating the disc-dependent tests."""
import argparse
from ee import ROOT, get, sha, w, set_word, sys
import evidence
import readback
import access
import inventory
import arguments
import guards
import paths
import streams
import subtitles

sys.path.insert(0, str(ROOT))
import patch


def match(name,calculated):
    saved=evidence.rows(name)
    expected=[{k:str(v) for k,v in r.items()} for r in calculated]
    assert len(expected)==len(saved), (name,len(expected),len(saved))
    for i,(a,b) in enumerate(zip(expected,saved),2):
        assert a==b,(name,i,a,b)
    print(name+'.csv matched',len(saved),'rows',flush=True)


def before(six):
    """Undo only the three-word permutation. Validate against the known RC5 ELF."""
    assert sha(six)==inventory.SIX_ELF
    five=bytearray(six)
    a,b,c=inventory.ORDER
    for old,new in ((a,c),(b,a),(c,b)):
        set_word(five,old,w(six,new))
    assert sha(five)==inventory.FIVE_ELF
    return bytes(five)


def confirm_iso_pair(old,new):
    """Stream both images in parallel and allow only the 12-byte permutation."""
    import hashlib
    offset=0x1dcecc
    dig=hashlib.sha256()
    current=hashlib.sha256()
    n=0
    with old.open('rb') as f, new.open('rb') as g:
        while True:
            a=f.read(4<<20)
            b=g.read(4<<20)
            if not a and not b: break
            dig.update(a)
            current.update(b)
            if n<=offset<n+len(a):
                i=offset-n
                assert sum(x!=y for x,y in zip(a,b))==12
                a=a[:i]+a[i+4:i+12]+a[i:i+4]+a[i+12:]
            assert a==b,n
            n+=len(a)
    assert n==4656926720 and dig.hexdigest()==patch.RC5_SHA256
    assert current.hexdigest()=='2686a5990bf08f21fe4f4ff0f67e0c2d1f52e1a164298cb4eaa298a55894b4b0'
    print('RC5 and RC6 differ only at 12 bytes starting at',hex(offset))


def code_audit(original,five,six):
    readback.dispatch(six)
    access.decode(six)
    access.owner_code(original,six)
    match('words',inventory.audit(original,five,six))
    calls=arguments.inspect(six)
    assert len(calls)==107 and len({r['site'] for r in calls})==69
    assert len({r['callee']for r in calls})==39
    assert all(not r['limits'] and not r['indirect'] for r in calls)
    assert {r['site']for r in calls if r['addresses']}=={
        '20a10c','2da324','2da34c','2da374','2da3a0','35b938','35b950','35b968','35b980'}
    assert {r['site']for r in calls if r['divisors']}=={'38cccc'}
    match('calls',calls)
    conditions=guards.compare_inputs(six)
    assert len(conditions)==116 and sum(bool(r['addresses'])for r in conditions)==23
    match('guards',conditions)
    stats,faults=paths.run(five,six)
    assert len(stats)==22 and sum(stats.values())==142004 and len(faults)==24


def main():
    if not __debug__:
        raise SystemExit('Use normal Python without -O or -OO')
    from pathlib import Path
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('europe',type=Path,nargs='?',help='original European ISO')
    ap.add_argument('rc6',type=Path,nargs='?',help='tested RC6 ISO')
    ap.add_argument('--rc5',type=Path,help='also compare the complete RC5 and RC6 discs')
    ap.add_argument('--code-only',action='store_true',help='skip stream and caption execution')
    opt=ap.parse_args()
    if bool(opt.europe)!=bool(opt.rc6) or (opt.rc5 or opt.code_only) and not opt.europe:
        ap.error('Supply both Europe and RC6 to run the disc checks')
    evidence.run()
    readback.run()
    access.run()
    if opt.europe is not None:
        if opt.rc5:
            confirm_iso_pair(opt.rc5,opt.rc6)
        else:
            patch.verify(opt.rc6)
        six=get(opt.rc6)
        five=get(opt.rc5) if opt.rc5 else before(six)
        assert five==before(six)
        code_audit(get(opt.europe),five,six)
        if not opt.code_only:
            match('streams',streams.run(opt.rc6))
            match('captions',subtitles.run(opt.rc6))
    print('All selected hardware audit checks passed')


if __name__=='__main__':
    main()
