# The Conveni 3: Corner the Market!

**English fan translation · 0.9.9-beta · PlayStation 2**

Run a chain of convenience stores in *The Conveni 3: Ano Machi o Dokusen seyo* (ザ・コンビニ3 ～あの町を独占せよ～). The translation keeps the word *conveni*, real chain and product names such as LAWSON and Karaage-kun, and prices in yen.

## Apply the patch

Use your own clean Japanese disc image (SLPM-62322). **Choose one patch** by the format of your input. Both produce a playable ISO. Start from the Japanese image even if you used an earlier beta.

| Input | Bytes | CRC32 | Download |
|---|---:|---|---|
| Redump BIN, MODE2/2352 | 750,753,696 | `2143FE1F` | [BIN patch](patches/Conveni3_EN_v0.9.9-beta_RedumpBin.xdelta) |
| ISO, 2048-byte sectors | 653,717,504 | `E2F31095` | [ISO patch](patches/Conveni3_EN_v0.9.9-beta_ISO.xdelta) |

The Redump filename is `Conveni 3, The - Ano Machi o Dokusen seyo (Japan).bin`. Check the SHA-1 if you are unsure which image you have.

| Image | SHA-1 |
|---|---|
| Japanese BIN | `597f58e9bef568d7ab07273210c625fd0252386d` |
| Japanese ISO | `4fa209d0a691238593adcd4738096c5bd7c5fdcd` |
| English ISO | `dc500bc275ec835f690a20bdfeb9b978f6fbe399` |

Use an xdelta3 patcher or run this command with the paths to your image and the matching patch. Choose a new output filename.

```sh
xdelta3 -d -B 1073741824 -s "your-image.bin" "patches/Conveni3_EN_v0.9.9-beta_RedumpBin.xdelta" "Conveni3-EN.iso"
```

For a clean ISO, use `your-image.iso` and `patches/Conveni3_EN_v0.9.9-beta_ISO.xdelta` in the same command. The English ISO is **656,054,272 bytes**, CRC32 `C1C35054`. Open the resulting ISO in PCSX2 or your usual loader.

## What changed in 0.9.9

The shop keeps its original signs on the title screen and in the background
of event pictures. The shaved ice stall has its red 氷 flag and syrup labels
again. Small sale placards and the lettering on the bins also match the
Japanese game. The subtitle, food counter names, advertising rates and
foreground notices such as JUST IN and SOLD OUT stay in English.

## Changes carried over from 0.9.8

- The name keyboard opens on the Latin alphabet. R1 and R2 move between character sets. The confirmation bar uses proportional lettering, including the choices for formatting and saving.
- Both tutorials keep the directions and the button prompt together. Dialogs such as the missing-license warning now show the lines that English spaces could hide.
- Phone messages wait for confirmation after you pick up. You can still miss a call. The Daily Report keeps word spacing when it combines lines.
- The Trophy Room header, previously missed shopper names, scenario text, staff histories, shelf labels and fixture descriptions received a second pass.
- English signs appear in 134 event images, on store fixtures, in the advertising menu and on ending screens. The store-hours editor shows 12 at midnight and noon.
- The map fits longer place names and prices. Funds keep all digits and commas, including very large negative balances.

## Saves and testing

Keep a backup of your memory card. A 0.9.7-beta campaign and a campaign saved during 0.9.8 testing both loaded after restarting PCSX2. The patch keeps the existing save ID and letter-pair codes. A save can contain its own copies of names, reports and scenario text, so an existing campaign can retain old wording. Start a new scenario to see all script changes.

In 0.9.9, a fresh PCSX2 campaign reached store setup, fixture selection,
staffing, opening day and the advertising menu. Twelve event illustrations
were selected directly in a test session to check the phone display.
The release checks compared the completed ISO with both the Japanese disc
and 0.9.8. Both xdelta inputs produced the same English ISO.

Testing for 0.9.8 used **PCSX2 2.8.2** and a separate virtual memory card. It covered starting a chain, formatting a test card, entering a name, hiring staff, opening a store, answering calls, viewing reports, saving and loading. Some less common screens were tested by selecting specific records or setting unlock flags in emulator memory. These checks do not represent a complete playthrough or testing on a physical PS2.

The Japanese series logo, some brand marks, decorative product packaging and the original Japanese input characters remain. A few long staff names use surnames or initials to fit beside the status icons. If you spot an untranslated message or a clipped line, the scenario, menu path, screenshot and version used to start the save are particularly useful.

## Build and audit

See the [build instructions](src/BUILD.md), [technical notes](docs/ENGINE_NOTES.md), [glossary](docs/glossary.md) and [development log](DEVLOG.md). The [earlier screenshots](docs/images/) document previous betas. The source includes the translation tables, font and artwork tools, disc builder, a layout preview and tests that read the finished ISO.

## Credits and license

The project lead chose the game and English title, supplied the disc, approved the glossary, playtested the betas and reported problems. Claude (Anthropic) carried out the original reverse engineering, tools and translation. Codex (OpenAI) assisted with the follow-up audits, translation edits, artwork, code fixes and testing. Tools include PCSX2, xdelta3 and Unicorn.

Project code, tools and documentation use the MIT license. Translation text and new art use CC BY 4.0. Inter, used for the speech-bubble lettering, is distributed under the [SIL Open Font License 1.1](src/tools/fonts/Inter-LICENSE.txt). Original game material, including the Japanese script and screenshots, remains the property of its rights holders. *The Conveni 3* © Hamster / Masterpiece. This is an unofficial fan project. Please distribute only the patches.

## Changelog

- **0.9.9-beta** (2026-12-28) — Restore the shop banners, ice stall, bins, sale placards and background detail in event artwork. Keep functional and story text in English.
- **0.9.8-beta** (2026-12-26) — Fix missing dialog lines, reports, button spacing and long amounts. Revise tutorials, scenario goals, names and event artwork. Add save compatibility checks and instruction tests.
- **0.9.7-beta** (2026-12-23) — Translate preset layout names, save title and fallback labels. Show 12 at noon and midnight.
- **0.9.6 beta:** Clerk career lines read "Moved to #2" and "Moved to Main (buyout)"; the Japanese ditto mark (〃) is gone.
- **0.9.5 beta:** Clerk Info age line is "22, M" so it fits; career line reads "Joined your Main".
- **0.9.4 beta:** Fixture details break between words; fixture names fixed; Edit Interior prices with commas; "Can't place" stamp; event tips wait for a button; scenario goals rewritten; encyclopedia answers rewrapped.
- **0.9.3 beta:** Tutorial bubbles rewrapped with a safer margin; map marker "1"; 4-store view tabs; "#2" style store names; "Cap"/"Pull" in Fixture Info; help bubbles pre-wrapped.
- **0.9.2 beta:** Main store map marker reads "Main".
- **0.9.1 beta:** Smoother speech-bubble lettering; tutorial wraps per bubble; owner name screen banner; 12 staff names shortened.
- **0.9 beta:** First public beta.
