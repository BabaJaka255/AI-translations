"""Optional clock test using pip install unicorn. Run from src with test ISO."""
import sys
sys.path.insert(0,'toolkit')
from rhtk import ps2
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
with ps2.Iso(sys.argv[1]) as iso:
    elf=iso.read_file('SLPM_623.22')
for start,end in [(0x4168,0x418c),(0xc880,0xc8a4),(0x4cabc,0x4cadc)]:
    u=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32|UC_MODE_LITTLE_ENDIAN)
    u.mem_map(0x10000,0x500000)
    code=0x10f000+start
    u.mem_write(code,elf[start:end])
    for h in range(24):
        src=0x30000
        dst=0x41f158
        u.reg_write(UC_MIPS_REG_S1,src)
        u.reg_write(UC_MIPS_REG_S5,dst)
        u.reg_write(UC_MIPS_REG_S0,src if start==0x4cabc else dst)
        u.mem_write(src,bytes([0,0,37,h,0,h,37]))
        u.mem_write(dst,bytes([255])*8)
        u.emu_start(code,0x10f000+end)
        hour=u.reg_read(UC_MIPS_REG_A1) if start==0x4168 else int.from_bytes(u.mem_read(dst,4),'little')
        assert hour==(h%12 or 12),(start,h,hour)
        if start==0x4168:assert u.mem_read(dst+4,4)==bytes([37,0,0,0])
        if start==0xc880:assert u.reg_read(UC_MIPS_REG_V0)==37
    print(hex(start),'24 hours passed')
