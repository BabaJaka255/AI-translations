# Building Hamster Club v0.14.1

All commands run from this `src` folder. The repository contains the build inputs and the project's `rhtk` toolkit. Supply your own Japanese dump in `rom/original.gbc`. Keep your game and saves outside version control.

| Required input | Value |
|---|---|
| Game | Hamster Club (Japan), GB/GBC, `HAMSTERCLUBAJNJ` |
| Size | 2,097,152 bytes without a copier header |
| CRC32 | `8A4D86A0` |
| SHA-1 | `6ab81c4dec3263502a1781b600218285836c5302` |

## Build and verify

Use Python 3.10 or newer and Pillow. The release was checked with Python 3.14 and Pillow 13. The optional disassembler, DS and Unity packages in `toolkit/requirements.txt` aren't needed here.

```sh
python3 -m pip install "Pillow>=10"
sh toolkit/rhtk.sh qa
sh toolkit/rhtk.sh build
python3 tools/check_english.py ../patches/HamsterClub_EN_v0.14.1.bps
```

PowerShell equivalent, in the same folder

```powershell
py -3 -m pip install "Pillow>=10"
$env:PYTHONPATH = (Resolve-Path ./toolkit).Path
py -3 -m rhtk qa
py -3 -m rhtk build
py -3 tools/check_english.py ../patches/HamsterClub_EN_v0.14.1.bps
```

When testing a deliberate change, omit the last argument to `check_english.py`. Otherwise it also requires byte equality with v0.14.1.

| Output | Bytes | SHA-1 |
|---|---:|---|
| `build/hamster-club-gbc-en.gbc` | 4,194,304 | `167c606a37bcc413f131d6af761e3807f660a53f` |
| `build/hamster-club-gbc-en.bps` | 109,647 | `1a3819b3cbe26245032c8472bd04e4d804146683` |

The game CRC32 is `F43B1560`. Header checksum `34` and global checksum `6FB4` are hexadecimal. The toolkit inserts the script and PNGs, applies all nine IPS overlays in `project.json` order, fixes the checksums and creates the distributable BPS.

- QA should report zero errors. The two placeholder warnings are literal question marks in both languages, in `events_0178` and `tricks_0040`.
- `racehelp_0028` is an empty spacer. `inline0f_0047` supplies a single space after the cage's food separator. The generic QA count excludes these two fields. The final check rejects any other blank English field.
- `check_english.py` re-extracts the original script, checks all 1,242 records, follows branches with maximum-length names, verifies relocation and return addresses, and checks 166 direct text loads, layout patches, cartridge checksums and BPS application. It compares the backgrounds and printer label for trick 44 with the Japanese cartridge. Other lettering inside images still requires visual review.

## Optional emulator tests

The tests use PyBoy 2.9.1 with a null window and sound disabled. They use in-memory games and saves. Omit `--captures` to skip image output.

```sh
python3 -m pip install "pyboy==2.9.1"
python3 tools/check_play.py --captures build/play
python3 tools/check_screens.py --results --captures build/screens
python3 tools/check_tricks.py --captures build/tricks
python3 tools/check_prints.py --captures build/prints
```

- `check_play.py` starts from empty battery RAM, selects Shigechi, buys supplies, advances the calendar, accepts a replacement hamster, saves, restarts and selects Continue. It uses buttons only. Use `--model dmg` or `--model cgb` to restrict it to one system. Changes to dialogue pagination or the emulator can require new input timing.
- `check_screens.py` uses the existing Pretty Cup room fixture and controlled RAM to reach 110 screens. It checks the dialogue prompt, old age, birth, weights, food stock, hidden sound test, shop and gift defaults, and both sets of contest banners and help pages. The optional `--results` flag plays all 16 entries through to the room and checks prize text and Leapfrog distances. This adds eight prize captures for a total of 118.
- `check_tricks.py` selects each trick in Pretty Cup and samples 1,600 frames without skipping. It checks the number of distinct visible frames per trick and the return to judging. Use `--only 25 44 56` for selected tricks. The contact sheets and `frames.json` let you review individual poses. Matching counts alone cannot verify the lettering.
- `check_prints.py` simulates printer replies, checks packet order, lengths, settings, checksums, margins and picture data, and saves previews from the actual transmitted bytes. A physical printer may differ in timing and ink density.

## Regenerating inputs

The normal build uses the checked-in inputs. For a full regeneration, install the emulator dependency first. Run these commands in order, then build and verify again. They overwrite edited images, generated tables, event JSON and IPS inputs. Preserve any manual edits first.

```sh
python3 tools/make_jp_tbl.py tables/jp.tbl
python3 tools/hc_tr.py script/events_en.txt
python3 tools/make_font.py
python3 tools/make_keyboard.py
python3 tools/make_homemenu.py
python3 tools/make_hacks.py
python3 tools/make_roomlabels.py
python3 tools/make_banners.py
python3 tools/make_contest.py
python3 tools/make_art.py
python3 tools/make_scenes.py
python3 tools/make_animations.py
python3 tools/make_prints.py
```

The reference build regenerated all 73 edited art sheets from the original game, existing rips and included states, without a prebuilt English game or separate boot states. Indexed pixels and the built patch are the comparison targets. PNG encoding and text line endings can vary across systems.

### Editing the script

- `script/<block>.json` stores the ID, original ROM offset and size, pointers, Japanese, English and notes. In ordinary blocks edit `en` and `notes`. Check the box limits in `project.json`.
- Edit story text in `script/events_en.txt` and run `tools/hc_tr.py`. Preserve IDs and dynamic name slots. IDs 0068, 0070 and 0421 are retired. The script format and menu syntax are documented at the top of the tool.
- `<br>` starts a new line, `<clr>` clears the box, `<wait>` pauses for input, and `<name NN>` inserts a name or cage list. The story box has 18 columns and two lines. Keep a two-column menu label within eight characters.

### Editing the art

- `gfx/orig/art/README.md` is the initial sheet inventory. `gfx/edit/` contains indexed English artwork. `gfx/demo/` holds early lettering comparisons. `gfx/states/` contains PyBoy fixtures for the art and QA tools.
- `make_art.py` reads the original sheets and reconstructs tile layouts. Give it an item name such as `trick04` to update one drawing. `make_scenes.py` uses the English font and color title as well as original maps.
- Rerun `make_animations.py` after editing trick PNGs. It builds its delta against the game **with the English trick sheets already inserted**. `make_prints.py` redraws the separate 128 × 128 printer pictures.
- See [engine notes](../docs/ENGINE_NOTES.md) for cartridge addresses and layouts. `tools/textscan.py` and `data/text-candidates.txt` are discovery aids. Byte patterns alone cannot establish translation coverage.
