import struct,capstone,sys
r=open('rom/original.z64','rb').read()
md=capstone.Cs(capstone.CS_ARCH_MIPS,capstone.CS_MODE_MIPS64+capstone.CS_MODE_BIG_ENDIAN)
a=int(sys.argv[1],16);n=int(sys.argv[2],16)
off=a-0x80000000+0xc00
for i in md.disasm(r[off:off+n],a): print('%08x  %s %s'%(i.address,i.mnemonic,i.op_str))
