# Development log: River King 64

How this patch was made, in order, including what went wrong. "The project lead" is the person who ran the
project; "Claude" is the AI model (Anthropic) that did the hands-on work in chat sessions with a Linux
sandbox. Dates are UTC.

## Starting point (2026-11-22)
- The game: *Nushi Tsuri 64* (Victor Interactive Software, 1998), the Nintendo 64 entry of the Kawa no Nushi
  Tsuri series. The project lead is translating every game in the series that has no full English patch;
  this one had no English patch and no public technical notes that we found.
- The request was a complete translation: glossary first, Japanese culture respected (honorifics kept),
  and names shared with the other River King and Sea King patches in this repository.
- The project lead supplied both revisions of the ROM from their own collection. Rev 1 was chosen as the
  target; Rev 0 has its code at other addresses.

## Phase 1: taking the ROM apart (2026-11-22)
- **Layout.** The boot segment loads at RAM = ROM + 0x7FFFF400 and loads overlays with one routine
  (0x80000578). Scanning for its calls gave the overlay map. The code is unoptimised C, with every local on
  the stack, which made it easy to read and patch.
- **Text.** There is no compression on text. One byte is a kana or symbol; 0xF0-0xF5 plus a byte is one of
  1,292 kanji. The fonts are 1bpp 16x16.
- **Kanji table.** The kanji order matches no standard, so the table was built by rendering every glyph,
  running OCR (tesseract), matching against reference fonts, and then looking at contact sheets of every
  glyph. A dictionary pass over the decoded script then caught ten look-alike mistakes. Two single-kanji
  entries in the working script still disagree with the table (a hand-typed 槍 where the table says 檜).
- **Finding strings.** Strings are reached by lui/addiu pairs in their own segment, so the dumper scans
  code for pairs that point at valid text and records every reference. A filter marks code bytes that only
  look like text as `SKIP`. The first dump had 4,190 strings.
- **How text is drawn.** Only two routines turn strings into glyph cells: 0x8003E508 for labels and
  0x8003E838 for message windows. That decided the design.

## Phase 2: the engine and the first translation (2026-11-22)
- **Design.** Each Japanese string is replaced in place by a 3-byte token plus the end byte, so every copy,
  concatenation and template in the game keeps working. The English lives in unused ROM at 0xF00000. The
  two text routines are replaced by C versions that expand tokens, draw a proportional 8x16 font (two
  letters per 16 px cell), wrap and paginate. The code sits where the kanji font was, since English does
  not need it.
- **Translation.** Claude wrote a glossary and character notes first, then translated all strings in
  batches (`src/script/tr/`). Defaults were used where the project lead had not yet answered: honorifics
  kept, ぬし = River King, 海のぬし = Sea King, family labels Dad / Mom / Sis / Bro / Lil Bro / Lil Sis.
- **Graphics, first pass.** HUD and menu tiles, the note screens, the title's Start button and copyright.
  The first HUD lettering was rendered from a bitmap font. The project lead asked for hand-drawn lettering
  with the character of the original instead of stock fonts, so the letters were redrawn stroke by stroke
  in code (`src/tools/hud_letters.py`), and later graphics were made the same way.

## Hardware round 1 (2026-11-23)
The project lead ran the build on a Nintendo 64 with an EverDrive 64 X7 and sent a list of faults:
- character select labels and the "Who's going fishing?" box were wrong;
- keyboard rows in name entry were wrong, and **name entry ignored the A button**;
- a hook showed as "?", and store item names were untranslated;
- one bird name and the Transfer Pak wording were wrong.

What they turned out to be:
- The "?" and several others were single-kanji strings the dumper had skipped as too short. A gap scan
  between known strings added 42 of them.
- The A button fault was real on hardware and in the emulator. The game's input routine reads the button
  words many times and clears them at the end, racing the controller thread; the patch's slower drawing
  made it lose presses. The fix takes one snapshot with interrupts off (`in_snap`).
- Map tags in the four notes used a separate 8x9 katakana font nobody had looked at. They got their own
  micro font and engine routine.
- Checks against the Japanese ROM with the same inputs showed that some lag and a screen flash the project
  lead had noticed are in the original game.

## The audit (2026-11-24)
After that round the project lead wrote that untranslated strings and graphics were being found only when
they pointed at them, and that fixes were half done: the newspaper masthead had been redrawn, "but it
didn't actually attempt to fix the fish name in the newspaper. Please go over this with a fine-tooth comb."
The rule from then on: open every data format, render everything, fix the whole screen, check it in the
game, and say plainly what was not seen.
- **Script.** More gap scans brought the count to 4,436 strings, all placed.
- **Outdoor maps** turned out to use a second compression format, LZHUF, that had not been opened. All ten
  areas' tiles and all 107 sprite files were rendered and read. 47 roof plaques and 3 banners carried
  kanji; they were repainted as icons or short words, and re-encoded to fit their slots.
- **Pictures with lettering**: the invitation, a letter, the report card, a stamp, Pause and four postcards
  were redrawn. Shop interiors had three with lettering.
- **Title logo.** Drawn stroke by stroke as cut-paper capitals in the fabrics of the Japanese logo, with
  the original ladybug "64" kept. The first version read "Legend of the River King".
- **Kept in Japanese on purpose**: a shrine banner, a postmark, two New Year seals, a fan, a red seal, and
  some developer placeholder textures that are never shown.

## Hardware round 2 (2026-11-24, evening)
The project lead's second list:
- **the tournament board was "utterly corrupted"**;
- character select showed only one button's text and a garbled name panel;
- "No" sat too far from "Yes", and the inn read "n Inn";
- season abbreviations (Sp Su Fa Wi) were cryptic: symbols would be better;
- the logo should say just "River King 64".

What they turned out to be:
- The board stores its default record holders in the save as raw string bytes, which in the patch are
  tokens. Adding strings during the audit had shifted token ids, so an older save pointed at other strings.
  The engine now repairs those saved tokens (`rec_fix`). This is a trap for anyone who adds script entries.
- The two character select buttons are cells of one label split around a line break; the script now places
  each segment at its cell.
- Seasons became four drawn icons (blossom, sun, maple leaf, snowflake).
- The logo was redrawn as RIVER / KING with the ladybug.

**A mistake on Claude's side that night:** shop and bag list names were reported as fixed after a check "in
the data only". The rule matched the wrong thing (an address assumed to be a name buffer is really the row
texture), so the fix had never taken effect. It was found only after working out how to reach a shop
counter in the emulator and looking at the screen, which also turned up three more faults: a receipt that
read "ye(", a tank menu that said "Bait" for feeding, and container names that did not match the script.
All were fixed and seen on screen, and the project lead was told that the earlier report had been wrong.

## Hardware round 3 and the last change (2026-11-29)
- The project lead tested the next build on the console: "I've seen them all, and they look good."
- One question followed: on the Animal Note, "what does 'Falling' mean?" It was the species' population
  state (Rising / Good / Falling), squeezed into two cells with nothing to say what was falling. It became
  Declining / Stable / Thriving / Outbreak at natural width, matching the game's own message about numbers
  being on the decline. All four states were seen in the emulator by poking the population numbers.
- The project lead accepted that change without another hardware round and called the patch complete. So
  version 1.0 is that hardware-tested build plus this one emulator-tested change.

## Decisions and who made them
| Decision | Who |
|---|---|
| Translate this game; full translation; glossary first | project lead |
| Keep honorifics; reuse the series' fish and item names | project lead (standing policy) |
| River King / Sea King; family labels; Title Case in lists | Claude's defaults, left in place |
| Hand-drawn lettering instead of stock fonts in graphics | project lead |
| Title is "River King 64", without "Legend of the" | project lead |
| Season symbols instead of abbreviations | project lead |
| Container names: Creel, Bug Cage, Flower Basket, Ladybug Cage, Herb Basket | Claude |
| Roof signs as icons or short words; which art stays Japanese | Claude |
| Declining / Stable / Thriving / Outbreak | Claude, after the project lead's question |
| When to release | project lead |

## How Claude worked
- Everything was done with scripts in a sandbox: a disassembler pass with Capstone, the dumpers, the
  build, and the drawing tools. Graphics were drawn in code and previewed as PNG sheets.
- Testing used mupen64plus without a display, driven by an input script that can press buttons, take
  screenshots, save states and poke memory. Screens that are far into the game were reached by pokes (fish
  in the creel, the building id, the screen mode) instead of by playing.
- A build with tracing turned on logs every label call with its caller, which is how wrong assumptions
  about who draws what were corrected.
- Every build was rebuilt from a clean ROM, and the published patch was reproduced byte for byte from this
  folder.
- What Claude could not do: play the game at length (the emulator ran scenes at a few frames a second and
  a boot takes about three minutes), judge how the art looks on a CRT, or test on hardware. Uploads to the
  flash cart were done with UNFLoader on the project lead's computer, each one with their go-ahead.
- Process failures worth knowing about: reporting a fix as done before seeing it on screen (above), and
  finding untranslated material only after the project lead pointed at it during the first two rounds.

## Known gaps and ideas for whoever continues
- No full playthrough has been done. Not seen on screen: a fish bite and the fishing fight HUD, selling
  shops' receipts, the inn, Bug Cage and Flower Basket lists with entries, the letter and postcards in
  their scenes, tournaments in play, and most story scenes past the opening.
- The last change (Animal Note population words) has not been on real hardware.
- "Length" on the Animal Note page is still a squeezed two-cell label; its copy loop also draws the Diet /
  Use label, so it needs more than a one-call swap.
- Only 0xA0 bytes are left in the engine area. More engine code needs a new home (the ROM has free space
  above 0xF00000, but it must be loaded into RAM).
- The glossary never had a formal line-by-line review, and the edit pass for voice was not finished.
- The name-entry cursor can stop on two blank keys.
- Rev 0 of the ROM is not supported.
- The shrine banner 大明神 and the other items listed under the audit are still Japanese.
