# Building Super Legend of the River King v1.4

Run these commands from this `src/` directory. The patch needs your unmodified Japanese cartridge image. The source, tests and player archive include no game image, active save or emulator core.

## Requirements

- Python 3.10 or later, with assertions enabled. Run without `-O` and leave `PYTHONOPTIMIZE` unset. On Windows set `$env:PYTHONUTF8 = '1'` in PowerShell and substitute `py -3` for `python3`.
- Install the dependencies in a Python environment of your choice. Pillow handles the fonts and screenshots. The workbook tools use openpyxl. Some analysis tools use NumPy.
- The release uses the bundled fonts and the tester's `gfx/logo/logo_custom.png`. Keep the file in place. The historical fallback logo uses an unbundled Poppins font.

```sh
python3 -m pip install Pillow openpyxl numpy
```

Put your clean `.sfc` file in `rom/`, or set `KNT2_ROM` to the full path. An optional `KNT2_OUT` points to an alternate output directory. The examples below use the default `out/`. Both local directories are ignored by Git.

```sh
export KNT2_ROM='/path/to/Kawa no Nushi Tsuri 2 (Japan).sfc'
```

## Build and verify

```sh
python3 build/build_patch2.py
python3 tests/test_build.py -v
python3 tools/verify_release.py out/knt2_en.ips --compare out/knt2_en.sfc
python3 tools/verify_release.py ../patches/KawaNoNushiTsuri2_EN_v1.4.ips --compare out/knt2_en.sfc
```

| File | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| Unheadered Japanese ROM | 1,572,864 | `716D3EFF` | `c2103dd94e2a1a65a495fc02adc2e7d040f31212` |
| `out/knt2_en.sfc` | 2,097,152 | `092AF924` | `7fc7097bc7e9694389093fd4b08310573de196f0` |
| `out/knt2_en.ips` | 264,440 | `0A8DD6C0` | `8775c64b7ea82f6d168a7bfed136e0189115b81f` |

The internal cartridge checksum is `24A8`. A file of 1,573,376 bytes has a 512-byte copier header. Remove it before building. The builder checks the exact source size, CRC32 and SHA-1. The verifier applies the patch with a separate IPS reader, checks the checksum and compares the resulting text, addresses, graphics and hooks with the current sources.

The release was rebuilt on Windows with Python 3.14 and Pillow 13.0.0 and on Linux with Python 3.14 and Pillow 12.3.0. Both used openpyxl 3.1.5. The IPS and ROM matched byte for byte.

## Edit the translation

The working script is [build/user_edits.py](build/user_edits.py). It contains all five dictionaries needed by the build. Use the [v1.4 workbook](script/SuperLegendOfTheRiverKing_script_v1.4.xlsx) with its matching script or export a fresh one.

```sh
python3 build/script_io.py export out/edit.xlsx
# Save a copy of the workbook with edits to the yellow cells.
python3 build/script_io.py import out/edited.xlsx
python3 build/build_patch2.py
python3 tools/verify_release.py out/knt2_en.ips --compare out/knt2_en.sfc
```

- **Dialogue** has 511 editable entries. Keep the codes in braces. Line breaks scroll in pairs in regular messages. Most lines fit 23 characters, including the longest possible substitutions. Fixed layouts also depend on padding.
- **Names** has 281 category and Japanese-text pairs. Loach and Frog each have a shared spelling across two categories. Change both copies together. Edit the Uses rows here to change the last line of the Fishing Note.
- **Fish Notes** has 66 descriptions. The first line holds 22 cells and the next three each hold 27. Descriptions wrap automatically. The Japanese and the two Uses columns are references.
- **Short Names** has two rows per named catch. Supply the map name when the full name exceeds nine letters and the price name above 13. The creel reuses the price name above 16. Short names must be unique within each window. The importer associates both forms with their species if the full name changes.

Import checks the source revision, row identities, reference text, codes, graphics constraints and combined widths before replacing `user_edits.py`. Export a new workbook after a successful change. Workbooks from earlier releases need their edits transferred into a new export. The earlier drafts in `translations.py`, `tr_batch2.py`, `tr_batch3.py`, `fish_desc_en.py` and `zones_en.py` are historical.

Refresh the tracked references after a change. Adjust the workbook filename for the new release. Review the [series glossary](../../../docs/river-king/README.md) when changing terms.

```sh
python3 tools/export_script_csv.py
python3 build/script_io.py export script/SuperLegendOfTheRiverKing_script_v1.4.xlsx
python3 tools/glossary_gen.py
python3 tools/glossary_build.py
python3 tools/export_assets.py
```

## Play tests

Supply your own mainline Snes9x libretro library for your OS and Python architecture. The frame sequences were recorded on the 64-bit Windows build reporting `Snes9x 1.63 af870e0`. Input timing and fishing RNG can differ on other builds. The driver uses a private directory, volatile cartridge memory, silent audio callbacks and no display window. Screenshots are optional.

```sh
python3 tests/playtest.py --core /path/to/snes9x_libretro.so --suite full --screens out/screens
```

The default input is `out/knt2_en.ips`. Use `--patch ../patches/KawaNoNushiTsuri2_EN_v1.4.ips` to test the release instead. The `quest` and `postcard` suites use only controller inputs. The default `both` runs those two. The `full` suite also produces a Japanese save, lands a trout in the Japanese game and branches from local snapshots for the checks in [tests/staged.py](tests/staged.py). See the [audit](../docs/AUDIT.md) for the coverage and limits.

To compare v1.3.1, obtain its IPS from the previous revision and set `KNT2_REG_IPS` to that file. The regression simulator compares the first two rendered lines of each distinct entry. The upgrade test sends a postcard under v1.3.1 and opens both saves under the new patch.

```sh
export KNT2_REG_IPS='/path/to/KawaNoNushiTsuri2_EN_v1.3.1.ips'
python3 tools/regression.py
python3 tests/playtest.py --core /path/to/snes9x_libretro.so --suite upgrade --previous "$KNT2_REG_IPS"
```

## Release files

Update [hack.json](../hack.json) and [the player guide](../docs/PLAYER.txt) with the verified version and hashes. From a clean build run the following command.

```sh
python3 tools/package_release.py
```

This checks the game and metadata before writing the named IPS and ZIP under `out/`. Copy those two files to `../patches/` for a release. The archive contains only the IPS and `README.txt`. The date and member order are fixed. Different zlib builds can change the compressed byte stream. Compare the unzipped files. Never distribute the `.sfc`.

## Other tools

| Command | Purpose |
|---|---|
| `python3 tools/dump_script.py` | Dump the Japanese bank to `out/script.json` and `out/script_dump.txt` for comparison with `script/`. |
| `python3 tools/reinsert.py` | Reinsert all original strings and require a byte-identical round trip. |
| `python3 tools/sim.py` | Run the cartridge's dialogue renderer in the 65816 interpreter. |
| `python3 tools/dis65816.py <rom> <hex-offset> <count>` | Inspect cartridge instructions. |

See the [engine notes](../docs/ENGINE_NOTES.md) for the text encodings, graphics and memory layout. The source tables live in `tables/`. `data/` holds the original analysis, including Mesen-S memory captures. Keep the historical tools under `tools/experiments/` separate from the release workflow.
