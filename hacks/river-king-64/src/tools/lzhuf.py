"""LZHUF (Yoshizaki/Okumura) as used for the map files of Nushi Tsuri 64: u32 BE size, then the bit stream."""
N, F, THRESHOLD = 4096, 60, 2
N_CHAR = 256 - THRESHOLD + F
T = N_CHAR * 2 - 1
R = T - 1
MAX_FREQ = 0x8000
P_LEN = [3] + [4] * 3 + [5] * 8 + [6] * 12 + [7] * 24 + [8] * 16
P_CODE = []
_c = 0
for _i, _l in enumerate(P_LEN):
    P_CODE.append(_c)
    _c += 1 << (8 - _l)
D_CODE = [0] * 256
D_LEN = [0] * 256
for _i, _l in enumerate(P_LEN):
    for _k in range(1 << (8 - _l)):
        D_CODE[P_CODE[_i] + _k] = _i
        D_LEN[P_CODE[_i] + _k] = _l


class Huff:
    def __init__(self):
        self.freq = [0] * (T + 1); self.prnt = [0] * (T + N_CHAR); self.son = [0] * T
        for i in range(N_CHAR):
            self.freq[i] = 1; self.son[i] = i + T; self.prnt[i + T] = i
        i, j = 0, N_CHAR
        while j <= R:
            self.freq[j] = self.freq[i] + self.freq[i + 1]
            self.son[j] = i
            self.prnt[i] = self.prnt[i + 1] = j
            i += 2; j += 1
        self.freq[T] = 0xFFFF
        self.prnt[R] = 0

    def reconst(self):
        freq, prnt, son = self.freq, self.prnt, self.son
        j = 0
        for i in range(T):
            if son[i] >= T:
                freq[j] = (freq[i] + 1) // 2
                son[j] = son[i]
                j += 1
        i, j = 0, N_CHAR
        while j < T:
            k = i + 1
            f = freq[j] = freq[i] + freq[k]
            k = j - 1
            while f < freq[k]:
                k -= 1
            k += 1
            freq[k + 1:j + 1] = freq[k:j]
            freq[k] = f
            son[k + 1:j + 1] = son[k:j]
            son[k] = i
            i += 2; j += 1
        for i in range(T):
            k = son[i]
            if k >= T:
                prnt[k] = i
            else:
                prnt[k] = prnt[k + 1] = i

    def update(self, c):
        freq, prnt, son = self.freq, self.prnt, self.son
        if freq[R] == MAX_FREQ:
            self.reconst()
        c = prnt[c + T]
        while True:
            freq[c] += 1
            k = freq[c]
            l = c + 1
            if k > freq[l]:
                while k > freq[l + 1]:
                    l += 1
                freq[c] = freq[l]
                freq[l] = k
                i = son[c]
                prnt[i] = l
                if i < T:
                    prnt[i + 1] = l
                j = son[l]
                son[l] = i
                prnt[j] = c
                if j < T:
                    prnt[j + 1] = c
                son[c] = j
                c = l
            c = prnt[c]
            if c == 0:
                break


def decode(src, off=0, fill=0x20):
    size = int.from_bytes(src[off:off + 4], 'big')
    pos = off + 4
    bitbuf = 0; bitn = 0

    def getbit():
        nonlocal bitbuf, bitn, pos
        if bitn == 0:
            bitbuf = src[pos] if pos < len(src) else 0; pos += 1; bitn = 8
        bitn -= 1
        return (bitbuf >> bitn) & 1

    def getbyte():
        v = 0
        for _ in range(8):
            v = (v << 1) | getbit()
        return v
    h = Huff()
    text = bytearray([fill]) * N
    r = N - F
    out = bytearray()
    while len(out) < size:
        c = h.son[R]
        while c < T:
            c = h.son[c + getbit()]
        c -= T
        h.update(c)
        if c < 256:
            out.append(c); text[r] = c; r = (r + 1) & (N - 1)
        else:
            i = getbyte()
            cc = D_CODE[i] << 6
            j = D_LEN[i] - 2
            while j:
                i = ((i << 1) | getbit()) & 0xFFFF; j -= 1
            p = cc | (i & 0x3F)
            i = (r - p - 1) & (N - 1)
            for k in range(c - 255 + THRESHOLD):
                b = text[(i + k) & (N - 1)]
                out.append(b); text[r] = b; r = (r + 1) & (N - 1)
    return bytes(out[:size]), pos


def encode(data, fill=0x20):
    """greedy longest-match LZHUF; only refers back to bytes already written"""
    h = Huff()
    out = bytearray(len(data).to_bytes(4, 'big'))
    acc = 0; nacc = 0

    def put(nbits, code):
        nonlocal acc, nacc
        acc = (acc << nbits) | code; nacc += nbits
        while nacc >= 8:
            nacc -= 8
            out.append((acc >> nacc) & 0xFF)
        acc &= (1 << nacc) - 1

    def enc_char(c):
        bits = []
        k = h.prnt[c + T]
        while True:
            bits.append(k & 1)
            k = h.prnt[k]
            if k == R:
                break
        for b in reversed(bits):
            put(1, b)
        h.update(c)
    n = len(data)
    heads = {}
    pos = 0
    while pos < n:
        best = 0; bp = 0
        if pos + 3 <= n:
            key = data[pos:pos + 3]
            lst = heads.get(key)
            if lst:
                lim = min(F, n - pos)
                for q in reversed(lst):
                    if pos - q > N - 1:
                        break
                    l = 3
                    while l < lim and data[q + l] == data[pos + l]:
                        l += 1
                    if l > best:
                        best = l; bp = q
                        if l == lim:
                            break
        if best >= 3:
            enc_char(255 - THRESHOLD + best)
            p = pos - bp - 1
            i = p >> 6
            put(P_LEN[i], P_CODE[i] >> (8 - P_LEN[i]))
            put(6, p & 0x3F)
            step = best
        else:
            enc_char(data[pos]); step = 1
        for k in range(step):
            if pos + 3 <= n:
                heads.setdefault(data[pos:pos + 3], []).append(pos)
            pos += 1
    if nacc:
        put(8 - nacc, 0)
    return bytes(out)
