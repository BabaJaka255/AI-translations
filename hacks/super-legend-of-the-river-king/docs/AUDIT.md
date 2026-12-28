# Super Legend of the River King · v1.4 audit

27 December 2026 · Super Famicom · [Installation](../README.md) · [Reproduction commands](../src/BUILD.md) · [Engine notes](ENGINE_NOTES.md)

The review started from an unheadered Japanese image and the published v1.3.1 IPS. Rebuilding that version reproduced the earlier patch before any changes were evaluated. The test inputs, tools and editable translation live under [src](../src/). Supply your own game image and emulator core.

| Image | Bytes | CRC32 | Cartridge checksum |
|---|---:|---|---|
| Japanese source | 1,572,864 | `716D3EFF` | — |
| English v1.3.1 | 2,097,152 | `04B90269` | `75E8` |
| English v1.4 | 2,097,152 | `092AF924` | `24A8` |

## Translation findings

The new English changes 217 of 511 editable script entries, 60 of 66 Fishing Note descriptions and 45 of 279 shared name and Uses keys. Some edits change spacing or line breaks. The counts compare the two English sources, with name keys paired by their original cartridge locations.

| Evidence | Earlier result | v1.4 |
|---|---|---|
| Sanpei, message 23, しばらくは会えなくなるな | Sanpei expects news of his success to arrive first. | “Guess we won't see each other for a while.” He still wants to be the first to land the fish. |
| Nana, message 39, 食べると 病気をしない | Nana fell ill at nine and needed a cure. | Her mother caught the fish to keep her healthy. Nana says she has never been ill since. |
| Gifts, messages 222–225 | Four different Japanese endings shared one English line. | Each relative speaks in character. The actual dispatch order is 222, 223, 225, 224. |
| 金アミ, messages 173, 321, 323 | Gold Net | Wire Net. The player scoops up insects and debris in the shallows. |
| 両手投げ竿 | Shore Casting Rod | Two-Handed Casting Rod. The inserted name still fits before punctuation. |
| つけやき・淡白 | Tsukeyaki, paste | The preparation and mild taste are separate points. |
| ハリヨ and トミヨ | Stickleback and Ninespine | Threespine Stickleback and Ninespine Stickleback. The creel distinguishes Threespine and Ninespine. |
| メゴチ | Flathead | Dragonet. The Fishing Note describes the small downward-facing mouth and bottom habitat. |
| シビ | Shibi | Shibi Hook preserves the pattern name and identifies the item. |
| Contest messages 273–280 | The shortened instructions left out material rules. | The judge explains the best five, smaller entries, fee, prize and release of the measured fish. |

The project owner chose to keep the English speaker labels and voices while restoring the story. The small 遊 over YOU on delivered mail is retained as a maker's mark. The two 128-byte rows at ROM `0x3AC80` and `0x3AD80` match the Japanese artwork exactly. The postal symbol 〒 is also intentional.

The [series evidence notes](../../../docs/river-king/SOURCES.md) distinguish official terminology from contextual choices. Of 303 current SR labels, 301 use the preferred form. **Maggots** is a supply of bait, and **Alpine** fits the area label. All 72 current map labels agree with the shared table. The [game glossary](glossary.html) groups the 65 fish separately from the River Prawn, which also has a guide page. Six further catches have names without pages. Scientific identifications inherited from the older glossary are reference material.

## Coverage and technical findings

- **Japanese decoding.** Corrected 38 kanji readings and identified single-byte glyphs U, L, M, H and ォ. The changes affect 96 locations representing 76 distinct texts outside the main dialogue. A zero can be part of a kanji pair. Walking over both bytes of `E1 00` keeps the rest of the Starry Flounder description after 化. Repacking the Japanese script reproduces the original bytes up to ROM `0x2F379`.
- **Pointers.** 537 script pointers share 526 unique entries. There are 511 editable English strings. The remaining 15 are one family-role graphic, six keyboard sources and eight bare substitutions. The [script export](../src/script/strings.csv) identifies each. Together with 426 name and Uses locations and 66 descriptions, the verifier reads back 1,003 translated lookups. It checks both short-name tables, the guide headings, ranking titles, role art, record stamp, original source bank, cartridge identity, interrupt vectors and selected hook bytes.
- **Rendering.** The old/new simulator executed all 526 distinct entries. The first two rendered lines differed in 212. Later scrolling lines, graphics and message contexts need separate checks. The builder checks complete text with current substitution widths, including names up to eight characters, and rejects unsupported codes, missing rows or mismatched fixed layouts.
- **Graphics.** The review included a visual sweep of 329 candidate compressed blocks and uncompressed sheets. Direct play exposed a missed red 大物 graphic and a stale 山上湖 label after leaving the guide inside a cave. The new stamp reads BIG! Closing the guide now restores Cave and leaving it restores Coast. The missing 48 pixels above Cave now match the adjacent border. The illustration under the keyboard, the postal mark and the tiny maker’s mark are preserved.
- **Town signs.** The Lake banner beside the tackle shop still read だんご in v1.3.1. The lettering and shadow share one colour, so matching one variant by palette missed it. The build now checks every set, including the skewer tips in Creek and Plains. Both tiles of the original 氷 flag at Coast are untouched. The reviewed Coast screen matches v1.3.1 pixel for pixel. Across all six field tilesets, only seven Lake banner tiles and one skewer tip each in Creek and Plains differ from v1.3.1. No shop stock changed. All 18 plaques and the remaining scenery were compared with the previous English build.
- **Window layout.** The old heading code used a Japanese glyph count to center English names. The new 128-pixel strips fit the full names. The map, fishery and creel have limits of nine, thirteen and sixteen cells. There are 46 map abbreviations, 19 price abbreviations and eight creel fallbacks. The map changes display placement only. The ranking boards no longer show suffix fragments such as “1nk” or clip Shinkichi and White Crucian Carp Contest.
- **Catch presentation.** In a fresh Japanese game, the line on a 23 cm trout crossed the top border and the lettering as the fish swung. Side-by-side checks of Threespine Stickleback, Masu Salmon and Japanese Lates in the Japanese game and v1.3.1 showed the same layering. An earlier v1.4 draft moved the window below the fish and changed the animation. Those edits were removed. The patch verifier checks the original map and catch routines byte for byte. For the staged 150 cm Japanese Lates, the Japanese animation was one frame ahead at the same test input count. After aligning the swing, all nine sampled frames matched outside the lettering, including the line, fish, water and frame.
- **Input and mail.** A mixed Japanese and English name could write a terminator over the rod at `$0874`. The editor now checks bytes as well as encoding. Postcards use the district and locality, restore the full sender, provide quote keys, support the last row and place the keys over the original illustrated background. Each event letter owns a full 160-byte record.

## What was played

[tests/playtest.py](../src/tests/playtest.py) applies the supplied IPS in memory. The main tests used the 64-bit Windows Snes9x libretro build reporting `1.63 af870e0`. Its SHA-256 was `b599c26e9b65239317417a2783db15f71fa133e49a04f608599fca96347bab75`. Other builds can sample inputs or choose fish at different frames.

| Controller-only replay | Checks |
|---|---|
| [Taro](../src/tests/quest.txt) | 117,864 frames and 177 checkpoints, including position, HP, money, catches, equipment and story flags. Starts with an empty save and types the original game's English bonus name **FishTaro**. |
| [Postcard](../src/tests/postcard.txt) | 20,584 frames and 12 checkpoints. Save both siblings, send 140 characters, restart with only the cartridge save, then read the entire message as Kyoko. |

<details>
<summary>Taro's route and results</summary>

The replay earned a 2 cm Threespine Stickleback, traded it for the washtub, caught a 57 cm Masu Salmon and fed the bear. It reached the cow, canoe, waterfall, fireworks, fox and shrine events, then the coast. With a Two-Handed Casting Rod and Frog, Taro landed a 150 cm Japanese Lates. Releasing it emptied the creel and retained quest credit. Taro returned home and regained control with the return flag set. The three real entries were opened in the Fishing Note. This route used the native starting bonus and no warp or memory edits.

</details>

**Second emulator.** Additional local checks used bsnes 115. A brief input pause was needed after leaving home. HP differed by one at an intermediate walking checkpoint and matched again at the next one. The same route reached the mountain lake. A different fish bit there. Landing a 15 cm Dark Sleeper and keeping it exercised the original catch layout with the English message and creel. A separate full 140-character postcard reached Kyoko through restarts. These checks did not repeat the entire quest in bsnes.

A separate spot check with Kyoko used ordinary starting gear through Creek. After restoring the catch screen, a recorded input sequence diverged at a wild encounter. Adjusting the controller timing and replaying from the start reached the shop again. An 18 cm Dark Sleeper and an 11 cm Dark Chub sold for 50 yen together. When Dark Chub was set as the featured fish in a copy of the same position, the offer and payment rose to 125 yen. This run ended at the shop. An earlier development run with Kyoko reached Lake and exposed the missed banner.

## Additional tests

[Staged checks](../src/tests/staged.py) branch from private emulator snapshots. They set up records, catches, stock, competition entries or event flags where necessary. The cartridge performs the subsequent rendering and decisions. They do not contribute to either controller replay.

| Area | Result |
|---|---|
| Town signs | Compared all six decompressed sets against video memory. Checked five banner silhouettes at the recorded town stops. Changed the arrival position at Coast to inspect the original flag. Checked both Coast flag tiles against the original. |
| Food | Read both rows on screen for Hinomaru Bento and grilled Threespine Stickleback. The latter fills both 23-cell rows including the period. |
| Sales | Checked the regular and featured offers at Stream, an accepted sale, an empty creel, the reduced next price and the effect of declining. |
| Four openings | Matched every scrolling pair of lines against the English source with the four default names. |
| Cave | Checked all 92 pixels of the top border on entry, after closing the guide and after leaving the cave. |
| Name and postcard keys | Exercised all 110 name cells and 50 cells in each of three postcard modes. Checked the original 2,048-byte background map in each mode, fixed keys, quotes, spaces, deletion, 8- and 140-character limits and mixed encodings. |
| Addresses | Checked both directions across six regions, all four scripted postcards and their senders, the full text and unchanged postmark. |
| Equipment | Compared ROD, FLOAT, HOOK and SINKER with the actual slot pixels. The NONE graphic is in the fly shop. Choosing no tail charged 10 yen for the other parts. |
| Family gifts | Matched four speaker lines and verified that the recipient had the rod after reloading the sibling's save. |
| Fishing Note | Opened all 66 pages and compared heading pixels, complete Info and Uses text. Artificial 250 cm records force the stamp. Opened all 97 regional selections and checked label tiles and the selected species. |
| Catch results | Staged all 72 named catches at their species maximum. Read the underlying text from video memory. Checked the moving line and transparent window over 65 frames each for three English catches and the Japanese trout. Read back 66 length screens, 72 price names and 72 creel entries. |
| Rankings | Tested six boards with three score arrangements each. Verified the six titles, headings, five NPC names per board and the player's place. |
| Competition | Entered one, three, six and nine White Crucian Carp. The game measures and releases up to five longest fish. It collects available funds when the entrant is short and awards 1,000 yen to the winner. The patch describes those rules and preserves them. |

<details>
<summary>Quest conditions and endings</summary>

The keep and release tests used the final reel movement for each target. Taro's Japanese Lates and Kyoko's Bitterling count even on release. Yuzo's Catfish and Noriko's Carp must be kept, as must the Giant Eel for the doctor. Separate branches brought each successful character home and returned control. The doctor branch consumed the Giant Eel, displayed “The End” and returned to play with the final flag set.

</details>

## Saves, packaging and remaining limits

- A save created in the Japanese game loaded with the expected original name bytes and displayed Taro. All four default names and the effect of changing the selection on SRAM were checked against the Japanese game. The renderer also recognizes the original bonus name. Some custom kana names and ASCII share byte values with no encoding flag. Clear the complete name before changing alphabets. Player-written mail from the Japanese version is not converted.
- The upgrade test generated a two-character save in v1.3.1 and read both characters and the delivered 140-character message under v1.4. Canceling erase with B or accepting the default No left all 8,192 bytes intact. Confirming erase on the disposable first file restored its default name and left the sibling's record intact across a restart.
- The Windows and Linux builds produced the same 264,440-byte IPS, SHA-256 `483364fd5b86879068c8a1db29ebfec889e76a7272f1a8fc874f5c39c6333092`. Standard IPS runs encode repeated bytes and explicitly initialize the full expansion. The ZIP contains only the IPS and player guide. An offline run of the repository's browser patcher rejected a corrupted input and produced an exact match on the correct file.
- The reference tests cover one successful continuous route using the native starting bonus. Four separate unassisted playthroughs, all possible event orderings, real hardware and every historical custom save remain unverified. The graphics review and pointer counts cannot prove every possible screen is free of untranslated text.
