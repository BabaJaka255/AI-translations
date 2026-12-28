# Super Legend of the River King

**English patch v1.4** · Super Famicom · *Kawa no Nushi Tsuri 2* (1995)

Choose a member of a fishing family and follow the river from the mountain streams to the sea. Each character has a different reason to set out. Record your catches in the Fishing Note, exchange postcards and help the people you meet along the way.

[Download the patch and player guide](patches/SuperLegendOfTheRiverKing_v1.4.zip) · [IPS only](patches/KawaNoNushiTsuri2_EN_v1.4.ips) · [Player guide](docs/PLAYER.txt)

## Apply the patch

1. Use a fresh copy of `Kawa no Nushi Tsuri 2 (Japan).sfc` for every upgrade. Remove any 512-byte copier header first.
2. Apply the IPS with Floating IPS, Lunar IPS or Rom Patcher JS. Save the English game under a new name.
3. Check the result against the table. Back up existing in-game saves and resume through the title screen. Avoid loading emulator states made with a different version.

| File | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| Original Japanese | 1,572,864 | `716D3EFF` | `c2103dd94e2a1a65a495fc02adc2e7d040f31212` |
| English v1.4 | 2,097,152 | `092AF924` | `7fc7097bc7e9694389093fd4b08310573de196f0` |

## What's new in v1.4

- **Story.** Sanpei says goodbye before his trip. Nana remembers the fish her mother gave her to keep her healthy. The English speaker labels and personalities remain. The character screen shows the four family roles again.
- **Fishing Note.** Full headings fit, the red record stamp reads **BIG!**, and revised entries cover fish behavior, habitat and uses. The map labels, shop names and quest clues follow the [shared River King glossary](../../docs/river-king/README.md). Narrow windows use distinct short names.
- **Gameplay screens.** The creel leaves room for three-digit lengths. The competition boards show names, places and all six headings. The cave menu keeps its **Cave** label and complete border after returning from the Fishing Note. Five shop banners show skewers of dango, including the one at Lake. The Coast flag and the line swinging across the transparent catch window look as they do in the Japanese game.
- **Mail.** Postcards include the district, locality and complete sender name. Both quote keys and the fifth row work over the original postcard illustration. The Japanese postal symbol 〒 and the tiny 遊 above YOU on the original postmark were kept deliberately.
- **Names and saves.** The editor protects the equipped rod at the end of the eight-byte name. The English game recognizes the four default Japanese names and the secret name on old saves. Custom Japanese names can share byte values with English letters. Clear a custom name before switching alphabets. Existing player-written mail is not translated.

<details>
<summary>Optional starting bonus</summary>

Name the older brother **FishTaro** to unlock the stocked tackle box from the original game (つり太郎).

</details>

## Testing

The v1.4 emulator tests include a controller-only trip from an empty save through Taro's successful homecoming using the starting bonus, plus a separate five-line postcard sent between siblings across restarts. Additional tests set up individual situations in memory for all four characters, the giant eel ending, all 66 guide pages, 97 regional map selections, 72 named catches and the competition boards. The [audit record](docs/AUDIT.md) distinguishes these cases from uninterrupted play and documents the upgrade tests.

Snes9x was the main emulator for v1.4. Additional bsnes checks covered the opening, travel, a catch and postcard delivery. Earlier builds were tested in Mesen-S. Physical hardware, every possible dialogue branch and four independent playthroughs remain unverified.

## Translation resources

- [Build, edit and test](src/BUILD.md) · [Editable workbook](src/script/SuperLegendOfTheRiverKing_script_v1.4.xlsx)
- [Dialogue](src/script/strings.csv) · [Names](src/script/names.csv) · [Fishing Note and uses](src/script/fish_notes.csv)
- [Searchable game glossary](docs/glossary.html) · [CSV](docs/glossary.csv) · [Spreadsheet](docs/glossary.xlsx)
- [Engine notes](docs/ENGINE_NOTES.md) · [Development log](DEVLOG.md)

## Credits and rights

The project tester directed the translation, supplied Mesen-S screenshots and memory dumps, made the naming decisions, found the warp and bonus codes, edited the script and drew the title logo. Claude (Anthropic) reverse-engineered the game, wrote the original tools and patch, drafted the translation and created the other replacement art. Codex (OpenAI) assisted with the subsequent source review, translation revisions, graphics, code, cross-game glossary and emulator tests. The project owner chose to retain speaker labels, restore the Japanese story details and keep the original postmark.

Project code, tools and documentation are MIT licensed. Translation and new art are CC BY 4.0. The included X11 `koi8x16` and `koi5x8` bitmap fonts and DejaVu Sans Bold retain [their own terms](src/gfx/fonts/source/). Earlier kanji matching used Noto Sans CJK JP, which is not included.

*Kawa no Nushi Tsuri 2* © 1995 Pack-In-Video / Yuu Yuu. All original game material, including extracted text, graphics and dumps, belongs to its rights holders. This is an unofficial fan translation. Distribute the patch only.

## Changelog

- **1.4** (2026-12-27) — Story and terminology review, Fishing Note and window fixes, complete addresses, safer name editing, new workbook and reproducible tests.
- **1.3.1** (2026-12-23) — Corrected the SNES checksum, decoy fishing instructions, carp length and three guide entries.
- **1.3** — Translated the empty gear slots.
- **1.2** — Enabled the English bonus name and revised a villager's line.
- **1.1** — Added the tester's dialogue edits and fitted the ending letters to their postcard frames.
- **1.0** — First English release.
