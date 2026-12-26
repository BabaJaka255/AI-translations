# 7 Blades for PlayStation 2

| Edition | What you need | Download |
| --- | --- | --- |
| **European game at 60 Hz, RC6** | Original European and Japanese ISOs, Python 3.10 or newer, 5 GB free | [Two-disc patcher ZIP](https://raw.githubusercontent.com/BabaJaka255/AI-translations/main/hacks/7-blades/patches/7-Blades-60Hz-RC6.zip) |
| English on the Japanese game, 2026-11-10 | Original Japanese ISO and xdelta3 | [English xdelta](patches/7Blades_EN_test-2026-11-10.xdelta) |

Choose one edition. Both produce a single playable ISO. Always start with clean disc images unless [upgrading an earlier 60 Hz build](src/README.md#upgrade-rc3n-rc4-or-rc5).

## European game at 60 Hz

RC6 keeps Konami’s European gameplay, balance, stage effects and English, French and German text. It runs at the NTSC field rate with about 30 gameplay updates per second and 448 active lines in 480i. The patcher combines video and audio from all 94 Japanese movies with the European level data embedded in those files. The Japanese movies can differ visually from the European ones. In-game weapon calligraphy stays as shipped.

1. Extract the [RC6 ZIP](patches/7-Blades-60Hz-RC6.zip) and open a terminal in the folder containing `patch.py`. It uses only the Python standard library.
2. Substitute your paths below, in **Europe, Japan, output** order. Pick a new output name. On macOS or Linux use `python3`. On Windows check `py -3 --version` and select a newer interpreter if needed, for example `py -3.14`.

```powershell
py -3 patch.py build "Europe.iso" "Japan.iso" "7 Blades 60Hz.iso"
py -3 patch.py verify "7 Blades 60Hz.iso"
```

3. Boot the new image with video mode unforced. Use 4:3 and normal speed. Start from a cold boot when switching versions. Old emulator states can restore old instructions and disc offsets.

| Original input | Bytes | SHA-1 |
| --- | ---: | --- |
| Europe SLES-50109 | 4,628,742,144 | `1919d69221124fd5e89a90481290b8b980547d56` |
| Japan SLPM-65008 | 4,596,269,056 | `faa45d3fa1d382b6f78ad31463981382885f24c4` |

The builder checks both discs before writing, verifies all 155 files and checks the final SHA-256 automatically. The separate `verify` command is useful after copying the image.

| File | SHA-256 |
| --- | --- |
| RC6 patcher ZIP | `15e02e756ef30cc82a0e0a18bcd9736bc48ab9c3c033eb4a28a6a62ae7a3f013` |
| RC6 ISO, 4,656,926,720 bytes | `2686a5990bf08f21fe4f4ff0f67e0c2d1f52e1a164298cb4eaa298a55894b4b0` |

**Testing.** The project lead confirmed that RC5 passed the Street 1 explosions on a US PS2 over UDPFS. The defeat counter was visible and the katana special looked clean. RC6 changes the order of three instructions so a movie subtitle packet reaches memory before the display interrupt sees its address. RC6 has passed the automated and emulator checks. An RC6 console run and complete playthroughs remain unverified.

[Release guide and upgrades](src/README.md) · [Build instructions](src/BUILD.md) · [Test results](src/TESTING.md) · [Hardware audit](src/HARDWARE.md) · [Development log](DEVLOG.md)

The project lead supplied both discs, directed the conversion and tested on hardware. OpenAI Codex developed the conversion, patcher and tests using the existing project toolkit. The downloadable ZIP contains source, manifests, documentation and test measurements. You supply the game data.

---

## English on the Japanese disc

The notes below cover the separate November 2026 English patch and its Japanese game engine.

An English patch for the Japanese release of *7 Blades* (セブンブレイズ, Konami, PS2, SLPM-65008). It keeps the Japanese game and its 60 Hz program, and brings over the English text and assets of the official European release (SLES-50109). The English script is the European one, unchanged; nothing was retranslated. The European code was not run or converted: its subtitle engine and a few features were rebuilt for the Japanese program.

English in this build:
- movie subtitles (the European subtitle engine, rebuilt for the Japanese program);
- tutorial, item, weapon and food text, mission hints, character and enemy names;
- title screen, character select, item screen, game over, save and load screens, map labels, status popups and the kill counter, with the European English images and layouts;
- options screens (from the title and in game), with button prompts that follow the Japanese controls (Circle = confirm, Cross = back);
- new English for the three items the European release left in Japanese: 七支砲 Seven-Branch Cannon, 金丹 Elixir, 扇子 Folding fan.

European extras added to the Japanese program:
- the European sword trails, including Gokuu's glow and blue sparks;
- the European pressure-sensitive attacks for Gokuu and Yuri: how hard you press the attack button sets the strength (a hard press gives 1.5x damage, longer reach and the glowing trail; a light press does half damage). This needs a DualShock 2; emulator keyboard bindings usually count every press as hard.

## Base game
- Platform: PlayStation 2 (DVD, SLPM-65008)
- Required file: 7 Blades (Japan) SLPM-65008 disc image (.iso). Not yet compared against Redump.
- Size / header: 4,596,269,056 bytes, 2048-byte sectors
- CRC32: `CC8D415A` / SHA-1: `faa45d3fa1d382b6f78ad31463981382885f24c4`
- Patched result: 4,599,506,944 bytes. CRC32: `5395EE5E` / SHA-1: `96474e2e3c1ecd752c4dd192d7e721d73f9ae4ea`

## How to apply
Use xdelta UI, Delta Patcher, or the command line:
```
xdelta3 -d -B 1073741824 -s "7 Blades (Japan) SLPM-65008.iso" 7Blades_EN_test-2026-11-10.xdelta "7 Blades (English).iso"
```
Play the result in PCSX2 or with your usual loader.

## Status and testing
**Test build** of 2026-11-10 (`en-test`), not a finished release.

- **Emulator:** tested in PCSX2: movie subtitles, the tutorial, item and save/load screens, options screens, and the pressure attacks (glow and sparks seen). Yuri's pressure moves were not reached by hand.
- **Real hardware:** the project lead ran an earlier test build on a real PS2 (Neutrino loader, network streaming) and confirmed the movie subtitles work after a fix for garbled subtitles. This exact build, with the options screens and swapped button prompts, has not been run on hardware.
- **Not played start to finish.**
- The patch was re-applied to a clean copy of the disc image before publishing and gives the result hashes above.

Known issues:
- HUD weapon names stay in kanji (the European release shows these in kanji too).

## Build on this
Source is in [`src/`](src/BUILD.md): the C code added to the Japanese program (subtitle engine, text renderer, sword effects, pressure attacks), every build and analysis tool, the `rhtk` toolkit, the European subtitle script dump and the European font texture. Building needs your own copies of **both** discs. The build is **not yet verified byte for byte**, because the Japanese disc image wasn't available when this source was published; the first two build steps were rerun from a clean copy without errors. Addresses, formats and every hook are in [`docs/ENGINE_NOTES.md`](docs/ENGINE_NOTES.md), and the full story (including a wrong turn) in [`DEVLOG.md`](DEVLOG.md).

## About AI use
This project was made with substantial help from Claude (Anthropic). Claude did the reverse engineering of both releases, rebuilt the European subtitle engine, text renderer, sword effects and pressure attacks as new code for the Japanese program, moved the European English text and images onto the Japanese disc, and wrote the three missing item names. The human project lead chose the project and its rules (build on the Japanese program, keep the European English as is), supplied their own disc images, compared screens against the European release and tested on a real PS2.

## License
Code, tools and docs made for this project: MIT. New English text (three item names): CC BY 4.0. The English script, font and images come from the official European release and, like all extracted game material here, remain the property of their rights holders; they are included for research and modding.

## Credits
- Direction, comparison and hardware testing: the project lead
- Porting and hacking: Claude (Anthropic)
- Tools: PCSX2, GCC (mips64el cross), capstone, Ghidra, unicorn, xdelta3
- English script and assets: from the official European release of *7 Blades*
- Original game: *7 Blades* © 2000 Konami. This is an unofficial fan patch. Please share the patch, not the game.

## Changelog
- **en-test 2026-11-10:** First published test build: subtitles, in-game text and screens with the European layouts and sizes, options screens, Japanese-style button prompts, European sword trails and pressure-sensitive attacks.
