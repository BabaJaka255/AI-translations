"""Run from the Hidden Lands src directory after extracting files. Pass a patched BIN."""

import sys, struct, re, hashlib
from pathlib import Path as P

import insert, decode
from cdsector import form1

d = P("files/SLPS_015.36").read_bytes()
a = P(sys.argv[1]).read_bytes()
o = P("orig.bin").read_bytes()
assert len(a) == len(o) == 85412880
print(hashlib.sha1(a).hexdigest())
n = 0
for p in range(0, len(a), 2352):
    s = a[p : p + 2352]
    if s != o[p : p + 2352]:
        assert s[:24] == o[p : p + 24] and not s[18] & 32 and form1(s) == s, p // 2352
        n += 1
print(n, "changed sectors verified")
z = b"".join(
    a[i * 2352 + 24 : i * 2352 + 2072] for i in range(19494, 19494 + len(d) // 2048)
)
print("Save title", z[0x1394:0x13B0].split(b"\0")[0].decode("cp932"))
S = insert.load_script()
en = insert.load_en()
_, _, _, report, words = insert.insert()
assert not report["stuck"] and not report["homeless"]
tab, _ = insert.ref_table(d)
count = 0
failed = []
for i in en:
    s = S[i]
    refs = tab[s["addr"]]
    expected = struct.pack("<%dH" % len(words[i]), *words[i])
    targets = []
    for kind, x, y, op, addr in refs:
        if kind == "data":
            target = struct.unpack_from("<I", z, x)[0]
        else:
            target = (struct.unpack_from("<H", z, x)[0] << 16) + struct.unpack_from(
                "<H" if op == 13 else "<h", z, y
            )[0]
        targets.append(target - 0x8000F800)
        count += 1
    for k in targets or [s["off"]]:
        if z[k : k + len(expected)] != expected:
            failed.append((i, hex(k)))
print(
    "English IDs",
    len(en),
    "reference sites",
    count,
    "mismatches",
    len(failed),
    failed[:12],
)
print(
    "Unmapped nonblank IDs", [i for i in sorted(set(S) - set(en)) if S[i]["jp"].strip()]
)
print(
    "Layout warnings",
    len(report["warnings"]),
    len(set(i for i, _ in report["warnings"])),
)
for m in re.finditer(rb"(?:[\x00-\xff][\x00-\x04]){4,}\xff\xff", d):
    if m.start() % 2 or 0xBFB04 <= m.start() < 0xDC612:
        continue
    t = decode.dec(d, m.start(), m.end() - 2)
    if len(re.findall("[ぁ-んァ-ヶ]", t)) >= 3 and len(set(t)) >= 4:
        print("Review", hex(m.start()), t[:48])
assert not failed
