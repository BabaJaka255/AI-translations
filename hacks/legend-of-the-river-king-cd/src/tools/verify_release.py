"""Run from the CD project src directory after building. Pass raw Japanese and English Track 02 files."""

import sys, json, re
from pathlib import Path

from cdsector import mode1
from kslib import parse
from encode import encode
from tr_main import DIALOGUE, ANIMALS, FIXED
import fish_guide as fg, catch_names as cn


def payload(raw):
    return b"".join(raw[p + 16 : p + 2064] for p in range(224 * 2352, len(raw), 2352))


a, b = [Path(f).read_bytes() for f in sys.argv[1:]]
assert len(a) == len(b) == 7832160
changed = [
    i
    for i in range(3330)
    if a[i * 2352 : (i + 1) * 2352] != b[i * 2352 : (i + 1) * 2352]
]
assert min(changed) >= 224
for i in changed:
    s = b[i * 2352 : (i + 1) * 2352]
    assert s[:16] == a[i * 2352 : i * 2352 + 16] and mode1(s) == s, i
print("changed sectors with valid EDC/ECC", len(changed))
d = payload(a)
e = payload(b)
items = json.loads(Path("out/script.json").read_text("utf8"))
for base in (0, 1478 * 2048):
    r = e[base:]
    n = 0
    for x in items:
        en = DIALOGUE.get(x["jp"])
        if en is None:
            continue
        p = x["off"]
        data = encode(en, reflow=not en.startswith(" "))
        assert len(data) <= x["size"] and r[p : p + len(data)] == data, (x["id"], en)
        assert sorted(re.findall(r"\[(\w+):", x["jp"])) == sorted(
            re.findall(r"\{(\w+)\}", en)
        ), x["id"]
        n += 1
    for p, (size, en) in FIXED.items():
        data = encode(en, reflow=False)
        assert r[p : p + len(data)] == data
    for i, name in enumerate(ANIMALS):
        p = 0x1F89F + r[0x1F886 + i]
        assert r[p:].split(b"\0\0", 1)[0].strip() == name.encode(), name

    def bank(data, s):
        return data[s * 2048 : s * 2048 + 8192]

    def ptr(data, p):
        p -= 32768
        assert data[p] == 162 and data[p + 2] == 160
        return (data[p + 1] * 256 + data[p + 3]) - 32768

    u, v = bank(d, 82), bank(r, 82)
    keep = []
    for i in range(202):
        p = fg.STUBS + i * 7
        j, k = ptr(u, p), ptr(v, p)
        jp, size = parse(u, j)
        en = fg.translate(jp)
        if en is None:
            keep.append(jp)
        data = fg.enc(en) if en is not None else u[j : j + size]
        assert v[k : k + len(data)] == data, (i, jp)
    u, v = bank(d, 990), bank(r, 990)
    for i in range(59):
        p = cn.BASE_CODE[i // 12]

        def name(bank):
            k = ptr(bank, p) + bank[cn.OFFS - 32768 + i]
            return bank[k:].split(b"\xd0\xd0", 1)[0]

        s = name(u)
        jp = b"".join(s[i : i + 2][::-1] for i in range(0, len(s), 2)).decode("cp932")
        assert name(v).strip().decode() == (fg.FISH.get(jp) or cn.EXTRA[jp]), jp
    print(
        "sector",
        base // 2048,
        n,
        "dialogue, 2 fixed, 25 animals, 202 guide, 59 catches. Guide retained",
        keep[:12],
        len(keep),
    )
messages = {v for v in DIALOGUE.values() if v and "{B1}" in v}
for v in sorted(messages):
    widths = [len(encode(v)) - 4 + len(a) + len(a) % 2 for a in ANIMALS]
    if max(widths) > 24:
        print("Review expanded line", v, min(widths), max(widths))
print("Checked", len(messages) * len(ANIMALS), "animal and message combinations")
