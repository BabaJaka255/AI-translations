# Building The Conveni 3 in English

These instructions reproduce **0.9.9-beta**. Run the commands in this game's `src/` directory. Use your own Japanese disc. Keep the input, working files and output separate.

## Environment

The build uses Python, Pillow and the included `toolkit/rhtk`. The reference run used Linux under WSL, Python 3.14.4, Pillow 12.3.0, FreeType 2.14.3, libraqm 0.10.5, HarfBuzz 14.2.1 and FriBidi 1.0.16. Font revisions and rasterizer versions can change pixels and the resulting disc hash. The MIPS tests also use Unicorn 2.1.4. The build itself needs neither a BIOS nor an emulator.

```sh
cd src
mkdir -p rom build
export PYTHONPATH="$PWD/toolkit"
python3 -m pip install Pillow==12.3.0
```

Use a virtual environment if appropriate. Install `fonts-inter` and `fonts-freefont-ttf` on Debian or Ubuntu, or extract those packages and set `C3_FONT_ROOT` to the extracted `usr/share/fonts` directory. It defaults to `/usr/share/fonts`. The first font in this table is included in the project. Resolve the other four relative to `C3_FONT_ROOT`.

| Font | SHA-256 |
|---|---|
| `tools/fonts/Inter-ExtraBold.otf` | `2012ceaf1470372c415f95c00495a1ad1ebdcd1cd6a6225808f011d459a9b12a` |
| `opentype/inter/Inter-BoldItalic.otf` | `0c9f737ae44cc19dd2962733f6e1a00aa4a53768efc7dd98cd29d3609db311dd` |
| `opentype/inter/Inter-SemiBold.otf` | `bd68706b7bf8b3c580ae57685a2116bb1704b3a9998309ccfec7cd486f8a593e` |
| `opentype/inter/Inter-SemiBoldItalic.otf` | `98d8779d2fb0a90cf62125e2ea191b6124ceb971e07a9463d3b397f6e2b87933` |
| `truetype/freefont/FreeSansBold.ttf` | `e0a07c1e9495262c430fde74e80daadd0b2a353eb444a47b265c62f5a5836af5` |

## Make the ISO

Use a clean SLPM-62322 dump. If you already have the exact 2048-byte-sector ISO, skip the conversion.

```sh
bin="rom/Conveni 3, The - Ano Machi o Dokusen seyo (Japan).bin"
python3 -m rhtk ps2 to-iso "$bin" rom/conveni3.iso
sha1sum "$bin" rom/conveni3.iso
python3 tools/c3_build.py rom/conveni3.iso build/conveni3-en.iso --report build/report.json
sha1sum build/conveni3-en.iso
```

| Image | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| Japanese BIN, MODE2/2352 | 750,753,696 | `2143FE1F` | `597f58e9bef568d7ab07273210c625fd0252386d` |
| Japanese ISO | 653,717,504 | `E2F31095` | `4fa209d0a691238593adcd4738096c5bd7c5fdcd` |
| English ISO | 656,054,272 | `C1C35054` | `dc500bc275ec835f690a20bdfeb9b978f6fbe399` |

Allow about ten minutes for the build on a recent PC. Most of that time goes to PAC recompression. The builder checks the source hash and reads the merged scripts in `script/`. Missing required text, missing glyphs or field overflows stop the release build. Expect 1,572 ELF entries, 1,190 CN3 entries in 15,113 locations, 488 saved letter-pair assignments, 495 artwork edits and 134 event pictures with artwork changes. Only `/PAC/CN3.PAC` relocates within the ISO.

## Verify the result

Keep assertions enabled. The verifier compares the actual disc files, offsets, pointers, glyph assignments, archive checksums, name keyboard, scenario copies, layouts and bytes around each occupied CN3 field. The verifier also checks the original shop fixtures, title art outside the subtitle and backgrounds behind product announcements. The preview renders the built fonts and text into 2,078 boxes in 22 groups. It cannot predict every combination of a player's names and runtime values.

```sh
python3 tools/verify_release.py rom/conveni3.iso build/conveni3-en.iso
python3 tools/c3_preview.py build/conveni3-en.iso build/preview --check
python3 -m pip install unicorn==2.1.4
python3 tools/verify_clock.py build/conveni3-en.iso
python3 tools/verify_funds.py build/conveni3-en.iso
python3 tools/verify_messages.py build/conveni3-en.iso
```

The last three tests execute MIPS code from the finished ISO. They cover hours 0–23 at three sites, yen formatting and cursor advance, mixed-width dialogs, reports, phone artwork selection and the LAWSON Pass conditions. See the [development log](../DEVLOG.md) for emulator coverage.

## Encode and test the two patches

Use xdelta3 with LZMA support (reference version 3.0.11). `-A` omits source and target filenames from the patch header. Use an empty output directory for the patch files. Each patch goes directly from its Japanese input to the same English ISO.

```sh
iso_patch=build/Conveni3_EN_v0.9.9-beta_ISO.xdelta
bin_patch=build/Conveni3_EN_v0.9.9-beta_RedumpBin.xdelta
xdelta3 -e -6 -S lzma -A -B 1073741824 -s rom/conveni3.iso build/conveni3-en.iso "$iso_patch"
xdelta3 -e -6 -S lzma -A -B 1073741824 -s "$bin" build/conveni3-en.iso "$bin_patch"
xdelta3 -d -B 1073741824 -s rom/conveni3.iso "$iso_patch" build/from-iso.iso
xdelta3 -d -B 1073741824 -s "$bin" "$bin_patch" build/from-bin.iso
cmp build/conveni3-en.iso build/from-iso.iso
cmp build/conveni3-en.iso build/from-bin.iso
sha256sum "$iso_patch" "$bin_patch"
```

| Patch | Bytes | SHA-256 |
|---|---:|---|
| ISO | 5,035,467 | `693b529282a90c3a6f70c6b95710680dbd2121f59821043c6d1c8776a364817a` |
| Redump BIN | 5,121,534 | `a74df17b05db6bbc6f6c5a4381861446d390f883beff668e7c5b9f4b27508d31` |

An encoder version change can alter the patch hashes. Always compare the two decoded images with the build.

## Work on the translation

Edit `script/tr/*.tsv`. Each row is `id<TAB>english` or `japanese<TAB>english` in the label lookup file. `id!` selects single characters for strings drawn with the name font. Keep `tools/verify_pairs.json` stable. Existing saves can refer to these glyph codes.

The checked-in JSON holds stable record IDs and per-entry flags. Use it as the seed if you need to re-extract the Japanese text. This optional step reads the original ELF and CN3 archive and takes the width table from a previously built English ELF.

```sh
python3 - <<'PY'
from pathlib import Path
from rhtk import ps2

with ps2.Iso('rom/conveni3.iso') as disc:
    Path('build/japanese.elf').write_bytes(disc.read_file('SLPM_623.22'))
    Path('build/CN3.PAC').write_bytes(disc.read_file('PAC/CN3.PAC'))
with ps2.Iso('build/conveni3-en.iso') as disc:
    Path('build/english.elf').write_bytes(disc.read_file('SLPM_623.22'))
PY
python3 tools/c3_dump.py build/japanese.elf script/elf.json
python3 tools/c3_cn3dump.py build/CN3.PAC script/cn3.json
```

After any TSV change, merge all files in order. Point `C3_ELF` at your extracted English executable.

```sh
export C3_ELF="$PWD/build/english.elf"
python3 tools/c3_merge.py
```

The ELF merge reads labels, numbered files and finally `elf_angel.tsv`. The CN3 merge reads numbered files except `_fit`, then careers, names and angel text, then the numbered `_fit` overrides. Later entries win. Rebuild and run the checks again.

The legacy merge check compares English width with Japanese text width. It reports 101 relative width differences and three new command sets in this version. The latter are the spacing in ELF 638 and the tutorial commands in ELF 787 and 788. There are no unknown glyph, byte limit, argument count or digit-after-break warnings. Check widths against the actual boxes with `c3_preview.py` and test dynamic text in game.

Text commands vary by renderer. `/n` breaks a line, `/r` is a soft break, `/p` changes page and `/kB` waits for input in the advisor script. `/Qn` pads a two-digit number and `/Gn` formats a price. Fixture descriptions accept `/n` only. Other commands there can freeze View Details.

The build uses `c3_records.py` for fixed-field boundaries, `c3_glyphs.py` for glyph encoding, `c3_display.py` for UI and text routines, `c3_yen.py` for currency and `c3pac.py` for archive checksums. Artwork edits are in `gfx/edits.json`, `c3_gfx.py`, `c3_signs.py` and `c3_title.py`. See the [engine notes](../docs/ENGINE_NOTES.md) for address conventions and the earlier research.
