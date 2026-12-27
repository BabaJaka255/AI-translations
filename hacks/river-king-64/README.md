# River King 64 (Nushi Tsuri 64, English)
English translation of *Nushi Tsuri 64* (ぬし釣り64, Victor Interactive Software, 1998), the
Nintendo 64 entry in the Kawa no Nushi Tsuri series, known in English as Legend of the River King. A family
of six goes after the River King that is shaking their valley: you fish rivers, lakes and the coast, catch
bugs, pick flowers, meet wild animals, cook, enter tournaments and fill four field notes. The game was never
released outside Japan and had no English patch.

Everything a player reads is in English:
- all 4,436 strings: story, townspeople, shops, tournaments, the newspaper, tips and system messages;
- the Fishing, Bug, Animal and Plant Notes, with descriptions, map tags and season icons;
- menus, the status panel, item and tackle lists, shop receipts and the fish tank;
- name entry with a Latin keyboard, character select and the tournament record boards;
- graphics with lettering: the title logo, the newspaper masthead, 47 roof signs and banners outdoors, shop
  interiors, the invitation, a letter, the report card and four postcards.

Honorifics (-san, -kun, -chan) are kept. Fish and item names follow the other River King and Sea King
patches in this repository. A few things stay Japanese on purpose: a shrine banner, a postmark, two New Year
seals and a paper fan.

![Title screen](docs/images/title.png)

![The Japanese logo and the English one](docs/images/logo_before_after.png)

![Selling fish at the fishery](docs/images/fish_sale_receipt.png)
![Items window](docs/images/items_window.png)

![Fishing News](docs/images/newspaper.png)

![Animal Note: the four population states](docs/images/animal_note.png)

![Outdoor signs, Japanese and English side by side](docs/images/outdoor_signs.png)

## Base game
- Platform: Nintendo 64
- Required file: `Nushi Zuri 64 (Japan) (Rev 1).z64` (No-Intro name; big-endian `.z64`)
- Size / header: 16,777,216 bytes, no header
- CRC32: `16414AE4` / SHA-1: `a33d47bf0007467c7380c9a37d9a0c30abc67df5`
- Patched result CRC32: `9A706B1A` / SHA-1: `805d4e5f4691c4018adaf60672c0471456060af4` (same size)

Rev 0 of the game (CRC32 `A6800EC0`) is not supported.

## How to apply
Apply `patches/river-king-64-v1.0.1.bps` with Floating IPS (Flips), beat or Rom Patcher JS. BPS checks the
input and refuses a wrong file. If your dump is a `.v64` or `.n64` file, convert it to `.z64` byte order
first (the file must start with `80 37 12 40`).

The patched ROM is the same size, keeps the CIC 6102 checksum valid and runs on a real console from a flash
cart. Start a new file: saves from the Japanese game were not tested, and names typed in kana will not
read correctly.

## Status and testing
Version 1.0.1.

All 4,436 script entries passed ROM checks. This revision has no new hardware or emulator playtest. The testing below covers v1.0 and earlier builds.


**On real hardware:** the project lead tested three builds on a Nintendo 64 with an EverDrive 64 X7 and
reported faults after the first two rounds (listed in `DEVLOG.md`). After the third round, on the build
before v1.0, the report was that every screen checked looked good. Version 1.0 differs from that build
by one change, the population words on the Animal and Plant Note pages (Declining / Stable / Thriving /
Outbreak), which was tested in an emulator only.

**In an emulator** (mupen64plus, driven by scripts) these were seen on screen: the intro to the field, the
field and status menus, the Items window with every item's name and help line, all four notes (lists, area
pages, detail pages), the fish tank menus and lists, the title screen, character select, name entry, the
tournament boards, the fish shop price board, selling fish at the fishery (receipt and Yes/No), the creel
list, all 20 building labels, an animal encounter, the newspaper, and casting a line.

**Not seen on screen by anyone during development, as far as recorded:**
- a fish bite and the fishing fight HUD (casting worked, no bite came in the emulator);
- a receipt in a shop that sells (tackle shop, grocer) and the inn's dialogue;
- the Bug Cage and Flower Basket lists with entries, and season icons on a real Bug Note entry;
- the letter, invitation, report card and postcards inside their scenes (they were checked as pictures);
- tournaments in play and most of the story past the opening.

The text for all of these is placed and uses the same drawing paths as the screens above, but a full
playthrough has not been done. Expect that some lines read oddly in context or fit their box badly.

Known issues:
- Labels the game draws in a fixed number of cells are squeezed to fit, so some look narrow. "Length" on the
  Animal Note page is one of them.
- The name-entry cursor can stop on two blank keys where the dakuten marks were.
- The glossary was never formally reviewed line by line by a second person.

## Build on this
For new translation work, see the [shared River King glossary](../../docs/river-king/README.md) (64). The guide separates current patch labels from recommendations.

`src/BUILD.md` rebuilds the patch from your ROM with one command (Python 3 with Pillow, NumPy and SciPy, and
a MIPS GCC). The build was checked byte for byte against the published BPS.

- `docs/ENGINE_NOTES.md`: ROM and overlay map, text encoding, the two text routines and the engine that
  replaces them, compression formats, HUD and note screen formats, hooks, RAM variables and methods.
- `src/script/`: every string in Japanese and English, with offsets, limits and notes.
- `src/engine/`: the C text engine. `src/tools/`: the build and the graphics tools.
- `docs/glossary.md`, `docs/characters.md`: terms, names and voices.
- `DEVLOG.md`: how the patch was made, what went wrong and who decided what.

## About AI use
This project was made with substantial help from Claude (Anthropic). Claude did the following:
- reverse-engineered the game (overlays, text routines, compression, HUD and note screen formats);
- built the kanji table and dumped the script;
- wrote the whole English translation, the glossary and the character notes;
- wrote the C text engine, the build and every tool here;
- drew the English lettering and graphics in code, including the title logo;
- tested in an emulator with scripted inputs and memory pokes.

The project lead chose the game, supplied the ROM, set the translation policy and the title, tested each
build on a real console, reported what was wrong, and decided when it was done.

## License
Code, tools and docs made for this project: MIT. Translation text and new art: CC BY 4.0. Extracted game
material remains the property of its rights holders and is included for research and modding.

Font sources:
- Shinonome 8x16 (`src/engine/font/shnm8x16r.bdf`, the base of the dialogue font): public domain.

The romhack toolkit in `src/toolkit/` is MIT.

## Credits
- Translation, ROM hacking, tools and graphics: Claude (Anthropic), with the project lead.
- Fish, bait and item names follow the River King and Sea King patches in this repository.
- LZHUF is the format by Haruyasu Yoshizaki and Haruhiko Okumura; the codec here was written for this project.
- Tools: Python, Pillow, NumPy, SciPy, GCC for MIPS, mupen64plus (testing), Capstone (disassembly),
  UNFLoader (uploading to the flash cart), and the included rhtk toolkit (checksum and BPS).
- Original game © 1998 Victor Interactive Software. Unofficial fan translation.

## Changelog
- **1.0.1** (2026-12-23) — Correct fish size limits, seven-herb quest messages and inn greetings. Stop incomplete BPS builds.
- 1.0 (2026-11-29): first release.
