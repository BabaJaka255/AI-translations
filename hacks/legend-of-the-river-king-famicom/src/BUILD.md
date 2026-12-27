# Building Legend of the River King (Famicom) v1.1

Run all commands from this `src/` directory. Use Python 3.10 or newer with
assertions enabled, Pillow (`python3 -m pip install Pillow`), and cc65's
`ca65` and `ld65` on your PATH. The release build used Python 3.14.4,
Pillow 12.1.1 and Ubuntu's cc65 package 2.19. Use the bundled `toolkit/rhtk`
for reproducible BPS encoding. Leave `RHTK` unset unless testing another
copy that supports `source_shift`.

## Input

Put your own clean **Kawa no Nushi Tsuri (Japan)** dump in `rom/original.nes`.
Both `rom/` and `build/` are ignored by git. The builder checks the full SHA-1.

| Dump | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| Required, including header | 262,160 | `4F5C3D34` | `8ad15b4d26610d164f19754e15f9afb8c1804796` |
| Payload only | 262,144 | `F4E5DF0E` | `9693d51f52ca9c94fd6bd769fa377acc571b6d5d` |

If you have the **exact payload** above, prepend these 16 bytes to a copy
and confirm the required checksum. This is the NES 2.0 header for this dump.

```text
4E 45 53 1A 08 10 40 08 00 00 00 00 00 00 00 01
```

## Build and verify

```sh
python3 tools/knt_build.py
python3 tools/verify_release.py
```

The build checks a fresh extraction against the recorded Japanese text, pointers
and control codes. It assembles the 6502 routines, expands PRG from 128 to
256 KiB, writes the English text, menus and graphics, generates the BPS and
reapplies it to the source. The inserted space shifts the fixed banks and CHR
by 128 KiB. BPS SourceCopy can reuse those bytes from the player's dump.
`KNT_TMP` changes the assembler directory (default `build/asm`). Use the
same directory for both commands so the verifier can read the linker labels.

| Output | Bytes | SHA-1 |
|---|---:|---|
| `build/kawa-no-nushi-tsuri-fc-en.nes` | 393,232 | `2b71f2c865926ca2ce2b4a6238124aa81b61bb92` |
| `build/kawa-no-nushi-tsuri-fc-en.bps` | 21,306 | `26802cf91198fcd6e855c86344b5545913ee1871` |

The ROM's CRC32 is `ADDB1A97`. Compare the BPS byte for byte with
[the release](../patches/KawaNoNushiTsuri_FC_EN_v1.1.bps). Use SHA-1 or a byte
comparison for the patch itself. The CRC32 of an entire BPS including its own
CRC has the same residue for any valid BPS.

## Tests

The release verifier checks all 317 script entries, 15 windows, 37 compact
tiles, the two character tables, all names, 177 catch strings and the five reviewed candidates
from the Japanese text scan. See [engine notes](../docs/ENGINE_NOTES.md).

For individual CPU routines, install `py65` and run the following command.
It tests dialogue expansion, interrupted bank reads, both EXP readers, quests, bait, HP, Yes/No,
tackle visibility, food and item selection against the assembled ROM. It models selected
bank changes and skips specific display or timing calls.

```sh
python3 -m pip install py65
python3 tools/verify_cpu.py
```

For full emulation use a local FCEUmm, Nestopia or Mesen **libretro core**
matching Python's architecture. Replace the sample path with your own
`.dll`, `.so` or `.dylib`. Run the core directly through this Python
harness. It discards audio and video and uses temporary system and save
directories. No additional Python packages are required for this replay.

```sh
python3 tools/verify_play.py /path/to/fceumm_libretro.so --quick
python3 tools/verify_play.py /path/to/fceumm_libretro.so
```

All three verifiers accept a path to the patched ROM, in the replay's case
**after** the core path. They default to the ROM under `build/`.

- `--quick` covers the first bite, battle, last-slot bass and map reward.
- The full [recording](tests/playthrough.txt) has 27 checkpoints through
  THE END over 452,057 FCEUmm frames. Only controller input enters the game.
  The harness checks the saved text pointer during active messages on every
  frame and inspects text, inventory, quest flags and story state at checkpoints.
- The recording is specific to v1.1. FCEUmm (SVN 26f9253) uses 210 initial
  idle frames. Nestopia (1.53.0 72003d0) and Mesen (0.9.9) use 209.
  All subsequent inputs are identical. The reported frame numbers follow
  FCEUmm. A different power-on state or text speed can change encounter
  timing. Investigate the first divergence before updating the recording.

### Checking every event message

Run the longer check with FCEUmm and Pillow. Use the full 256 × 240 frame.

```sh
python3 tools/verify_play.py /path/to/fceumm_libretro.so --events
```

The controller route reaches 129 script IDs and seven generated catch
messages. The checker saves temporary snapshots in memory while it runs.
Only after THE END does it revisit them. The 121 [extra cases](tests/events.txt)
exercise the remaining 188 script IDs. They use buttons and prepared RAM
values such as speaker, position, quest progress, inventory or battle state.
No case writes the text pointer or the message buffer. The game selects each
line. These tests cannot establish that every setup occurs in unassisted play.

[The checker](tools/verify_events.py) resolves the pointers in the supplied
ROM and checks the printed tiles against the English source. It checks enemy
names and password substitutions exactly. Other inserted numbers are checked
for width and digits here. The CPU tests and route checkpoints check specific
numeric values. For each nonblank script ID it looks for both rendered rows
in a frame using the ROM's own font. The pause at `11E8D` only needs a blank
buffer and the correct pointer.

The same run checks the 4,653 and 4,654 EXP boundary with a Mole and a newt.
It also checks the final free slot for all three quest catches, all 22 battle
introductions and all three outcomes for 59 catches. Landing the River King
uses the story sequence in place of the ordinary landed line. The release
and CPU checks also cover that table entry.

## Editing

- Edit [en_lines.txt](script/en_lines.txt) using the tab-separated PRG ID
  and English text. Entry `11E8D` is an intentional one-space pause before
  THE END. Preserve control tokens and their order. Use `|` for a manual
  row break. Each row holds 18 tiles. The builder accounts for substitutions.
- Check wrapping with `python3 tools/knt_fit.py "You landed a char!"`.
  Export [the bilingual TSV](script/script.tsv) with
  `python3 tools/knt_export_tsv.py > script/script.tsv` in a UTF-8 shell.
  `knt_extract.py` rewrites the source index in `script/lines.json`.
  A normal build only reads that file.
- [Names and catch messages](tools/knt_names.py), [window layouts](tools/knt_windows.py),
  [standard font](tools/knt_font.py), [compact menu tiles](tools/knt_menu_font.py)
  and [tile tables](tables/) must agree with the [glossary](../docs/glossary.md).
  Food and item dispatch examine the first tile of the selected word.
- [Town signs](tools/knt_gfx.py) and [the title](tools/knt_logo.py) use separate
  graphics. Keep `gfx/title_logo.png` at 256 × 96 pixels in four colours.
  Use the cells indicated in `gfx/title_logo_guide.png` and at most 137 unique tiles.
- The [assembly](asm/) contains text hooks and EXP lookup in `text_hook.s`,
  menus in `menu13.s`, area titles in `status9.s` and catch pointers in `fish10.s`.
  The sprite transfer in `tackle.s` uses the old creature table space.
  The last-slot jump is in [knt_build.py](tools/knt_build.py).
