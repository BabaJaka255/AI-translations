"""Cross-check the two retail executables, the timing ledger and the final image."""
import csv
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import b7_pal60_disc as disc


def boot(path, name=disc.base.BOOT):
    with disc.base.Iso(path) as source:
        return source.read_file(name)


def check(europe, japan, result):
    original, reference = boot(europe), boot(japan, '/SLPM_650.08')
    disc.timing.verify_reference(reference)
    disc.phase.verify_reference(reference)
    disc.base.feedback.verify_reference(reference)
    with disc.base.Iso(japan) as jp, disc.base.Iso(result) as out:
        assert out.read_file(disc.CONFIG) == disc.NTSC_CONFIG
        assert out.read(0, disc.STARTUP_BYTES) == jp.read(0, disc.STARTUP_BYTES)
    output = boot(result)
    assert output == disc.boot_image(original)
    assert output[0x3b3e4c-0x1ff000:0x3b3e54-0x1ff000] == struct.pack('<II', 0x100000c7, 0x240503e9)

    def immediate(buf, addr):
        return struct.unpack_from('<H', buf, addr-0x1ff000)[0]

    with (ROOT/'gameplay.csv').open() as f:
        rows = list(csv.reader(f))[1:]
    entries = {int(row[1],16):row for row in rows}
    assert len(entries) == len(rows) == len(disc.timing.TIMERS)
    for addr, jp, old, new in disc.timing.TIMERS:
        row = entries[addr]
        assert int(row[2],16) == jp
        for text, buf in zip(row[3:], (original,output)):
            value = immediate(buf,addr)
            if old >> 26 == 15:
                assert struct.unpack('<f', struct.pack('<I',value<<16))[0] == float(text)
            else:
                assert value == int(text) & 65535
    with (ROOT/'extra-timing.csv').open() as f:
        extras = list(csv.DictReader(f))
    assert len(extras) == 16
    assert {int(r['EU VA'],16) for r in extras} == {
        item[0] for item in (*disc.phase.PARTICLES,*disc.phase.OPERANDS)}
    for row in extras:
        addr = int(row['EU VA'],16)
        for key, buf in [('stock',original),('patched',output)]:
            if row['unit']=='immediate':
                assert immediate(buf,addr)==int(row[key])
            else:
                assert row['unit']=='float'
                value = struct.pack('<f',float(row[key]))
                assert buf[addr-0x1ff000:addr-0x1ff000+4] == value
                if key=='patched':
                    jp = int(row['JP VA'],16)-0x1ff000
                    assert reference[jp:jp+4] == value
    print(len(extras),'additional timer operands and particle coefficients passed')
    with (ROOT/'tests'/'candidates.csv').open() as f:
        candidates = list(csv.DictReader(f))
    for r in candidates:
        addr = int(r['eu_address'],16)
        assert immediate(original,addr) == int(r['eu'])
        assert immediate(reference,int(r['jp_address'],16)) == int(r['jp'])
        assert immediate(output,addr) == int(r['output'])
    print('Normal boot,',len(rows),'paired changes and',len(candidates),'candidates passed')


if __name__ == '__main__':
    check(*sys.argv[1:])
