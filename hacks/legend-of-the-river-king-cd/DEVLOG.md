# Development log: Legend of the River King CD

How the English patch for *Kawa no Nushi Tsuri: Shizen-ha* (PC Engine CD-ROM2, 1992) was made, in order. All dates are 2026. "The tester" is the human who started the project, made the naming and art calls, and playtested; "Claude" is the AI that did the hacking and translation. Addresses are in [docs/ENGINE_NOTES.md](docs/ENGINE_NOTES.md).

## Starting point (27 Oct)
After two Super Famicom patches in the series, the tester asked for "something new": the same franchise on "an entirely different platform", the PC Engine CD. Claude didn't recognise the title, so it asked for the exact game rather than guess. The tester named it: a remake of the Famicom original "with enhanced graphics, sound effects, and CD-quality music". They supplied the .cue and the Track 02 data .bin; tracks 3 to 30 are audio and weren't needed. The tester said to use System Card 3.0, "the bios my emulator seems to be using", and supplied it on request. No earlier translation was known.

## Phase 1: disc and engine
- **Disc tools.** Claude wrote helpers for the disc: cooked sector reads, the Mode 1 EDC/ECC rewrite (`tools/cdsector.py`), a HuC6280 disassembler and assembler, and a small CPU model.
- **Emulator.** Testing ran in Beetle PCE (libretro) on a test disc made from the real data track plus silent audio tracks (`tools/make_disc.py`).
- **Text format.** Text is little-endian Shift-JIS words ending in `0000`, drawn with the System Card's own 16x16 kanji font (EX_GETFNT). All data is stored twice on the disc, the second copy 1,478 sectors later, so every change is written to both.
- **Where the font goes.** The game's memory was nearly full. The easy home for an English font was the extra RAM that only System Card 3.0 has. Claude put this to the tester on a decision card, recommending 3.0, and the tester chose **"Require System Card 3.0"**. The font lives in bank `$68`.
- **The font.** An 8x16 font based on the X11 `koi8x16` font. Each 16-pixel kanji cell holds two letters, so a line fits 24 letters instead of 12.

## Phase 2: script and v0.9
- **Dump:** 516 strings (`tools/dump_script.py`).
- **Dialogue:** Claude translated the 284 dialogue strings (`tools/tr_main.py`, keyed by the Japanese). They fit the original boxes without layout changes.
- **Menus:** menus and status windows use a separate glyph list (`tools/tr_menus.py`). The title menu (Start / Resume / Guide) is sprites (`tools/title_sprites.py`).
- **Other text:** the backup-memory messages, and the fish guide with its names, labels and cooking notes (`tools/fish_guide.py`).
- **v0.9 test release:** the title logo was left in Japanese at first. The Item window, the ending and every guide page had not been seen.

## Phase 3: first playtest (v0.9.1)
The tester reported four problems:
- **Empty battle menu.** The three labels Fight / Eat / Run were in the patch's menu data, but Claude had taken them for unused placeholders and blanked them.
- **Caught fish in Japanese.** They come from a separate name list (`tools/catch_names.py`), which is now translated. The space before " landed!" was being dropped too.
- **Empty Specs box.** Traced: the game never prints text there. It is the same in Japanese, so it was left alone.
- **Signs and banner.** Redrawn: INN, ROD, a fish picture, DANGO. The plaques only hold 3 letters.

The tester confirmed: "These are all fixed!"

## Phase 4: consistency (v0.9.2)
The tester asked for "a pass over the script for consistency and sensible localization" across all the series patches. Claude:
- started a shared glossary ([docs/series_glossary.md](docs/series_glossary.md)), matching fish names and cooking terms to the Umi and Tsuri Tarou patches;
- fixed punctuation in short messages;
- kept Magnet / Sparks / Cake / Spud / Mint, because the item and food windows only hold 4 to 6 letters.

## Phase 5: title logo (v0.9.3, v0.9.4)
- **v0.9.3.** On a decision card the tester chose the title **"Legend of the River King CD"**. Claude drew a logo in the Sea King style, inside the 44 sprites the original logo used (`tools/logo.py`).
- **v0.9.4.** The tester then supplied their own mock-up ("See if you can't get this to fit on the title screen"). Claude scaled it to 200x60 in 43 sprites with 13 colours. The flame gradient bands a little, and the white outline blends into the clouds in places. The tester: "I think that's good!"

## Phase 6: English names and Umi-style signs (v0.9.5)
The tester asked:
- to "emphasize English names for fish and terminology where possible";
- for the signs to match the Umi patch;
- for a picture of a dango on the banner instead of the word.

Claude:
- reused Umi's plaque art (INN, hook, fish) (`tools/signs.py`);
- drew a three-ball dango skewer. The banner palette has no pink, so tan stands in for the pink ball;
- renamed romanised fish to English (Cherry trout, Ricefish, Amur stickleback...). Tanuki became "Raccoon", since "raccoon dog" doesn't fit 9 letters.

The thread ran out of attachment slots here and continued in a new one.

## Phase 7: series glossary (v0.9.6, 27 Oct)
The tester then supplied their *Super Legend of the River King* v1.3 glossary and asked that every patch follow it. That superseded part of v0.9.5:
- Title Case glossary names: Masu Trout, Redspot Trout, Stone Moroko, Itomoroko, Pike Gudgeon...
- **Tanuki** came back, reversing the earlier Raccoon change.
- Mt. Bat, Deer and Macaque.
- Arai, Kabayaki and Bottarga in the cooking notes; paste bait.

A rebuild of the v0.9.5 sources reproduced v0.9.5 exactly before the change, so the build is reproducible. **v0.9.6 has not been fully playtested.**

## Phase 8: publishing (21-22 Nov)
Published here; then the source, docs and this log were added. Both the IPS and the xdelta were rebuilt from this folder and matched byte for byte.

## How Claude worked
- **Wrote all the tooling:** the CPU model, the disassembler and assembler, the sector checksum code, the script dumper and checker, and the template, BAT and sprite renderers.
- **Checked its work:** screenshots from a fresh boot in Beetle PCE, and rebuilding the patch from source.
- **What it couldn't do itself:** get into fights or land catches quickly, play to the ending, or judge the art. The tester covered the fights and catches.

## Open questions before the v1.0 audit
- **The ending has never been seen on screen.**
- **System Card 1.0/2.0 is not supported.** It would need a smaller, compressed font in base memory.
- **Short menu words:** some stay short because the slots are tiny (Item window 6 letters, food window 4).

## v1.0 audit (27 Dec)

The earlier notes describe the builds available at the time. OpenAI Codex
audited v0.9.7 against the Japanese track and revised the translation and
engine in v1.0. The [engine notes](docs/ENGINE_NOTES.md) give the addresses
and checks for the new version.

### Following the text

The scan alone missed short strings and treated a few graphics as dialogue.
Following 482 immediate print sites per disc copy and checking the computed
tables separately made it possible to account for all 516 candidates. The
revised script distinguishes counters from normal attacks, uses the series
names and makes the quest requests more specific. A search of the separate
Bay tileset also turned up a second inn sign and a small ice flag.

The original guide used a narrow frame. Extending the frame rows and moving
the cursor and value fields left room for both full stickleback names. A
guide traversal seeded distinct numbers in the catch slots so an off-by-one
error would be visible. It also confirmed which guide entry belongs to
モロコ. The 52 illustrations were checked against Japanese captures.

![Full catch name and length](docs/images/v1_stickleback.png)
![The wide inn sign and ice flag in the Bay](docs/images/v1_bay.png)

### Why the item menu mattered

The translated labels looked fine even when the commands were broken.
The game compares the first visible tile with a set of IDs. In one test,
choosing Bun in v0.9.7 consumed Mint, the last food, and restored 60 HP.
The same position in v1.0 consumes Bread and restores 5 HP. The other
foods now take their proper inventory slots and heal for their own values.

![Glasses find paste bait in a shop](docs/images/v1_glasses.png)
![Bread consumed during the playthrough](docs/images/v1_bread.png)

The first tile now carries its original ID or an explicitly remapped ID.
After the fix, the playthrough could open the chest, launch the Tub, light
Fireworks and break the gate. Separate boundary tests reproduced two bugs
in the Japanese program. Filling the creel could skip quest credit and a wrapped
index broke the EXP table above 55 max HP. Both corrections are part of the
main patch, following the decisions made for the Famicom translation.

![Tub reward for the final-slot Ricefish](docs/images/v1_tub.png)

### Boot, backup memory and playback

Moving the opening text into the house overlay freed space for the English
font in ordinary CD RAM. The new build leaves the Japanese loaders alone.
The US 2.0 BIOS booted, entered gameplay and displayed all 52 guide cards
in Beetle PCE. The emulator still exposes expansion memory, so an original
CD-ROM² console would be a useful independent check.

A failed save checksum left an old area ID in work RAM. It caused the second
error line to overwrite the first on both the Japanese and English discs.
Clearing that scratch byte fixes the message on Resume and Guide. Tests
compared the whole backup RAM before and after the error.

In a separate test, the angler saved in the Bay with all three quest flags
set and 128 EXP. The Japanese disc, v0.9.7 and v1.0 each restored the 128
player bytes and wrote the same 2,048-byte backup after walking away and
saving again. The same test passed in v1.0 with the US 2.0 card.

The Japanese title checked the D-pad once every 16 frames. A short tap
could disappear even though the game had polled the controller. Fresh Up
and Down presses now use the next poll, with no change to the speed of a
held direction. The same [guide recording](src/tests/guide.txt) opened
every card and returned to the game on both BIOS versions in Beetle PCE
and Beetle SuperGrafx. After a full underwater demo, the English title
also reappeared and the guide opened again in Beetle PCE.

A route first completed using checkpoints did not replay reliably from a
cold boot. Short silent tracks changed CD seek timing, and restoring emulator
states during recording could change bite timing. The final recording used
the full disc layout and controller input from power-on. A second core was
used to try inputs without rewinding the recording. The published replay
requires no external states. See [the replay instructions](src/BUILD.md#optional-controller-replay)
and [input log](src/tests/playthrough.txt).

The run filled the fifth creel slot with the Sculpin in Glen and again
with the Ricefish in Mid. The villagers recognized both, and the Tub maker
handed over the Tub. The final route includes the Reel Rod chest, the
tanuki, the gate, a failed escape from a Scorpion and the return trip.
It reached the last screen at frame 354,907. The input log contains 94
video checkpoints.

<details>
<summary>The last catch and the ending</summary>

![Landing the River King](docs/images/v1_king.png)
![The final screen at home in Glen](docs/images/v1_end.png)

</details>

## v1.0.1 (28 Dec 2026)

The inn sign tells the player where to stay. The 氷 flag by the tackle
shop is part of the scenery. Version 1.0.1 keeps INN and restores the
two original flag tiles in both copies of the Bay tileset.

Relative to v1.0, only 25 data bytes per copy changed, all restored from
the Japanese disc. The rest of the difference is the sector error checking
and correction data. The IPS and xdelta patches produced the same Track 02.
The English script and name exports stayed byte-identical.

Frame 284357 is the only changed checkpoint in the 94-screen story replay.
Its 28 different pixels all fall inside the flag. The 65 guide checkpoints
still match on both tested cards and cores.

![Bay inn and original 氷 flag at frame 284357](docs/images/v101_bay.png)
