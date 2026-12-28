import paths as P
import sys,struct
sys.path.insert(0,P.BUILD)
from asm import assemble
orig=P.check_rom()
rom=bytearray(orig)
rom+=b'\xFF'*(0x200000-len(rom))
import text_rules as rules
import user_edits as u

EN, Z, FD = u.EN_USER, u.Z_USER, u.FD_USER
sources = rules.sources(orig)
script, locations, descriptions, fish_records = sources
rules.validate(sources, EN, Z, FD, u.FISHERY_SHORT_USER, u.MAP_SHORT_USER)
def w(off,data): rom[off:off+len(data)]=data
# --- font (bank $30 @ $A000), 95 glyphs ASCII 0x20.. ---
from PIL import PcfFontFile
pcf=PcfFontFile.PcfFontFile(open(P.font('koi8x16.pcf'),'rb'))
FONT=0x180000+0x2000
for g in range(95):
    im=pcf.glyph[0x20+g][3].convert('1'); assert im.size==(8,16)
    px=im.load(); base=FONT+(g>>3)*0x100+(g&7)*0x10
    for y in range(16):
        b=0
        for x in range(8):
            if px[x,y]: b|=0x80>>x
        # rows 0-7 -> +0..7 (TL), rows 8-15 -> +0x80..0x87 (BL); right halves zero
        rom[base+(y if y<8 else 0x80+y-8)]=b
        # right halves already 0 (+8..15, +0x88..0x8F) but ensure
    for y in range(8): rom[base+8+y]=0; rom[base+0x88+y]=0
# --- strings ---
def encode(text, marker=True):
    text=rules.TOKEN.sub(lambda m: chr(int(m[1],16)), text)
    return (b'\xdf' if marker else b'') + text.replace('\n','\xcc').encode('latin-1') + b'\0'

entries={}
for i, text in EN.items():
    value=encode(rules.dialogue(i, text), marker=i not in rules.PLAYERS)
    if i in rules.POSTCARD:
        # $81:DEDC..E00E copy exactly 160 bytes. Never copy the following
        # string into a saved postcard, or read across a LoROM bank edge.
        value=value.ljust(160, b'\0')
    entries[int(script[i]['rom'],16)-0x20000]=value
for addr, (group, name) in locations.items():
    entries[addr-0x20000]=encode(Z[name])
for i, addr in enumerate(descriptions):
    entries[addr-0x20000]=encode(rules.wrap_note(FD[i]))
assert len(entries)==1003
# lay out strings in banks $31,$32
bank=0x31; pos=0; table=[]
def baseoff(b): return (b-0x30)*0x8000+0x180000
for old in sorted(entries):
    e=entries[old]
    if pos+len(e)>0x8000: bank+=1; pos=0
    assert bank<=0x32 and len(e)<=0x8000
    w(baseoff(bank)+pos,e); table.append((old,0x8000+pos,bank)); pos+=len(e)
print('banks used up to',hex(bank),'pos',hex(pos),'zone strings',len(locations))
# index + table in bank $30: index @8000 (256B), entries @8200 (6 bytes each, sorted, FFFF terminated)
table.sort()
idx=[0]*128
for h in range(128):
    k=0
    while k<len(table) and (table[k][0]>>8)<h+0x80: k+=1
    idx[h]=k*6
w(0x180000,b''.join(struct.pack('<H',x) for x in idx))
tb=b''.join(struct.pack('<HHH',o,n,b) for o,n,b in table)+struct.pack('<HHH',0xFFFF,0,0)
assert len(tb)<=0x2000-0x200
w(0x180200,tb)
# --- code ---
def lo(a,bank=2): return 0x8000*bank+(a&0x7FFF)
XL="""
xl: LDA $0C
    AND #$00FF
    CMP #$0005
    BNE out
    LDA $0A
    CMP #$8000
    BCC out
    XBA
    AND #$00FF
    SEC
    SBC #$0080
    ASL
    TAX
    LDA $308000,X
    TAX
lp: LDA $308200,X
    CMP $0A
    BEQ fnd
    BCS out
    INX
    INX
    INX
    INX
    INX
    INX
    BRA lp
fnd: LDA $308202,X
    STA $0A
    LDA $308204,X
    STA $0C
out: RTS
"""
def entry(name,loopaddr):
    return f"""
{name}: LDA $0A
    PHA
    LDA $0C
    PHA
    JSR xl
    LDY #$0000
    JSR ${loopaddr:04X}
    PLA
    STA $0C
    PLA
    STA $0A
    RTS
"""
def chk(name,ctl,jpnext,pre='',jpcall=0x8674):
    return f"""
{name}: CMP #$00CC
    BCS {name}ctl
    PHA
    LDA $0C
    AND #$0100
    BEQ {name}jp
    PLA
    CMP #$0020
    BCS {name}en
    JSR ${jpcall:04X}
    JMP ${jpnext:04X}
{name}en:
{pre}    SEC
    SBC #$0020
    STA $08
    AND #$0007
    ASL
    ASL
    ASL
    ASL
    STA $06
    LDA $08
    AND #$00F8
    ASL
    ASL
    ASL
    ASL
    ASL
    CLC
    ADC $06
    CLC
    ADC #$A000
    STA $06
    LDA #$0030
    STA $08
    JSR $8956
    DEC $10
    DEC $10
    JMP ${jpnext:04X}
{name}jp: PLA
    JSR ${jpcall:04X}
    JMP ${jpnext:04X}
{name}ctl: CMP #$00DF
    BNE {name}c2
    LDA $0C
    ORA #$0100
    STA $0C
    DEC $10
    DEC $10
    DEC $10
    DEC $10
    JMP ${jpnext:04X}
{name}c2: JMP ${ctl:04X}
"""
CP1="""
cp1: PHX
    LDA #$0005
    STA $0C
    JSR xl
    PLX
    RTL
cp3: STA $0A
    LDA #$0005
    STA $0C
    JSR xl
    LDX #$0000
    LDY #$0000
cp3l: LDA [$0A],Y
    STA $7F2B90,X
    INX
    INX
    INY
    INY
    CPY #$00A0
    BCC cp3l
    RTL
"""
cur=0xF882
GL={}
blocks={}
def place(src):
    global cur
    code,lab=assemble(src,cur,GL); w(lo(cur),code); r=dict(lab); GL.update({k:v for k,v in r.items() if k in('xl',)}); cur+=len(code); return r
L={}
L.update(place(XL))
L.update(place(entry('t1',0x8B50)))
L.update(place(entry('t3',0x8622)))
L.update(place(chk('t2',0x8B64,0x8B96)))
L.update(place(CP1))
L.update(place(chk('t4',0x8636,0x8668)))
L.update(place(entry('t5',0xD698)))
L.update(place(chk('t6',0xD6AC,0xD6F2,pre='    JSR $D707\n    LDA $12\n',jpcall=0xD71F)))
assert cur<0x10000,hex(cur)
print('trampolines end',hex(cur))
def hook(addr,old,newb):
    assert orig[lo(addr):lo(addr)+len(old)]==old,hex(addr)
    w(lo(addr),newb)
J=lambda a:bytes([0x4C,a&255,a>>8])
hook(0x8B4D,bytes([0xA0,0,0]),J(L['t1']))
hook(0x8B59,bytes([0xC9,0xCC,0,0xB0,6]),J(L['t2'])+b'\xEA\xEA')
hook(0x861F,bytes([0xA0,0,0]),J(L['t3']))
def hookb(bank,addr,old,newb):
    o=lo(addr,bank); assert orig[o:o+len(old)]==old,(hex(bank),hex(addr),orig[o:o+len(old)].hex()); w(o,newb)
def JSL(a): return bytes([0x22,a&255,a>>8,0x02])
hookb(1,0xB898,bytes([0xA9,5,0,0x85,0x0C]),JSL(L['cp1'])+b'\xEA')
hookb(3,0xAF45,bytes([0xA9,5,0,0x85,0x0C]),JSL(L['cp1'])+b'\xEA')
for a_ in (0x8823,0x8A21,0x8BB2,0x8BD3,0x8E54,0x90D0,0x928B,0x92A7,0xAEF7):
    hookb(3,a_,bytes([0xA9,5,0,0x85,0x0C]),JSL(L['cp1'])+b'\xEA')
for a_ in (0xDEDC,0xDF42,0xDFA8,0xE00E):
    hookb(1,a_,bytes([0xAA,0x8B,0xA0,0x90,0x2B,0xA9,0x9F,0,0x54,0x7F,0x05]),JSL(L['cp3'])+b'\xEA'*7)
hook(0xD695,bytes([0xA0,0,0]),J(L['t5']))
hook(0xD6A1,bytes([0xC9,0xCC,0,0xB0,6]),J(L['t6'])+b'\xEA\xEA')
hook(0x862B,bytes([0xC9,0xCC,0,0xB0,6]),J(L['t4'])+b'\xEA\xEA')
import labels, glyph_patch
bad=labels.apply(rom); assert not bad,bad
glyph_patch.apply(rom)
import ui_font, creel_hook, content_page
ui_font.apply(rom,orig)
content_page.apply(rom,orig)
assert cur<0xFD00
import name_entry
def kglyph(ch):
    im=pcf.glyph[ord(ch)][3].convert('1'); px=im.load()
    return [sum(0x80>>x for x in range(8) if px[x,y]) for y in range(16)]
name_entry.apply(rom,orig,kglyph,[u.EN_USER[i] for i in range(6,10)])
name_entry.secret_name(rom,orig)
import postcard, fishery, cs_names
postcard.apply(rom,orig,kglyph)
import postcard_regions
postcard_regions.apply(rom,orig,kglyph,EN)
fnames={a-0x20000: Z[locations[a][1]] for a in fish_records if a in locations}
ordered_names=[fnames.get(a-0x20000) for a in fish_records]
import note_headings
note_headings.apply(rom,orig,ordered_names)
creel_hook.apply(rom,orig,lo,L['xl'],fnames)
print('fishery short names',fishery.apply(rom,orig,fnames))
cs_names.apply(rom,orig)
import rankings
rankings.apply(rom,orig,EN)
import catch_window
catch_window.apply(rom,orig)
import map_labels, field_signs
map_labels.apply(rom,orig,L['xl'],fnames)
print('signs',field_signs.apply(rom,orig))
import title_logo, item_icons
item_icons.apply(rom,orig)
import gear_placeholders
gear_placeholders.apply(rom,orig)
title_logo.apply(rom,orig)
import note_stamp
note_stamp.apply(rom,orig)
# checksum
rom[0x7FDC:0x7FE0]=b'\xff\xff\0\0'  # checksum + complement contribute 510
assert len(rom)==0x200000
s=sum(rom)&0xFFFF
rom[0x7FDC:0x7FDE]=struct.pack('<H',s^0xFFFF); rom[0x7FDE:0x7FE0]=struct.pack('<H',s)
assert sum(rom) & 0xFFFF == s
OUT=P.out('knt2_en.sfc')
open(OUT,'wb').write(rom)
# IPS
from make_ips import ips
p=ips(orig,bytes(rom)); open(P.out('knt2_en.ips'),'wb').write(p)
print('ok strings',len(table),'ips',len(p))
