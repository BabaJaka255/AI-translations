"""Compare the experimental bridge image to the reflection build and PAL disc."""
import argparse
import hashlib
import unittest

from b7_bridge import Iso, MOVIES, br, install, repack, unpack


def verify(source,europe,output):
    check = unittest.TestCase()
    with Iso(source) as jp, Iso(europe) as pal, Iso(output) as dst:
        paths = ['/MOVIE/G1/'+name+'.PSS' for name in MOVIES]
        exe = '/SLPM_650.08'
        code = dst.read_file(exe)
        base = jp.read_file(exe)
        check.assertEqual(code,install(base,pal.read_file('/SLES_501.09')))
        check.assertEqual(hashlib.sha256(code).hexdigest(),
                          '7291b9ec2a9c1a9a883e982c4328a50e2571106124e2f5bb90813177fd2c6eb9')
        check.assertEqual(base[0x20006c-0x1ff000:0x20007c-0x1ff000],
                          code[0x20006c-0x1ff000:0x20007c-0x1ff000])
        check.assertEqual(base[0x2f7200:],code[0x2f7200:])
        regions = []
        for path in paths+[exe]:
            a,b = jp.find(path),dst.find(path)
            check.assertEqual((a.lba,a.size),(b.lba,b.size))
            regions.append((a.lba*2048,a.size))
        for path in paths:
            src,ref,out = (iso.read_file(path) for iso in (jp,pal,dst))
            stage = path[-6:-4]
            check.assertEqual(out,repack(src,ref,stage))
            check.assertEqual(br.remux(src,b''),br.remux(out,b''))
            old,remote,new = (unpack(br.extract(d)) for d in (src,ref,out))
            parts = {'HAHEN','HASIGETA','HASIGETB','HASIITA','KOWARETA','RANKAN'}
            if stage=='1D':
                parts.add('6D')
            added = {'STAGE1D_'+s+'.rh0' for s in parts}
            edits = {'config.txt','STAGE1D_4G.rh0','STAGE1D_5G.rh0','stage'+stage.lower()+'.grp'}
            check.assertEqual(set(new)-set(old),added)
            check.assertEqual(set(old)-set(new),set())
            check.assertEqual({n for n in old if old[n]!=new[n]},edits)
            for n in edits|added:
                check.assertEqual(new[n],remote[n])
    # Compare every byte outside the two PSS streams and the executable.
    with open(source,'rb') as a,open(output,'rb') as b:
        for start,length in sorted(regions):
            while a.tell()<start:
                n = min(8<<20,start-a.tell())
                x,y = a.read(n),b.read(n)
                check.assertEqual(len(x),n)
                check.assertEqual(x,y)
            a.seek(length,1)
            b.seek(length,1)
        check.assertEqual(a.read(),b.read())
    print('Bridge verification passed')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('reflections','europe_iso','output'):
        parser.add_argument(arg)
    args = parser.parse_args()
    verify(args.reflections,args.europe_iso,args.output)
