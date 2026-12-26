"""Preview English text in the game's own fonts and boxes, without running the game.

  python3 tools/c3_preview.py <built.iso> [out_dir] [--check]      (default out_dir: preview/)

Draws every string of each box type with the real glyphs from the built ISO (talk font for speech bubbles,
small font for panels), wraps it the way the game does (letter by letter once a line passes the box's width,
which is what splits words like "rec/over"), and paginates it. Each box is outlined:
  green  = fits;  orange = the game will re-wrap a line (word split);  red = more lines than the box holds,
  so the game scrolls or opens a second bubble on its own.
Box limits are estimates from in-game tests. One PNG sheet per box type, plus index.html.
"""
import argparse
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ.get("RHTK", os.path.join(GAME, "toolkit")))
from PIL import Image, ImageDraw  # noqa: E402

import c3_glyphs as G  # noqa: E402
import c3_records  # noqa: E402
import c3_tr as T  # noqa: E402
from c3font import idx, table  # noqa: E402
from c3pac import lzs_decompress, pac_read  # noqa: E402
from rhtk import ps2  # noqa: E402

GAP, SPACE = 2, 6
CODES = re.compile(r"/[rn]|/m(?:\([^)]*\))+|/k[A-Z]|/w[0-9]+|/s[0-9]+|/f[0-9]+|/i[0-9]+|/c[0-9]|/g[0-9]|/[A-Za-z][0-9]*|/[0-9]")


def load_fonts(iso):
    with ps2.Iso(iso) as i:
        elf = bytearray(i.read_file("SLPM_623.22"))
        al = pac_read(i.read_file("ALLDATA.PAC"))
    tf, sn = bytearray(lzs_decompress(al[51])), lzs_decompress(al[25])
    fonts = {}
    for name in ("talk", "small"):
        _, out = G.font_glyphs(elf, tf, sn, name)
        tab, nt = table(elf, name), table(elf, "name")

        def wf(code, tab=tab, nt=nt, name=name):
            e = tab[idx(code)] if 0 <= idx(code) < len(tab) else (0xFF,)
            if e[0] == 0xFF and name == "talk" and 0 <= idx(code) < len(nt):
                e = nt[idx(code)]
            return e[3] if e[0] != 0xFF else 18
        fonts[name] = (out, wf)
    return fonts


class Font:
    def __init__(self, glyphs, key, wfun=None):
        self.g, self.key, self.wfun = glyphs, key, wfun
        self.h = len(next(iter(glyphs.values())))

    def glyph(self, ch):
        c = G.sjis(ch)
        return self.g.get(c) if c else None

    def width(self, ch):
        if self.wfun:  # same measure as the wrap tools (c3_tr._width), from the built ELF's width table
            return T._width(ch, self.wfun)
        if ch == " ":
            return SPACE
        g = self.glyph(ch)
        return (len(g[0]) if g else 18) + GAP

    def draw(self, img, x, y, ch, tint=None):
        g = self.glyph(ch)
        if not g:
            return
        for r, row in enumerate(g):
            for c, px in enumerate(row):
                px = tuple(px[:3])
                if px != self.key and len(px) == 3 and not (self.key is None and px == row[0]):
                    img.putpixel((x + c, y + r), px if not tint else tint)


def layout(text, font, limit):
    """Lines as the game draws them: explicit breaks kept, letter-wrap past `limit` px. Returns (lines, rewrapped)."""
    out, rewrapped = [], False
    for seg in re.split(r"/r|/n", text):
        cur, w = "", 0
        for ch in seg:
            cw = font.width(ch)
            if cur and w + cw > limit:
                out.append(cur)
                rewrapped = True
                cur, w = ("", 0) if ch == " " else (ch, cw)
                continue
            cur += ch
            w += cw
        out.append(cur)
    return out, rewrapped


def wordwrap(text, font, limit):
    """Break at spaces the way the Fixture details panel does since tools/c3_wordwrap.py."""
    lines, cur = [], ""
    for wd in text.split(" "):
        trial = f"{cur} {wd}" if cur else wd
        if cur and sum(font.width(c) for c in trial) > limit:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    return "/n".join(lines + [cur])


def pages_of(text, keep_boxes=False):
    """Split on page ends (/p); drop other control codes but keep line breaks."""
    pages = []
    for pg in re.split(r"/p|(?=/m\()", text):
        boxes = re.findall(r"/m\([^)]*\)\(([-0-9]+),([-0-9]+),([-0-9]+),([0-9]+),([0-9]+)\)", pg)
        clean = CODES.sub(lambda m: m.group() if m.group() in ("/r", "/n") else "", pg)
        clean = clean.replace("~", "～")
        if clean.strip() or (keep_boxes and boxes):  # a box-only page still sets the next bubble's size
            pages.append((clean.strip(), boxes[-1] if boxes else None))
    return pages


def render_box(font, title, text, limit, lines_max, scale=1):
    lines, rewrapped = layout(text, font, limit)
    while lines and not lines[-1]:
        lines.pop()
    lh = font.h + 4
    W, H = limit + 20, max(lines_max, len(lines)) * lh + 34
    img = Image.new("RGB", (W, H), (236, 232, 220) if font.key != (0, 0, 255) else (25, 35, 95))
    d = ImageDraw.Draw(img)
    over = len(lines) > lines_max
    col = (200, 30, 30) if over else (230, 140, 0) if rewrapped else (40, 150, 60)
    d.rectangle([0, 0, W - 1, H - 1], outline=col, width=3)
    d.text((6, 4), title, fill=(60, 60, 60) if font.key != (0, 0, 255) else (200, 200, 220))
    d.line([(10 + limit, 18), (10 + limit, H - 6)], fill=(170, 170, 200))
    if lines_max < len(lines):
        y = 20 + lines_max * lh
        d.line([(4, y), (W - 4, y)], fill=(200, 30, 30), width=2)
    for i, ln in enumerate(lines):
        x = 10
        for ch in ln:
            font.draw(img, x, 20 + i * lh, ch)
            x += font.width(ch)
    status = "scrolls" if over else "re-wraps" if rewrapped else "ok"
    return img, status


def sheet(boxes, cols=3):
    if not boxes:
        return None
    cw = max(b.width for b in boxes) + 10
    rows, y, heights = [], 0, []
    for i in range(0, len(boxes), cols):
        heights.append(max(b.height for b in boxes[i:i + cols]) + 10)
    img = Image.new("RGB", (cw * cols, sum(heights)), (90, 110, 100))
    y = 0
    for r, h in enumerate(heights):
        for c, b in enumerate(boxes[r * cols:(r + 1) * cols]):
            img.paste(b, (c * cw + 5, y + 5))
        y += h
    return img


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('iso')
    parser.add_argument('out', nargs='?', default=os.path.join(GAME, "preview"))
    parser.add_argument('--check', action='store_true', help='fail on overflow or unexpected line breaks')
    args = parser.parse_args()
    iso, out = args.iso, args.out
    os.makedirs(out, exist_ok=True)
    fonts = load_fonts(iso)
    talk = Font(fonts["talk"][0], (255, 79, 255), fonts["talk"][1])
    small = Font(fonts["small"][0], (0, 0, 255), fonts["small"][1])
    narrow = Font({G.sjis(c): small.g[G.sjis(c) + G.NARROW_OFFSET] for c in G.NARROW_CHARS}, small.key)
    elf = {e["id"]: e for e in json.load(open(os.path.join(GAME, "script", "elf.json"), encoding="utf-8"))["entries"]}
    cn3 = {e["id"]: e for e in json.load(open(os.path.join(GAME, "script", "cn3.json"), encoding="utf-8"))["entries"]}
    groups = {}

    def add(group, font, title, text, limit, lines):
        img, st = render_box(font, title, text, limit, lines)
        groups.setdefault(group, []).append((img, st, title))

    # Reserve space for the border, spacing and prompt. In the 600-pixel
    # licensing box a 525-pixel line created a second screen at runtime.
    for tid in (787, 788):
        limit, nlines = 335, 4
        for k, (pg, box) in enumerate(pages_of(elf[tid]["en"], keep_boxes=True)):
            if box:
                width = int(box[3])
                limit, nlines = width - (90 if width == 600 else 75), int(box[4])
            if not pg:
                continue
            add("tutorial", talk, f"#{tid} p{k + 1}", pg, limit, nlines)
    # help bubble (triangle): commands help and the angel's event advice, ~351 px, 4 lines
    for i in range(743, 783):
        if elf.get(i, {}).get("en"):
            add("help", talk, f"elf #{i}", pages_of(elf[i]["en"])[0][0] if pages_of(elf[i]["en"]) else "", 351, 4)
    for i, e in cn3.items():
        if any(m == 24 for m, off, cap in e['where']):
            add("advice", talk, f"cn3 #{i}", pages_of(e["en"])[0][0], 351, 3)
    for i in (73, 74, 1824, 1825, 1826, 1827):
        add("chatter", talk, f"elf #{i}", pages_of(elf[i]["en"])[0][0], 351, 3)
    for i in range(673, 699):
        add("phone", talk, f"elf #{i}", elf[i]["en"], 395, 3)
    # Conveni Encyclopedia answers: tall box, ~390 px, 7 lines
    for i, e in sorted(elf.items()):
        o = int(e["offset"], 16)
        if 0x42E000 <= o < 0x431000 and e["jp"].count("/n") >= 2 and e["en"]:
            add("encyclopedia", talk, f"elf #{i}", pages_of(e["en"])[0][0], 390, 7)
    # Building Info starts at x=485. The right border is at x=630.
    at = {int(e["offset"], 16): e for e in elf.values()}
    for offset in c3_records.MAP_LABELS:
        e = at[offset]
        font = narrow if e["id"] in G.NARROW_MAP else small
        add("map_labels", font, f"elf #{e['id']}", e["en"], 140, 1)
    # The title starts at x=163 and the selection frame ends at x=355.
    for m, (title, brief, goal) in c3_records.MENU.items():
        add("scenario_names", small, f"elf #{title}", elf[title]["en"], 185, 1)
        if m < 27:
            add("briefings", small, f"elf #{brief}", elf[brief]["en"], 232, 9)
            # The opening flyover has three lines below "Scenario No.".
            add("objectives", small, f"elf #{goal}", elf[goal]["en"], 224, 3)
    # Let's Play! scenario goals: small bubble on the scenario list, ~240 px, 4 lines
    for i in (357, 358, 359, 361, 363):
        add("scenario_goals", talk, f"elf #{i}", elf[i]["en"], 235, 4)
    # Fixture details panel: small font; description 2 lines, broken between words since tools/c3_wordwrap.py
    # (lines end at ~232 px, measured in game: 225 < limit <= 238); long name 1 line, ~250 px
    # Walk each real slot. Identical names can occupy both long and short
    # fields. Script flags alone miss shared labels and duplicate rows.
    by_off = {int(o, 16): e for e in cn3.values() if not e.get('skip')
              for m, o, cap in e['where'] if m == 26}
    panels = {'fixture': ('fixture_names', 250), 'fixture (short)': ('fixture_short', 138),
              'visitor': ('customers', 238), 'visitor (short)': ('customer_short', 138),
              'product': ('products', 220), 'product (short)': ('product_short', 138)}
    for pos, _, role in c3_records.fields(26):
        if role not in panels and role != 'description':
            continue
        e = by_off[pos]
        title = f"cn3 #{e['id']} @{pos:05X}"
        if role == 'description':
            add("fixture_desc", small, title, wordwrap(e["en"], small, 232), 232, 2)
            add("fixture_bar", small, title, e["en"], 440, 1)
        else:
            group, limit = panels[role]
            add(group, small, title, e["en"], limit, 1)

    # Career text starts four bytes into the field in the original, after
    # the year. All prewritten years are 1..6. Use the widest of those
    # digits and check each distinct line once across all scenarios.
    roles = {(m, pos + (4 if role == 'career' else 0)): role
             for m in range(34) for pos, _, role in c3_records.fields(m)
             if role in ('staff', 'career', 'resume')}
    year = max('123456', key=small.width)
    for i, e in cn3.items():
        if e.get('skip'):
            continue
        for role in sorted({roles.get((m, int(off, 16)), '') for m, off, _ in e['where']} - {''}):
            # The staff names also appear beside the stat icons. The
            # centered résumé lines have 388 px between the borders.
            add(role, small, f"cn3 #{i}", e["en"].replace('{y}', year), 139 if role == 'staff' else 378, 1)

    rows = []
    flagged = 0
    for g, items in groups.items():
        bad = [t for _, st, t in items if st != "ok"]
        flagged += len(bad)
        img = sheet([b for b, _, _ in items])
        img.save(os.path.join(out, f"{g}.png"))
        rows.append(f"<h2>{g} ({len(items)} boxes, {len(bad)} flagged)</h2>"
                     f"<p>{html.escape(', '.join(bad)) or 'all fit'}</p><img src='{g}.png'>")
        print(f"{g}: {len(items)} boxes, {len(bad)} flagged {bad[:12]}")
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(
        "<!doctype html><meta charset=utf-8><title>Conveni 3 text preview</title>"
        "<body style='background:#333;color:#eee;font-family:sans-serif'>"
        "<p>Green: fits. Orange: the game re-wraps a line. Red: too many lines (scrolls / second bubble).</p>"
        + "".join(rows))
    total = sum(len(v) for v in groups.values())
    print(f"{total} boxes across {len(groups)} groups, {flagged} flagged")
    if args.check and flagged:
        raise SystemExit(f"{flagged} text boxes to review")


if __name__ == "__main__":
    main()
