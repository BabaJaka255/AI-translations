# Tsuri Tarou (English)
An English translation of *Tsuri Tarou* (Super Famicom), a river-fishing game. The patch translates the title and file select, the name and date entry (with an English letter keyboard), the opening and end-of-day story pages, the map labels, all 15 fishing-spot signs, the SELECT fish list and records screen, and the Erase Data prompt. Names follow the same glossary as the *Super Legend of the River King* patch (River King, Masu Trout, White Crucian). The original Japanese title logo is kept on purpose.

## Base game
- Platform: Super Famicom / SNES
- Required file: `Tsuri Tarou (Japan).sfc` (No-Intro)
- Size / header: 1,048,576 bytes (8 Mbit), no copier header
- CRC32: `BBBFF8D8` / SHA-1: `4cb107cbef4fa5907ed0f2123de7a475bad7aa34`
- Patched result: 2,097,152 bytes. CRC32: `971B0456` / SHA-1: `a8f1d991aabcb68ff4eb9ac4734c29118f4a785d`

## How to apply
1. Get `patches/TsuriTarou_EN_v0.9.2.ips`.
2. Apply it to a copy of the ROM with Flips (Floating IPS), Lunar IPS or Rom Patcher JS.
3. If your file is 1,049,088 bytes it has a 512-byte copier header. Remove the header first.

The patched ROM grows to 2 MB (16 Mbit).

## Status and testing
Version 0.9.2 (test release).

Snes9x showed all 15 signs, all 15 records headers and all five story pages using temporary RAM changes. A v0.9.1 save loaded, the erase prompt displayed and choosing No preserved the save. The ending was selected directly.

- **Emulator:** the tester played v0.9 in their emulator and reported no problems. Claude checked the signs, the opening page and the menus in snes9x (stable-retro).
- **Not tested on real hardware.**

Known issues:
- Story pages can't show the digit 0 (that tile is the blank on those screens). The current text doesn't need it.
- The 8x8 font raises the tails of g, j, p, q and y, so they can look a little like 9.
- The records screen draws the fish name with a very short screen blank. A one-frame flicker there is possible.

## Build on this
For comparison with the fishing series, see the [shared River King glossary](../../docs/river-king/README.md) (TT). This game keeps its own terminology.

- [src/BUILD.md](src/BUILD.md): how to rebuild the patch from your own copy of the game. The build was verified byte for byte against the published patch.
- [docs/ENGINE_NOTES.md](docs/ENGINE_NOTES.md): how the game stores its text, fonts and graphics, with addresses and hooks.
- `src/script/script.tsv`: the whole script, Japanese next to English, one row per string.
- [DEVLOG.md](DEVLOG.md): how the patch was made, what was tested, and what went wrong along the way.

## About AI use
This project was made with substantial help from Claude (Anthropic). Claude did the reverse engineering of the text and graphics engine, all of the ROM-hacking code (relocated text, English keyboard, 8x16 sign letters), and the whole translation.

The human tester directed the project, chose the names and English titles, playtested the builds in emulators and reported bugs with screenshots.

## License
Code, tools and docs made for this project: MIT. Translation text and new art: CC BY 4.0. Extracted game material (the Japanese script dumps, tables and graphics in `src/`) remains the property of its rights holders and is included for research and modding.

## Credits
- Testing and direction: the project's tester
- Translation and ROM hacking: Claude (Anthropic)
- Original game: *Tsuri Tarou* (Super Famicom). This is an unofficial fan translation. Please distribute the patch, not patched ROMs.
- Tools: snes9x through stable-retro (testing). Everything else, including the English pixel font, was written for this project.

## Changelog
- **0.9.2** (2026-12-23) — Clarify four fishing signs and the ending. Validate the base ROM and require all five story pages.
- **0.9.1:** Terms follow the series glossary: River King, Masu Trout, White Crucian (W.Crucian in the fish list), paste bait, "Got" on the records screen, and the hero is Taro.
- **0.9:** First test release.
