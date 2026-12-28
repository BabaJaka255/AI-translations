# Legend of the River King CD

An English translation of *Kawa no Nushi Tsuri: Shizen-ha* (川のぬし釣り 自然派,
Pack-In-Video, 1992) for PC Engine CD-ROM². In this remake of the Famicom RPG,
a boy sets out to catch the River King and cure his little sister Kyoko.
The translation covers the story, shops, menus, battles, village signs, guide,
backup memory messages and ending.

![Glen and its English signs](docs/images/v1_glen.png)
![Bait and quantities](docs/images/v1_bait.png)

## Applying v1.0.1

1. Back up your original 30-track BIN/CUE set and any backup memory saves.
2. Apply **one** patch to a clean Japanese **Track 02**. Use the
   [xdelta patch](patches/KawaNoNushiTsuriShizenha_EN_v1.0.1.xdelta) with xdelta3
   or Delta Patcher, or the [IPS patch](patches/KawaNoNushiTsuriShizenha_EN_v1.0.1.ips)
   with an IPS patcher. Both produce identical data. Start from the original
   even if you already have v0.9.7.
3. In a copy of the disc folder, give the patched BIN the original Track 02
   filename so the CUE still finds it. Leave the CUE and all 29 audio tracks
   unchanged. Load the CUE from a cold boot. Choose **Resume** for an existing
   backup save. Old emulator states can retain old code and graphics.

| Track 02 | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| `Kawa no Nushitsuri - Shizen-ha (Japan) (Track 02).bin` | 7,832,160 | `269CFEAF` | `660c5950bf93a35a095b53116379b760875d07f3` |
| English v1.0.1 | 7,832,160 | `F1D4003C` | `fcb8fe2f7ee7959eb925cd6f9ffa1856b1bb52ae` |

The input is a raw Mode 1 track with 2,352-byte sectors and its original
pregap. The patch repairs the EDC and ECC of every changed sector. Verify the
output before burning or converting to CHD.

## What changed

- **Items and food work again.** The game identifies an item by the first
  tile in its name. Earlier English menus lost that information. The Key, Tub,
  Fireworks and Axe now trigger their intended actions. Choosing Bread consumes
  Bread and restores 5 HP. The inn and buyer display only the two choices
  you can actually select.
- **Names agree across the game.** The guide and catch messages have room
  for **Threespine Stickleback** and **Ninespine Stickleback**. Quest hints
  distinguish them. The command and shop labels now use names such as
  Compass, Creel and Paste Bait. The four-column food list shortens Rice
  Cake to Cake.
- **The Bay inn has its own English sign.** The small 氷 flag by the tackle
  shop keeps its original artwork in v1.0.1. Long opponent names wrap with
  their messages. The backup error screen displays both lines if a save is
  damaged.
- **The font fits in standard CD RAM.** The English patch no longer loads
  an extra font into Super CD-ROM² expansion RAM. The original boot code is
  intact.

![The English inn sign and original ice flag in the Bay](docs/images/v101_bay.png)
![Buying fish in Glen](docs/images/v1_buyer.png)
![Threespine Stickleback card with a test catch count](docs/images/v1_guide.png)

### Fixes to the Japanese game

- Sculpin, Ricefish and Threespine Stickleback earn quest credit even if
  the catch fills the last free slot in the creel.
- Fishing and battle EXP use the full original table from 5 to 110 max HP.
  Going from 57 to 58 max HP takes **4,654 total EXP**. The original lookup
  wrapped at 56 HP and required 50,001 EXP for that next step.
- On the title menu, a fresh Up or Down press moves the cursor on the next
  poll. Holding the button still repeats every 16 frames.

## Testing and limitations

A new game reached **THE END** in Beetle PCE on the Japanese Super System
Card 3.0. The [controller replay](src/tests/playthrough.txt) starts with empty
backup RAM. All 94 video checkpoints matched a cold run of the final IPS on a
silent disc with the original track lengths. Both runs used the same core.

The guide has 52 cards for 59 catch slots. Five bonus creatures, the River
Prawn and the River King have no card in the original. All 52 cards and ten
index pages were checked with controlled catch counts. A separate
[guide replay](src/tests/guide.txt) uses empty backup RAM. All 65 checkpoints
matched on Japanese 3.0 and US System Card 2.0 in both Beetle PCE and Beetle
SuperGrafx. A Japanese save loaded in English and returned to Japanese with
all 2,048 bytes intact.

**Physical hardware and System Card 1.0 remain untested.** The emulator can
expose extra RAM even with an older BIOS. The checks cover known text
references and graphics, one complete playthrough, and additional controlled
scenes. A rare scene outside that route could still reveal an issue.

## Translation and development

- [Rebuild and run the tests](src/BUILD.md)
- [Bilingual script](src/script/script.tsv) and [name tables](src/script/names.tsv)
- [Shared River King glossary](../../docs/river-king/README.md) and [sources](../../docs/river-king/SOURCES.md)
- [Engine notes](docs/ENGINE_NOTES.md) and [development history](DEVLOG.md)

The project's tester directed the translation, chose the English titles,
designed the logo and playtested earlier builds. Claude (Anthropic) created
the original translation and tools. OpenAI Codex revised the text, engine,
patches and tests for v1.0.1. The font is based on the public-domain X11
`koi8x16` font. Testing used Beetle PCE via libretro.

This is an unofficial fan translation. The game belongs to its rights
holders. Distribute the patches only. Project code, tools and documentation
are MIT licensed. Translation text and new art use CC BY 4.0. Original game
material in the research files remains the property of its rights holders.

## Changelog

- **1.0** (2026-12-27) — Restored item and food selection, corrected quest
  credit and EXP indexing, revised dialogue and names, widened the guide,
  translated the remaining known signs and removed the expansion RAM
  requirement. Fixed dropped title-menu inputs. Added controller replays
  and release checks.
- **0.9.7** (2026-12-23) — Keep the escape message on one line for all 25 animal names. Use Brown Bear for ひぐま, clarify the rod hint and enforce the five-cell name limit.
- **0.9.6:** Names follow the Super Legend of the River King glossary (v1.3): Masu Trout, Redspot Trout, Stone Moroko, Itomoroko and others in Title Case; Tanuki; cooking notes Arai, Kabayaki, Bottarga; paste bait.
- **0.9.5:** English fish names; village signs redrawn; dango banner.
- **0.9.4:** New title logo from the tester's design.
- **0.9.3:** English title logo.
- **0.9.2:** Consistency pass with the other series patches.
- **0.9.1:** Fixed the empty battle command menu, Japanese catch names, sign and banner text, and spacing.
- **0.9:** First test release.
