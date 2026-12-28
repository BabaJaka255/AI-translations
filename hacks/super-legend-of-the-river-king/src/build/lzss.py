"""Kawa no Nushi Tsuri 2 graphics compression (LZSS, 4K window, decoder at $00:E5C2)."""
def lo(bank,addr): return (bank&0x7F)*0x8000+(addr&0x7FFF)
def decompress(rom,off):
    n=rom[off]|rom[off+1]<<8; p=off+2; out=bytearray()
    flags=0;bits=0
    while len(out)<n:
        if bits==0: flags=rom[p];p+=1;bits=8
        bits-=1
        if flags&1:
            out.append(rom[p]);p+=1
        else:
            b0,b1=rom[p],rom[p+1];p+=2
            ln=(b1&0xF)+3; pos=b0|((b1>>4)<<8)
            y=len(out); d=(y-pos)&0xFFF; s=y-d
            for i in range(ln):
                out.append(out[s+i] if s+i>=0 else 0)
        flags>>=1
    return bytes(out[:n]),p-off
def compress_literal(data):
    out=bytearray([len(data)&255,len(data)>>8])
    for i in range(0,len(data),8):
        chunk=data[i:i+8]; out.append(0xFF); out+=chunk
    return bytes(out)
def compress(data):
    """Greedy LZSS matching the game's decoder (4K window, lengths 3..18)."""
    return len(data).to_bytes(2,'little') + _groups(data, 0)


def replace_tail(rom, offset, data, first):
    """Reuse whole flag groups before the edit. Keep the next asset at its original address."""
    before, size = decompress(rom, offset)
    if len(before) != len(data) or before[:first] != data[:first]:
        raise ValueError("The replacement changed the LZSS prefix or the output size")
    p, i = offset + 2, 0
    while i < first:
        start, decoded = p, i
        flags = rom[p]
        p += 1
        for bit in range(8):
            if flags & (1 << bit):
                i += 1
                p += 1
            else:
                i += (rom[p+1] & 15) + 3
                p += 2
            if i >= first:
                break
        if i >= first:
            p, i = start, decoded
            break
    blob = rom[offset:p] + _groups(bytes(data), i)
    if len(blob) > size or decompress(blob, 0) != (data, len(blob)):
        raise ValueError("Replacement does not fit or failed LZSS round trip")
    return blob


def _groups(data, i):
    n=len(data); out=bytearray()
    from collections import defaultdict
    heads=defaultdict(list)
    for k in range(max(0, i-4095), i):
        heads[data[k:k+3]].append(k)
    while i<n:
        flagpos=len(out); out.append(0); flags=0
        for bit in range(8):
            if i>=n: break
            best=0; bs=0
            if i+3<=n:
                key=data[i:i+3]
                cand=heads.get(key,[])
                for s in reversed(cand[-64:]):
                    if i-s>4095: break
                    l=3; mx=min(18,n-i)
                    while l<mx and data[s+l]==data[i+l]: l+=1
                    if l>best: best=l; bs=s
                    if l==18: break
            if best>=3:
                pos=bs&0xFFF
                out.append(pos&255); out.append(((pos>>8)<<4)|(best-3))
                for k in range(i,i+best):
                    if k+3<=n: heads[data[k:k+3]].append(k)
                i+=best
            else:
                flags|=1<<bit; out.append(data[i])
                if i+3<=n: heads[data[i:i+3]].append(i)
                i+=1
        out[flagpos]=flags
    return bytes(out)
