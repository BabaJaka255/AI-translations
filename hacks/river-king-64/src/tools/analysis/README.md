# Analysis scripts

One-off scripts from the reverse-engineering phase, kept for reference. They are not part of the build and
were not re-run after their paths were made relative, so expect to adjust them.

Run them from `src/`. They read `rom/original.z64`, `script/` and `tables/`, and keep their intermediate
files in `work/` (git-ignored; create it first).

- `n64strings.py`, `n64scan.py`, `n64scan2.py`, `n64filter.py`, `n64junk.py`, `n64dump.py`: find strings by
  their code references, filter out code that only looks like text, and write `script/*.json`.
- `n64font.py`, `n64tbl.py`, `n64util.py`, `n64dis.py`: render the fonts, decode text, small helpers.
- `kocr2.py`, `kmatch2.py`, `kcombine.py`, `ksheet.py`, `kverify.py`, `kfix.py`, `kref.py`, `kshow.py`,
  `kctx.py`, `klm.py`: build and check the kanji table (OCR with tesseract, template matching against
  reference fonts, contact sheets for checking by eye, a dictionary pass). They need tesseract with
  Japanese data, a 16 px kanji BDF at `work/k16.bdf` (Shinonome Gothic 16 was used), and the IPA Gothic and
  Noto Sans CJK fonts.
