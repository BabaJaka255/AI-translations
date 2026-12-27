# Legend of the River King (Famicom)

English translation of *Kawa no Nushi Tsuri* (川のぬし釣り, Pack-In-Video, 1990), the first
River King fishing RPG. It covers the story, menus, town signs, shops, 59 catches and
22 battle opponents. The dialogue can use both rows of the original text box.

![Title screen](docs/images/title_en.png) ![First town](docs/images/town.png)

## Applying v1.1

Apply [KawaNoNushiTsuri_FC_EN_v1.1.bps](patches/KawaNoNushiTsuri_FC_EN_v1.1.bps)
to a **clean Japanese dump** with Rom Patcher JS, Floating IPS or beat. Start the
result in a mapper 4 (MMC3) emulator. To continue a previous game, use your password.
Save states depend on the exact ROM version.

| File | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| `Kawa no Nushi Tsuri (Japan).nes` with its 16-byte header | 262,160 | `4F5C3D34` | `8ad15b4d26610d164f19754e15f9afb8c1804796` |
| English v1.1 | 393,232 | `ADDB1A97` | `2b71f2c865926ca2ce2b4a6238124aa81b61bb92` |

A headerless dump with CRC32 `F4E5DF0E` needs the [matching header](src/BUILD.md#input)
before patching. Applying v1.1 on top of another translation will fail the source check.

## What's changed

- Reworked the dialogue, including quest hints, shop transactions and the ending.
  The [local glossary](docs/glossary.md) lists the names used for all 81 catches and opponents.
  The villager wants a **threespine stickleback**. A ninespine stickleback is a different catch.
- The bait list leaves room for a star and both digits of the quantity. Compact lettering
  fits names such as **Stream Bug**, **King Hook**, **King Bait** and **Sweet Potato**.
  **Creel** is consistent across the command, shop and dialogue.
- Fixed the HP display after eating and at 100–109 HP. Moved the inn and fish buyer's
  Yes/No prompt below the command heading.
- The dangling hook and bait no longer cover the first line of a message when
  you face south on the island.
- Protected the English text reader if a video interrupt switches banks partway
  through a message or an opponent's name.

![Bait recommendations and counts](docs/images/bait.png) ![Reeling in a trout](docs/images/reel.png)

Two bugs from the Japanese game are also fixed in this patch.

- **Last creel slot.** Black bass, gold crucian carp and threespine stickleback now count
  toward their quests even when the catch fills the creel. The fish and the full notice remain.
- **Experience above 55 max HP.** Both fishing and battles now read the original EXP tables
  correctly all the way to 110 HP. For example, 57 to 58 max HP takes **4,654 total EXP**.
  The patch leaves the rewards, thresholds, cap and password format intact.

![A black bass fills the fifth slot](docs/images/last_slot.png) ![Selling the catch](docs/images/fish_buyer.png)

## Testing

A [recorded controller run](src/tests/playthrough.txt) goes from power-on through all
five areas, lands the River King and returns home for the ending. It includes a black
bass in the last slot and the subsequent map reward. It reached THE END in FCEUmm,
Nestopia and Mesen. The replay needs no save states, RAM edits or
modified encounters. See the [test instructions](src/BUILD.md#tests)
for the cores and checkpoints. **Hardware testing is still open.**

The run reached 129 of the 317 script entries. The [optional FCEUmm checks](src/BUILD.md#checking-every-event-message)
cover the other 188 with prepared scenarios. They check the printed text and
the pixels on screen. They also exercise all 22 opponents and all 177 fishing
outcomes. Separate tests checked high-level rewards and password compatibility
between the Japanese game, v1.0.1 and v1.1. Two Japanese strings without known readers remain
in the original data. Both duplicate messages seen in English. The
[engine notes](docs/ENGINE_NOTES.md) identify the offsets and limits of the search.

## Source and credits

- [Build and tests](src/BUILD.md) · [Bilingual script](src/script/script.tsv) · [Development log](DEVLOG.md)
- [Famicom names](docs/glossary.md) · [Shared River King glossary](../../docs/river-king/README.md)
- The project lead directed the translation, supplied the final title logo and chose to
  include both gameplay corrections. Claude (Anthropic) built the original translation,
  engine hooks, font, signs and tools. Codex (OpenAI) assisted with the v1.0.1 and v1.1
  reviews, script revision, fixes and tests.
- Thanks to Disconnected Translations (v0.15, 1999) and Pikachumanson (v0.91, 2013).
  This independent translation uses none of their files.
- Code, tools and documentation created for this project are MIT licensed.
  Translation text and new art are CC BY 4.0. Original game © 1990 Pack-In-Video.
  Extracted game material belongs to its rights holders. This is an unofficial fan translation.

## History

- **1.1** (2026-12-27) — Revised script, names and menus, two original-game fixes,
  controller replay and a smaller BPS.
- **1.0.1** (2026-12-23) — Polished six ending lines, checked translation IDs and
  preserved the pause before THE END.
- **1.0** (2026-11-22) — First release.
