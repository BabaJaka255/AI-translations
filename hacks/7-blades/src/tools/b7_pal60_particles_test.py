"""Validate effect-local 25 Hz updates, links, trampoline bounds and guards."""
import struct
import sys
from b7_pal60 import Iso, BOOT
import b7_pal60_disc as disc
import b7_pal60_particles as particles


def test(original):
    game = disc.boot_image(original)

    def word(va):
        return struct.unpack_from('<I',game,va-particles.BASE)[0]

    def target(pc):
        return (word(pc)&0x3ffffff)*4

    assert word(0x2e19c8)>>26==3 and target(0x2e19c8)==particles.START
    assert word(0x2e1f08)>>26==2 and target(0x2e1f08)==particles.START+52
    assert word(0x2e1f0c)==0x8fa400fc and word(0x2e20c0)==0x8fa201ac
    assert word(0x2e1f7c)==0x27bdff50
    assert word(0x2e19cc)==0xafa000e4
    assert word(0x3e92fc)==0
    assert [target(va) for va in (0x3e92dc,0x3e92ec,0x3e92f4)] == [0x2e1f78,0x2e1f10,0x2e1f34]
    assert [word(va) for va in (0x3e92e4,0x3e92e8,0x3e92f0)] == [
        0x10800003,0xc4410008,0x3c014296]
    assert word(0x3e92b0)==0x2c450384 and word(0x3e92b4)==0x14a00009
    assert word(0x3e92c0)==0x00a6001b and word(0x3e92d4)==0x0006200a
    bias = word(0x3e92b8)&65535
    period = word(0x3e92bc)&65535
    offset = word(0x3e92d0)&65535
    previous = 900
    for n in range(901,36901):
        q,r = divmod(n+bias,period)
        age = n-q+offset
        assert abs(6*(age-900)-(n-900)*5)<=3
        assert age-previous==int(r!=0)
        if n%30==0:
            assert age==900+((n-900)//30)*25
        previous = age
    for va in (0x2e19c8,0x2e1f08,0x2e20c0,particles.START,particles.END-1):
        bad = bytearray(original)
        bad[va-particles.BASE] ^= 1
        before = bytes(bad)
        try:
            particles.apply(bad)
        except ValueError:
            assert bad==before
        else:
            raise AssertionError(hex(va))


if __name__=='__main__':
    with Iso(sys.argv[1]) as iso:
        test(iso.read_file(BOOT))
    print('1C particle timing, branch destinations and guards passed')
