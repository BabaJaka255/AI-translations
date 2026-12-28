# Building Legend of the River King CD v1.0.1

Run the commands from this `src/` directory with Python assertions enabled. The
release build used Linux, Python 3.14.4, Pillow 13, NumPy 2.5.5 and xdelta3 3.0.11
with LZMA support. A System Card and emulator are only needed for the optional
playthrough.

## Input and build

Use your own raw Japanese data track from the 30-track BIN/CUE set.
`Kawa no Nushitsuri - Shizen-ha (Japan) (Track 02).bin` must be 7,832,160 bytes,
CRC32 `269CFEAF`, SHA-1 `660c5950bf93a35a095b53116379b760875d07f3`. Keep the pregap
and 2,352-byte sectors intact. Place the file under `rom/` with the name above or
set `KS_TRACK` to its absolute path.

```sh
python3 -m pip install Pillow numpy
# Install xdelta3 with your package manager.
./build.sh
```

The build checks the original before updating any dumps. It extracts the payload,
regenerates the script inventory, builds both copies, repairs sector checksums,
runs the disc and CPU tests and exports the two TSVs. It uses the fixed basenames
`track02.bin` and `en_track02.bin` when writing the xdelta header.

| Output in `out_build/` | SHA-1 |
|---|---|
| `KawaNoNushiTsuriShizenha_EN_v1.0.1.ips` | `7bd6deef780e21011d218d556c35d69431616402` |
| `KawaNoNushiTsuriShizenha_EN_v1.0.1.xdelta` | `e800227e20d9fd0e16fc2ef5927218127796de57` |
| `en_track02.bin` | `fcb8fe2f7ee7959eb925cd6f9ffa1856b1bb52ae` |

The patched BIN is 7,832,160 bytes with CRC32 `F1D4003C`. Only the two patches
under [patches](../patches/) are for distribution.

## Editing and verification

- Change dialogue and the two opponent tables in `tools/tr_main.py`. The encoder
  treats leading spaces as deliberate alignment. Keep control fields intact.
- Edit `tools/fish_guide.py`, `tools/catch_names.py` and `tools/tr_menus.py` for the
  guide, catches and menus. The [shared glossary](../../../docs/river-king/README.md)
  tracks CD-specific names and exceptions. The menu's first tile can identify a
  command, so check `tools/menu_font.py` when changing labels.
- `out/script.json` and `out/script_dump.txt` describe the original payload.
  [script.tsv](script/script.tsv) and [names.tsv](script/names.tsv) are generated
  bilingual references. Make edits in the Python sources and rebuild.

```sh
# Quick catalogue and slot checks using the checked-in original dump
python3 tools/check_tr.py
# Run the full release checks independently after building
python3 tools/verify_release.py out_build/track02.bin out_build/en_track02.bin
# Check the current CD names in the shared glossary
python3 ../../../docs/river-king/glossary.py --game CD
```

The full test compares both physical copies, follows print calls and checks
translated tables and graphics. It runs the patched HuC6280 instructions for
title controls, menus, healing, quest credit, EXP, wrapping, the guide, VRAM
writes and backup errors. See [engine notes](../docs/ENGINE_NOTES.md) for coverage and limits.

## Optional controller replay

[playthrough.txt](tests/playthrough.txt) records button durations from power-on
through the ending. Run it with a **Beetle PCE** libretro library and your own
Japanese Super System Card 3.0 ROM. This recording is timing-sensitive. The
PCE Fast core, a different BIOS or changes to drive timing can desynchronize it.
The tested build was the Windows x64 Beetle PCE 1.29.0 core (`af28fb0`).

Add `--guide` to run [guide.txt](tests/guide.txt) on either card below. It
opens the ten index pages and 52 cards with empty backup RAM, then returns
to the title, starts a game and opens Gear in Glen. All 65 checkpoints matched
on both BIOS versions in Beetle PCE and Beetle SuperGrafx 1.29.0 (`a776133`).
The full route was tested on Beetle PCE with Japanese 3.0.

| File | SHA-256 |
|---|---|
| `mednafen_pce_libretro.dll` | `cb01bde1198781c16618b47c34ef79bcb633ff392720a870b2907b15514e941f` |
| `mednafen_supergrafx_libretro.dll` | `8cfb3f23978e5168603d9e3ef8b8e0bf56fb6ea888a8a7335ce5f4cac4bfa809` |
| Japanese Super System Card 3.0 | `e11527b3b96ce112a037138988ca72fd117a6b0779c2480d9e03eaebece3d9ce` |
| US System Card 2.0 | `edba5be43803b180e1d64ca678c3f8bdbf07180c9e2a65a5db69ad635951e6cc` |

```sh
python3 tools/playthrough.py /path/to/mednafen_pce_libretro.dll /path/to/syscard3.pce
python3 tools/playthrough.py /path/to/mednafen_pce_libretro.dll /path/to/syscard2.pce --guide
```

Pass `--track FILE` to test a separately patched BIN or `--frames DIR` to save
checkpoint PNGs. The runner uses a temporary system directory, empty backup RAM
and a silent disc with all 30 track lengths and both index gaps preserved. It
sends only controller input. It never imports an emulator state or writes to the
game's memory. Each checkpoint compares the first 16 hex digits of a SHA-256
over the native RGB frame, reduced to five bits per channel. A changed scene
stops the run at the first mismatching checkpoint. No audio, game data, save,
core or System Card is included in the recording.

The replays cover one route and the guide. The CPU tests also exercise choices
and boundary cases the replays miss. These checks cannot establish physical
console compatibility.
