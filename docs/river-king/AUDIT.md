# Fishing patch terminology audit

[Shared glossary](README.md) · [Evidence](SOURCES.md) · [Game rules](usage.tsv) · [Map abbreviations](map_names.tsv)

The table and initial checks below record the patches at `c572bf0`. They preserve the original terminology proposals and one separate map-rendering defect. Regenerate the review TSV to see the current state.

**Famicom v1.1 follow-up.** All 59 catches and 22 opponents now use the preferred terms. The six FC review flags in the initial table are resolved. See the [Famicom glossary](../../hacks/legend-of-the-river-king-famicom/docs/glossary.md) for the two sticklebacks, the coastal メゴチ and the short menu labels.

## What the reference games cover

Among the nine River King and Sea King projects, **128 of 238 distinct primary catch names** have a matching Japanese key in at least one of the four reference tables. The DS contributes 66, including 24 missing from the three older tables. The prototype contributes an independent English reading for 67 catches that also occur in R2. A matching name can still hide a different species, stage or gameplay use.

**PC Engine CD v1.0 follow-up.** The original 12 review flags are resolved. The live check now includes all 25 battle animals, bringing the CD total to 172 labels. Of the 59 catch slots, 52 have guide cards. モロコ shares the イトモロコ counter. River Prawn is measured and sold but has no guide card. See the [CD engine notes](../../hacks/legend-of-the-river-king-cd/docs/ENGINE_NOTES.md).

**Super River King v1.4 follow-up.** All 21 original review flags are resolved. The live comparison now includes 303 labels. Of these, 301 match the preferred form, with two accepted variants, **Maggots** and **Alpine**. All 72 map names match, including Lakeweed for ワタカ. The six areas and nine postcard addresses are indexed separately. See the [game’s test record](../../hacks/super-legend-of-the-river-king/docs/AUDIT.md) for the 97 regional selections and the differences between the guide, price and creel windows.

The current series review has 3,555 occurrences. Of these, 3,014 are preferred and 317 are accepted variants, leaving 224 occurrences across 109 entries to review. The new readings of 両手投げ竿 and 金アミ identify two more differences in Hidden Lands. The table below preserves the original baseline.

Counts under R1, R2, SEA and DS are overlaps with each reference's catch table. The columns overlap with each other. “Names” counts distinct primary glossary keys within a game, excluding separate aliases. “Labels” includes all selected categories, repeated slots and alternate fields. “Review” is the number of those labels that differ from the proposed name and alternatives. It includes terminology choices, screen constraints and possible errors.

| Code | Project | Names | R1 | R2 | SEA | DS | Labels | Review |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| FC | [Famicom](../../hacks/legend-of-the-river-king-famicom/README.md) | 59 | 33 | 37 | 12 | 46 | 81 | 6 |
| CD | [Shizen-ha](../../hacks/legend-of-the-river-king-cd/README.md) | 60 | 34 | 38 | 12 | 47 | 147 | 12 |
| SR | [Super River King](../../hacks/super-legend-of-the-river-king/README.md) | 72 | 39 | 45 | 16 | 56 | 271 | 21 |
| AC3 | [Advance Collection, Kawa 3](../../hacks/legend-of-the-river-king-advance-collection/README.md) | 40 | 40 | 40 | 10 | 39 | 115 | 15 |
| AC4 | [Advance Collection, Kawa 4](../../hacks/legend-of-the-river-king-advance-collection/README.md) | 104 | 40 | 104 | 67 | 42 | 446 | 36 |
| RK3 | [River King 3, Kawa 5](../../hacks/legend-of-the-river-king-3/README.md) | 49 | 13 | 17 | 6 | 25 | 135 | 1 |
| HL | [Hidden Lands](../../hacks/legend-of-the-river-king-hidden-lands/README.md) | 72 | 39 | 45 | 16 | 56 | 375 | 15 |
| 64 | [River King 64](../../hacks/river-king-64/README.md) | 142 | 39 | 94 | 65 | 56 | 963 | 58 |
| SS | [Super Sea King](../../hacks/super-legend-of-the-sea-king/README.md) | 109 | 0 | 54 | 54 | 2 | 382 | 38 |
| TI | [Treasure Island](../../hacks/legend-of-the-sea-king-treasure-island/README.md) | 96 | 0 | 54 | 54 | 2 | 392 | 39 |
| TT | [Tsuri Tarou](../../hacks/tsuri-tarou-english/README.md) | 15 | 15 | 15 | 5 | 14 | 45 | 0 |
| FT | [Fune Tarou](../../hacks/fune-tarou/README.md) | 53 | 0 | 26 | 26 | 0 | 106 | 14 |
| ISO | [Rock Fishing](../../hacks/iso-tsuri-ritouhen/README.md) | 20 | 0 | 14 | 14 | 0 | 40 | 6 |

The last three games are comparisons with independent styles. Across the 13 contexts there are 3,498 label occurrences. Of these, 2,862 match the preferred wording and 375 use an alternative. That leaves **261 occurrences across 111 entries** to consider, including 20 occurrences in the comparison games. Regenerate the review TSV after edits. Do not treat these numbers as a translation accuracy score.

## First checks by project

Paths below start in the game's `src/` directory. Use the project's `BUILD.md` and update any generated exports after editing the real inputs.

| Project | Where to start | Check in play |
|---|---|---|
| FC | `tools/knt_names.py` and `tools/knt_windows.py` | Distinguish the two sticklebacks and the gudgeons. Check the tiny menus before changing abbreviations. |
| CD | `tools/fish_guide.py`, `catch_names.py`, `tr_menus.py` and `tr_main.py` | Both inventory and shop now say Compass. Messages 51–54 describe its needle. The cave hint and both duplicate-item warnings name the compass. Glen, High, Mid, Low and Bay match the guide. |
| SR | `build/user_edits.py` or the workbook exported by `build/script_io.py` | This file includes both short-name tables. Update the note, gear, quest hints, board titles and addresses together. Run `tools/export_script_csv.py` before regenerating the comparison. |
| AC3 | `tools/tr_g3_*.py`, `menus.py` and `g3*.py` | Test the axe exchange, the sister's quest, both lakes, the container-full prompt and the complete Raise Mode flow. |
| AC4 | `tools/tr_g4_*.py`, `g4win.py` and `g4memo.py` | Test the Slender Gudgeon request, both attractants, the three legendary catches, and the map sequence. Preserve the existing Blackfish and Eagle fixes. |
| RK3 | `text/ui_en.txt`, `text/script_en_*.txt` and `tools/maplabels.py` | `ui120` says Red Salmon for ベニザケ. Consider Sockeye Salmon. Check the guide and the actual window, and keep the game's G currency. |
| HL | `text/en_*.txt` | Compare fish 797, 803 and 836 with SR. Check 両手投げ竿 and 金アミ in context. Check the Ayu decoy, rod descriptions and the related event. Do not infer a missing fish from the blank entry 847. |
| 64 | `script/*.json`, `tools/maplabel.py` and the rendered note pages | Use the JSON records the build consumes. The earlier name batch under `script/tr/` omits 15 slots, including Ayu. The regular Japanese Lates is `system_0487`. It is already translated. |
| SS | `build/tr_names.py`, the rest of `build/tr_*.py` and `build/map_labels.py` | Check each knifejaw and filefish pair on the map. Keep alias slots separate. Check fish 101, bait or tackle hints and the グレ hook. |
| TI | `text/en_740.txt`, other `text/en_*.txt` and `tools/labels.py` | Address the map issue below before judging names. Review メジナ 828, hook 656 and prompts 452, 462, 465, 470, 473, 475 and 476 together. |
| TT / FT / ISO | `tools/insert_menus.py` in TT, `script/lists.json` in FT, `script/tables.json` in ISO | TT has three labels per catch. FT and ISO each have two. Distinguish shortened list names from headings and check signs or record pages before adopting any shared term. |

### The two Advance stories

For Kawa 3, change the **pair** of quest names at `g3_1d1ba` and `g3_1d1e3` along with `g3_1e1a5` and `g3_1e1ab`. Search both “Biwa gudgeon” and “itomoroko”. Recheck the indefinite article when “an itomoroko” becomes “a slender gudgeon”. For Ayu, `g3_1e17f` is the catch name and `g3_1cca5` starts a run of references in dialogue. A title screen can still say River King when a character asks about the Guardian.

Kawa 4 uses the same fish at `g4_10aac` and `g4_10b6e`. The Arowana request uses イトモロコ at `g4_15baf` and `g4_15c7c`. The second game has different story terminology and its own map. Keep its two attractant items, its three legendary catch IDs and its two jewel slots separate. Check speaker tags and dialogue together if adopting Zeus.

## Map checks

The original 36 proposed map changes across 325 slots are down to 26 after the SR review. These are tracked on the primary label rows in `map_status`, separately from ordinary wording differences in `status`. The `snes_name` and `fishery` columns give the forms for the constrained lists. The [map checker](map_labels.py) reads the font and width constants from the checked-in sources. It tests the proposed label for each primary catch and rejects collisions between distinct base names. An abbreviation never changes the full guide entry. The source patches still need their own short-name dictionaries updated when adopting a change.

| Map | Checked | What mattered |
|---|---:|---|
| Super River King | 72 slots, 9 cells | W.Gdgon, S.Gdgon and T.Gdgon distinguish Willow, Slender and Topmouth Gudgeon. Full names can use 22 cells in dialogue. The guide has a proportional 128-pixel title. The fishery fits 13 letters. The creel switches to the price label above 16. |
| Super Sea King | 109 slots, 10 cells | 107 distinct current tags. Filefish currently serves both fish 23 and 34. Beakfish serves both 12 and 15. Using H.Filefish / Filefish and Sp.Knifejw / Knifejaw gives 109 distinct labels. |
| River King 64 | 144 slots, 64 pixels | The widest proposed tag measures 63 pixels. The engine removes an initial `Big ` before applying its short-name lookup. The current Big Yellowtail then matches Yellowtail. Use Medium Yellowtail with map tag Md. Yellowtail. |

The N64 comparison includes both Rainbow Trout slots and both Porcupinefish slots. Its 142 different headwords include 16 large forms. The 126 distinct proposed map tags keep the existing convention of sharing a tag between size variants of the same fish. The Super Sea King primary names also fit its 18-letter source limit. These measurements check the names only. They cannot guarantee guide wrapping, text insertion space, screen placement or gameplay.

### Treasure Island v1.0.1 — twelve missed map tags

The [atlas builder](../../hacks/legend-of-the-sea-king-treasure-island/src/tools/labels.py) scans the first 97 records. There are actually **111 slots, 99 named records and 97 distinct primary string IDs**. Two pairs of records share a name pointer, to string 808 or 819. String IDs 803 and 804 also have identical Japanese spelling. That leaves 96 distinct primary glossary keys. The count of unique strings is unsafe as a loop bound.

A static check applied the published patch to the documented Japanese input and verified the [published patched image SHA-1](../../hacks/legend-of-the-sea-king-treasure-island/src/BUILD.md). Read the table at `0x800E4CF8` in `SLPS_021.72` with stride 52. The name pointer is at +28, the alternate at +32, and the three atlas coordinates are at +48. On the Japanese disc, resolve the pointers against `out/script_jp.json` before assigning the English labels.

- The released scan reaches 87 named records. Slots **98–102 and 104–110** correspond to strings **825–836** and retain their old rectangle coordinates.
- Eleven of those rectangles overlap a different English label in image 0 of `COMM.TIM`. For example, slot 101 samples the Whiting rectangle. Slot 110, Anglerfish, samples only palette index 0 at x 224, y 144, width 32, height 8.
- In an isolated test using the original executable and atlas, scanning all 111 slots placed all 99 names with disjoint rectangles. The test checked output sizes, coordinates and decoded pixels against each rendered name. Both the full proposal and a compact set with a 14-character target packed successfully. The 14-character target was a test choice. The actual window limit needs separate verification.

Before a patch release, drive the scan from the actual table span, skip unnamed slots, check newly occupied atlas space in other screens, and test the map after catching the affected fish. No PlayStation runtime result is implied by this test.
