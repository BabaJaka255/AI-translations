"""Show how English lines wrap in the 2x18 line buffer.  python3 tools/knt_fit.py "text" ..."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from knt_build import Encoder
enc = Encoder()
invalid = False
for s in sys.argv[1:]:
    try:
        enc.line(s)  # Check both row widths and the glyph table, just like the build.
        r1, r2 = enc.layout(s)
        rows = [r for r in (r1, r2) if r is not None]
        txt = ["".join(v if t == "ch" else f"<{v}>" for t, v in r) for r in rows]
        print("OK ", " | ".join(f"{x:<18}" for x in txt))
    except (KeyError, ValueError) as e:
        print("BAD", e)
        invalid = True
sys.exit(int(invalid))
