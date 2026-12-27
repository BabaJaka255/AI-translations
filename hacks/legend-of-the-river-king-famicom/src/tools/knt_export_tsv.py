"""Export the bilingual script, reference locations and maximum tile counts per row.

  python3 tools/knt_export_tsv.py > script/script.tsv

Reads script/lines.json (ids, pointer locations, Japanese) and script/en_lines.txt (the English the
build uses).  The TSV is for reading and diffing; edit en_lines.txt, then re-export.
Location: "stub@0x..." = original PRG offset (excluding the 16-byte header) of the LDX #hi / LDY #lo stub that points at
the line; "seq@0x...#n" = n-th line of a sequential block whose pointer setup is at that offset.
"""
import json
from pathlib import Path
import sys
import knt_build

LIMITS = "2 rows x 18 tiles. Auto-wrap at a space or force a break with |"


def render(lines, en):
    enc = knt_build.Encoder()
    out = ["id\tbank\tlocation\tjapanese\tenglish\tlimits\tnotes\tmax_tiles_top\tmax_tiles_bottom"]
    for d in lines:
        loc = ";".join(f"{r['type']}@0x{r['at']:X}" + (f"#{r['index']}" if r["type"] == "seq" else "")
                       for r in d["refs"])
        text = en[d["id"]]
        enc.line(text)
        top, bottom = enc.layout(text)
        row = [d["id"], str(d["bank"]), loc, d["jp"], text, LIMITS, d.get("notes", ""),
               enc.width(top or []), enc.width(bottom)]
        out.append("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row))
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    script = Path(__file__).resolve().parents[1] / "script"
    lines = json.loads((script / "lines.json").read_text(encoding="utf-8"))
    en = knt_build.load_en(script / "en_lines.txt")
    sys.stdout.buffer.write(render(lines, en).encode("utf-8"))
