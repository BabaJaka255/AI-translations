"""Read the submitted discs directly. Decode EE branches independently of the patch builder."""
from pathlib import Path
import csv
import hashlib
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in (HERE, *HERE.parents) if (p/'7-Blades-60Hz-RC6/tools').exists()
            or (p/'tools/b7_pal60_disc.py').is_file())
if not (ROOT/'tools/b7_pal60_disc.py').is_file():
    ROOT = ROOT/'7-Blades-60Hz-RC6'
sys.path.insert(0, str(ROOT/'toolkit'))
sys.path.insert(0, str(ROOT/'tools'))
from rhtk.ps2 import Iso

D = 0x1ff000
GP = 0x520b70
START, TEXT_END, END = 0x200000, 0x3e92ac, 0x3e9300
PAL = '/SLES_501.09'
NTSC = '/SLPM_650.08'
regs = 'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra lo hi'.split()


def get(path, name=PAL):
    with Iso(str(path)) as iso:
        return iso.read_file(name)


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def w(data, pc):
    return struct.unpack_from('<I', data, pc-D)[0]


def set_word(buf, pc, value):
    struct.pack_into('<I', buf, pc-D, value)


def signed(x, bits=16):
    return (x & ((1 << bits)-1)) - ((x >> (bits-1) & 1) << bits)


def parts(x):
    return x >> 26, (x >> 21) & 31, (x >> 16) & 31, (x >> 11) & 31, (x >> 6) & 31, x & 63


def link(pc, word):
    """Destination, instruction, annul-on-not-taken, unconditional, link register."""
    op, s, t, d, _, f = parts(word)
    dest = pc + 4 + signed(word)*4
    if op in (2, 3):
        return ((pc+4) & 0xf0000000) | ((word & 0x3ffffff) << 2), ('j','jal')[op-2], False, True, 31 if op == 3 else 0
    if op == 0 and f in (8, 9):
        return -1, ('jr','jalr')[f-8], False, True, d if f == 9 else 0
    if op in (4, 5, 6, 7, 20, 21, 22, 23):
        return dest, ('beq','bne','blez','bgtz')[op & 3] + ('l' if op>=20 else ''), op>=20, op==4 and s==t, 0
    if op == 1 and t in (0,1,2,3,16,17,18,19):
        return dest, ('bltz' if t&1==0 else 'bgez')+('al' if t&16 else '')+('l' if t&2 else ''),bool(t&2),False,31 if t&16 else 0
    if op in (16, 17, 18) and s == 8:
        return dest, 'bc'+str(op-16)+('t' if t&1 else 'f')+('l' if t&2 else ''),bool(t&2),False,0
    return None


MEM = {
    26:('ldl',1), 27:('ldr',1), 30:('lq',16),31:('sq',16),
    32:('lb',1),33:('lh',2),34:('lwl',1),35:('lw',4),
    36:('lbu',1),37:('lhu',2),38:('lwr',1),39:('lwu',4),
    40:('sb',1),41:('sh',2),42:('swl',1),43:('sw',4),
    44:('sdl',1),45:('sdr',1),46:('swr',1),49:('lwc1',4),
    54:('lqc2',16),55:('ld',8),57:('swc1',4),62:('sqc2',16),63:('sd',8)
}


def opname(x):
    if x == 0:
        return 'nop'
    j = link(0, x)
    if j:
        return j[1]
    op,s,t,d,a,f = parts(x)
    if op in MEM:
        return MEM[op][0]
    if op == 0:
        return {0:'sll',2:'srl',3:'sra',4:'sllv',6:'srlv',7:'srav',10:'movz',11:'movn',12:'syscall',13:'break',15:'sync',
                16:'mfhi',17:'mthi',18:'mflo',19:'mtlo',24:'mult',25:'multu',26:'div',27:'divu',32:'add',33:'addu',34:'sub',35:'subu',
                36:'and',37:'or',38:'xor',39:'nor',42:'slt',43:'sltu',45:'daddu',47:'dsubu',56:'dsll',58:'dsrl',59:'dsra',
                60:'dsll32',62:'dsrl32',63:'dsra32'}.get(f,'special')
    if op == 17:
        return {0:'mfc1',2:'cfc1',4:'mtc1',6:'ctc1',16:'c.le.s' if f==54 else 'float'}.get(s,'cop1')
    if op == 16 and s == 0:
        return 'mfc0'
    return {8:'addi',9:'addiu',10:'slti',11:'sltiu',12:'andi',13:'ori',14:'xori',15:'lui',24:'daddi',25:'daddiu',28:'mmi'}.get(op,'other')


def export(path, rows):
    rows = list(rows)
    with Path(path).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def stages(original):
    """Attribute each changed word to a builder stage, rejecting overlapping writes."""
    import b7_pal60_disc as pack
    labels = {}
    target = bytearray(original)

    def record(label, before, after):
        for i, (x,y) in enumerate(zip(memoryview(before).cast('I'),memoryview(after).cast('I'))):
            if x == y:
                continue
            address = D+i*4
            assert address not in labels, (hex(address), labels.get(address), label)
            labels[address] = label

    assert len(original)%4 == 0 and sys.byteorder == 'little'
    target = pack.base.executable(original, stage=None)
    record('base',original,target)
    for addr,_,_ in pack.base.feedback.EDITS:
        assert labels[addr] == 'base'
        labels[addr]='feedback'
    for label,mod in [('timing',pack.timing), ('bridge',pack.bridge), ('2Q',pack.yuri), ('2A',pack.goku),
                      ('2U',pack.sky), ('2V',pack.cues), ('doors',pack.doors), ('captions',pack.packets),
                      ('3B',pack.rumble), ('projection',pack.projection), ('clock_and_effects',pack.phase),
                      ('particles',pack.particles)]:
        prior = bytes(target)
        if mod is pack.timing:
            mod.apply(target, original)
        else:
            mod.apply(target)
        record(label,prior,target)
    final = pack.boot_image(original)
    record('M1',target,final)
    assert all((0x38c650<=a<0x38c694 or a in (0x38cfcc,0x38cff0)) for a,b in labels.items() if b=='M1')
    return labels,final
