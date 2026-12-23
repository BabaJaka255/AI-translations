"""Run from src with matching tools and a rebuilt ROM. Use KNT_TMP=build/asm for local labels."""

from pathlib import Path as P
import json, sys, re

import knt_build as b, knt_names as n, knt_windows as w
from knt_common import decode_jp

j = P("rom/original.nes").read_bytes()[16:]
rom = P(sys.argv[1]).read_bytes()
en = b.load_en("script/en_lines.txt")
E = b.Encoder()
rows = json.loads(P("script/lines.json").read_text("utf8"))
assert {x["id"] for x in rows} == set(en)


def pos(h, l):
    assert h < 128
    bank = 14 + (h >> 5)
    assert rom[b.bank_off(bank)] == bank
    return b.bank_off(bank) + (h % 32) * 256 + l


ends = set()
for x in rows:
    key = x["id"]
    start = int(key, 16)
    ends.add(j.index(255, start))
    assert decode_jp(j, start) == x["jp"]
    assert en[key] and sorted(re.findall("<..>", en[key])) == sorted(
        re.findall("<..>", x["jp"])
    ), key
    encoded = E.line(en[key])
    for a in x["refs"]:
        p = 16 + a["at"]
        seq = a["type"] == "seq"
        k = pos(rom[p + 1], rom[p + (5 if seq else 3)])
        for _ in range(a.get("index", 0)):
            k = rom.index(255, k) + 1
        assert rom[k : k + len(encoded)] == encoded, key
print(len(rows), "lines verified")
for (bank, addr, width, height), data in w.templates().items():
    k = w.off(bank, addr)
    assert rom[k : k + len(data)] == data
print(len(w.templates()), "windows verified")
for bank in b.TEXT_BANKS:
    p = b.bank_off(bank)
    for i, (_, name) in enumerate(n.CREATURES):
        k = p + 48 + rom[p + 16 + i]
        assert rom[k : k + len(name) + 1] == E.line(name)
labels = {
    s.split()[2]: int(s.split()[1], 16)
    for s in (P(b.TMP) / "fish10.lbl").read_text().splitlines()
}
for i, (_, name, art) in enumerate(n.FISH):
    for v, candidates in enumerate(n.catch_lines(name, art)):
        h, l = [rom[w.off(10, labels[a]) + 3 * i + v] for a in (".FHI", ".FLO")]
        k = pos(h, l)
        for text in candidates:
            try:
                data = E.line(text)
            except ValueError:
                continue
            assert rom[k : k + len(data)] == data
            break
        else:
            raise ValueError(name)
print("88 creature lookups and 177 catch messages verified")
for m in re.finditer(rb"[\x0b-\x5f\x64-\x6f\x74-\x7f\xfe]{4,}\xff", j[65536:131072]):
    p = m.start() + 65536
    if (
        j.index(255, p) not in ends
        and not 0x1F4B0 <= p <= 0x1F600
        and m.group().count(254) < len(m.group()) - 3
    ):
        print("Inspect candidate", hex(p), decode_jp(j, p)[:24])
