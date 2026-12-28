# Hamster Club

[Download the v0.14.1 English patch](patches/HamsterClub_EN_v0.14.1.bps) for *Hamster Club* (ハムスター倶楽部, Jorudan, 1999). This is a test build for both the original Game Boy and Game Boy Color.

## How to play

1. Start with your own unmodified Japanese game, even if you have played an earlier English version. Keep a backup of your battery save.
2. Apply `HamsterClub_EN_v0.14.1.bps` to a copy using Floating IPS, beat or Rom Patcher JS. BPS checks the source checksum.
3. Open the resulting 4 MiB game in your emulator or on a compatible flash cart. The extra space holds the English text. Use the game's Save and Continue features when changing versions. An emulator save state can contain old script addresses.

| File | Bytes | CRC32 | SHA-1 |
|---|---:|---|---|
| *Hamster Club (Japan)*, no copier header | 2,097,152 | `8A4D86A0` | `6ab81c4dec3263502a1781b600218285836c5302` |
| v0.14.1 English | 4,194,304 | `F43B1560` | `167c606a37bcc413f131d6af761e3807f660a53f` |

The cartridge title is `HAMSTERCLUBAJNJ`. The source checksums are from the project lead's dump.

## Translation

- The story, shop conversations, weekly events, care menus, reports, training, schedules, hamster status and lineage are in English.
- You can name yourself, your hamsters and their cages. Choose *-san*, *-kun*, *-chan* or no honorific. The game stores eight letters per name. Josephine appears as **Josefine** in the contest list, and Oscar-kun becomes **Oscar** in the name box.
- All eight contests have English titles, help, commentary and results. For the player-controlled Monkey Bars event, tap **B on the left** and **A on the right** in time with the gauge. In Wheel Race, tap **A or B** to run.
- Learn at least one trick before entering the Lovely Contest or Pretty Cup. Leapfrog results show the full distance in meters, such as `0.7667 m`.
- The artwork includes separate title screens for both systems, care and story illustrations, contest signs, animated trick lettering and Game Boy Printer pictures. The overturned ice cream cup in trick 44 keeps its original バニラ label on screen and on paper.
- For a link check, place one hamster in the breeding cage in each game. Connect the two games and have **one player** press A.

## Testing and limits

Rebuilding v0.14.1 from the supplied inputs and regenerating the artwork from scratch produced the same BPS. The emulator checks covered both display modes, all 16 contest entries, 88 tricks and 88 simulated printer pictures. Comparing the captures with v0.14 showed changes only in trick 44 and its print. Timing and English reactions match v0.14.

The wider v0.14 tests also covered the following.

- Fresh games in PyBoy covered both display modes, name entry, shopping, feeding, cleaning, weekly progression, learning tricks, illness, death, adopting a replacement and continuing from a battery save. mGBA and SameBoy also loaded a save from this test. A v0.13 battery save with a custom cage name continued in both display modes. Names already stored in a save are unchanged.
- Separate emulator tests used controlled starting states and RAM changes to check rare messages, birth, old age, all 26 shop and gift name templates, nine weights, the food menu and all eight contests in both cups through results and the return to the room. All 88 trick animations returned to judging.
- Two linked SameBoy instances exercised the friendship and fighting outcomes. A simulated printer checked all 88 pictures, including the 23 that have no lettering, three ink levels and a disconnected-printer error.

**Still unverified** are a complete playthrough of every story branch, all ranks and results, a physical cartridge or flash cart, a real link cable and a real printer. Several sound effects have very little space and use short English equivalents. If you spot a problem, a screenshot and the week, menu or trick name will help locate it.

## Source and credits

See [build and test instructions](src/BUILD.md), [engine notes](docs/ENGINE_NOTES.md), [glossary](docs/glossary.md), [character voices](docs/characters.md) and the [development log](DEVLOG.md).

The human project lead chose the game, supplied the dump, approved the glossary and voices, made wording decisions and reported bugs. Claude (Anthropic) did the original reverse engineering, code, translation and lettering. OpenAI Codex handled the follow-up audits, script revisions, additional artwork and regression tests. Tools include the bundled `rhtk`, Pillow, PyBoy, SameBoy and mGBA.

Code, tools and documentation made for this project are MIT licensed. Translation text and new art are CC BY 4.0. Extracted game material remains the property of the rights holders. *Hamster Club* © 1999 Jorudan / Medetai / Aoba Shuppan. This is an unofficial fan translation. Please distribute the patch only.

## Changelog

- **0.14.1** (2026-12-28) — Restored the original lettering on the ice cream cup in four poses and the printer picture. Kept the English reactions.
- **0.14** (2026-12-26) — Restored missing names, weight and old-age text, revised dialogue and contest controls, moved the blinking prompt clear of text, and fixed stock and printer labels. Localized the monochrome title, additional story and contest artwork, missed animation poses and 65 printer pictures. Added build, gameplay, screen, trick and printer checks.
- **0.13** (2026-12-23) — Standardized LookBean and CuteBean in events, inventory and shop lists. SilkBean affects coat quality.
- **0.12** — Redrew the color title, boot and copyright art, weekly event banners and labels, cough marks and lettering in 60 tricks.
- **0.11** — Translated the vacuum accident, adjusted result boxes, standardized the four sports labels and renamed the shop treatment option Heal.
- **0.10** — Corrected event names, contestant lines, scoring, result boards and the Pretty Cup farewell.
- **0.9** — First complete test build.
