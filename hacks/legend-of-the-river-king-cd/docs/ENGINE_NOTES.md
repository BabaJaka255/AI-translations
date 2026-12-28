# Legend of the River King CD v1.0.1 engine notes

Use [BUILD.md](../src/BUILD.md) for input checksums, the build and the emulator
replay. Addresses below are HuC6280 addresses unless marked as payload offsets.
Sector numbers start at Track 02 INDEX 01. Tool paths are relative to `src/tools/`.

## Disc and overlays

Track 02 begins at LBA 3366. File sectors 0–73 contain zeroes, 74–223 are the
Mode 1 pregap, and file sector 224 is the first data sector at LBA 3590. Each
of the 3,106 sectors from there has 2,048 payload bytes at raw offsets 16–2063.

The loader can retry reads from a second copy at **+1,478 sectors**. Sector 2
differs between the original copies. Keep both loaders intact. The v1.0.1 build
edits 77 sectors in each copy and recalculates EDC and ECC independently using
the original physical header. `verify_release.py` checks the changed sector
set, headers, parity, both sets of data and the untouched boot sectors.

- The IPL in sector 1 loads sector 2 at `$4000`. That loader calls `CD_READ`
  at `$E009` to read sectors 58–65 to `$A000–$DFFF` in banks `$86/$87`.
- A typical field mapping is `FF F8 80 81 82/84 86 87 00`. Overlays at `$8000`
  are generally four sectors long. Sector 82 is the guide. Sector 990 is the
  fishing overlay, staged via ADPCM RAM.
- `track.py` verifies the original before extraction. `make_disc.py` preserves
  the lengths of all 30 tracks and the 224- and 150-sector index gaps. Very
  short audio substitutes changed virtual drive seeks and desynchronized
  otherwise identical fishing inputs.

## Text inventory

Japanese strings use little-endian Shift-JIS words (`A0 82` for あ) terminated by
`00 00`. At `$C14E` (jump table entry `$A039`) the pointer is in `$12/$13`. A
dialogue row has 12 cells. The high byte can also be a control code. For
example `$B1` inserts an opponent, `$D0` a substring and `$F0` a number.

A raw string search misses short names and picks up plausible text in artwork.
`dump_script.py` combines the scan with references. `references.py` follows
immediate pointer loads, jumps to shared print stubs and three opening calls
across 11 overlays. The verifier checks all **482** such sites in each copy
against the Japanese addresses and the new destinations. Computed references
such as animal and catch names are checked separately.

| Category per copy | Candidates | Check |
|---|---:|---|
| Dialogue | 290 | Encoded bytes, padding, variables and slot lengths |
| Animal names | 50 | Both 25-entry tables and offsets |
| Guide strings | 172 | Names, page labels, notes and usage |
| Digits followed by a suffix | 2 | Preserve the digits and translate the suffix |
| Graphics | 2 | Exact bytes decoded at payload offsets `$850BA` and `$1241BA`, no print references |

`check_tr.py` rejects an unclassified candidate. These 516 records describe the
known inventory. They do not prove that a future playthrough cannot find a
separate graphic or indirect print path. In particular, signs are pictures.

The two escape suffixes begin at `$1F852` and `$35A0` in the payload, immediately
after the tables of full-width digits. The old patch wrote into the digits in
the earlier program copy. The separately addressed empty line at `$36DB9` must
stay empty around the ending. Those three fixed entries bring the ordinary
string writes to 293.

## Dialogue without expansion RAM

The earlier translation loaded a font from sector 38 into Super CD-ROM² bank
`$68`. v1.0.1 uses the game's original 64 KiB CD RAM layout. The IPL, both
sector-2 loaders and sector 38 stay byte-identical to the Japanese track.

1. `english_font.py` moves the three opening strings out of `$B732` and the
   following space into three 100-byte slots starting at `$7ED2`. This is the
   tail of the house overlay (sector 106), already mapped through MPR3 during
   the intro. The calls are at `$B598`, `$B5A3` and `$B5AE`.
2. Two pointer tables for ASCII 32–122 begin at `$B732`. Dialogue uses exactly
   64 distinct glyphs. Each stores its 14 non-padding rows in the space after
   the tables or after the shortened tile writer at `$BCA7`. Adding a glyph
   beyond the available space fails the build.
3. `$BBE4` dispatches to the new routine for a pair of 8×16 letters. It restores
   the two empty rows and interleaves both halves at `$C12E`. Full-width numbers
   retain the System Card font via `EX_GETFNT` at `$E060`. The routine never swaps
   the font bank at draw time.

`encode.py` reflows text to 24 letters per row. `text_slots.py` handles the
few strings whose addresses change. The counterattack lines in sectors 22
and 30 borrow a cell each from the previous escape line. This preserves the
difference between a counterattack and an ordinary attack. After variable
names, the hooks at `$C20C` and `$C269` measure the remaining words and move
them to the next line when needed. The verifier exercises 1,477 dialogue
renderings and 354 combinations of catch, outcome and starting row.

## Menus and item commands

The command templates are background attribute table (BAT) words. The status
window is at `$DEB7`, the area names at `$DF8F`. Windows are composed in RAM at
`$2F00` and copied to VRAM through `$AE1D`. Button I opens the menu.

The Japanese game **uses the low byte of the first tile as the command ID**.
Changing a label can silently change the selected item. In v0.9.7 the commands
did not reach their intended handlers and the food code fell through to Candy.
For example, choosing the first food could restore 60 HP instead of 5.
`menu_font.py` allocates the first tiles explicitly, even when two labels
start with identical pixels. `$8F` remains the empty-cell marker.

| Labels in inventory order | First tile (low byte) | Effect |
|---|---|---|
| Glasses, Key, Compass, Tub, Fireworks, Axe, Apple | `C0 AC B8 D5 D6 D7 D4` | Seven distinct item routines |
| Bread, Cake, Potato, Milk, Candy | `88 94 CC 80 9C` | Heal 5, 20, 25, 40, 60 HP up to the current maximum |

The shop spells out Rice Cake. The four-column food window uses Cake. Long
labels are rendered in narrow strips. Sector 36 holds the menu font starting
at offset `$10`. The three calls at `$A2EF`, `$B216` and `$B5F8` read three
sectors starting at sector 34, including on return from the guide. `$8403`
loads 224 tiles at VRAM `$7000–$7DFF`. The original battle loader still owns
tiles `$7E0–$7FF`. The old Tub, Fireworks and Axe IDs fell in that range.
Three comparisons in sector 10 at `$8444`, `$844E` and `$8458` now use
`$D5–$D7`. The other nine IDs keep their Japanese values.

`verify_cpu.py` runs the actual packing, dispatch and food routines on both
the Japanese and English data, including the earlier program's packing code.
It checks 5,184 item selections and 1,800 food cases per language, including
sparse lists, quantities, owned chest flags, both columns and the HP cap.
`verify_release.py` also reconstructs the pixels and palette for 143 labels
per disc copy.

The inn and fish buyer placed a 10×6 Yes/No window over a 12×9 command
window. A surviving Items row looked selectable. The two calls at `$80DE`
and `$8398` in sector 18 now use a wrapper at `$DFE0` to restore the background
first, then draw the original prompt. The same test checks cursor positions.

## Catches, guide and signs

- Sector 990 selects an area base at `$8254`, adds an offset from `$871E` and
  follows the name to its outcome marker. `catch_names.py` repacks 59 slots
  into `$8759–$8982` and the free space beginning at `$9D6E`. The upper limit
  is `$9FD0`, where the experience helper begins.
- A measured catch uses marker `D2 D0`. The matching success path finishes
  the name, then prints “Landed!” with the length on the next row. Escape,
  lost hook, bonus and story outcomes still use their own text. Long names
  such as **Threespine Stickleback** fit without abbreviations.
- The guide has 52 detail cards over ten pages. It omits five bonus creatures
  (Newt, Frog, Grass Lizard, Turtle and Snake), the River King and the River
  Prawn. The prawn still goes into the creel and can be sold. Catch slot 17
  (`$2791`) links モロコ to the guide's イトモロコ. Both use **Slender Gudgeon**.
  The 45 cm coastal メゴチ uses **Flathead**. See the
  [series sources](../../../docs/river-king/SOURCES.md) for name choices.
- The sector-82 guide has **202** seven-byte stubs at `$87EF–$8D74` pointing
  into `$8D80–$95EF` and `$9D4E–$9FFF`. Thirty stubs are numbers or a numeric
  control, preserved byte for byte. `fish_guide.py` moves list rows and their
  cursor three tiles left, leaving navigation in place. The detail frame
  spans 22 inner columns (5–26). Notes have 16 letters. Only the relevant
  frame rows in the 512-byte column-major maps change. The verifier compares
  those maps and the remaining illustration data against the source.
- The title uses 43 sprites from the original 44 logo entries. `logo.py`
  reads the tester's mock-up. `title_sprites.py` draws Start, Resume and Guide
  in 32×16 strips. The cursor shares a blinking palette entry with the logo.
- `signs.py` replaces 96 tile instances per copy, including the inn, hook,
  fish and dango signs. The Bay tileset starts in sector 602. The wide 宿
  board reads INN. The two tiles of the 氷 flag (`$686` and `$696`) in
  sector 604 retain their original pixels. The verifier checks both copies.
  Start from a cold boot to check these cached tiles.

## Original game fixes

### Quest credit

In sector 990, filling the creel used to show the notice and jump over the
checks for the three requested fish. At `$81CF` the target is now `$81E2`
instead of `$8206`. A successful catch still increments the catch counter and
fills the creel. The notice still appears. The normal tests then update the
same flags as on a catch in an earlier slot.

| Catch slot (zero-based) | Fish | Quest byte |
|---:|---|---|
| 2 | Sculpin | `$27DF` |
| 32 | Ricefish | `$27E1` |
| 35 | Threespine Stickleback | `$27E0` |

These are the CD requests. The Famicom game asks for different fish.
Tests cover 59 slots × five capacities (5, 10, 20, 30, 60) × three starting
counts, including special rewards and the ending trigger.

### Experience

The Japanese routine indexed five decimal digits per HP level with an
eight-bit register. The read straddled the end of the page at **56 max HP**.
For 57 to 58 HP the original code used 50,001 total EXP while the table says
4,654. `progression.py` computes a full pointer at `$9FD0` in each overlay and
compares all five digits. The caller's scratch bytes are restored. Thresholds,
rewards, the 110 HP limit and the save format stay unchanged.

| Overlay sector | Comparison | EXP | Table |
|---:|---|---|---|
| 22 (battle) | `$9CB9` | `$27F5` | `$9D67` |
| 30 (earlier battle copy) | `$9B9A` | `$27C0` | `$9C4A` |
| 990 (fishing) | `$9AAD` | `$27F5` | `$9B5B` |

The 1,272 tests check just below, at and just above each threshold, plus
99,999 EXP, for each maximum HP from 5 through 110.

### Title cursor

Sector 34 waits four video frames between polls. Originally the code at
`$8F43` checked Up and Down only once every four polls. A six-frame press
failed in 10 of 16 starting phases on both Japanese 3.0 and US 2.0 in
Beetle PCE, in Japanese and in v0.9.7.

The title overlay now remembers the last direction in unused RAM at
`$8F90`. The hook at `$8F80` sends changed directions to `$8F49` and held
directions through the original repeat gate. Release clears the latch.
The high byte of the cursor X position is already zeroed at `$8F1D`.
Removing its redundant write and tail-calling the sprite uploader at
`$81AF` preserves the old neutral timing. An earlier version of the fix
changed the outcome of a later fishing attempt in the recorded route.

The CPU test checks both directions at all 256 values of the blink counter,
including hold, release and reversal. In the emulator each six- and ten-frame
tap at the 16 starting phases moved the cursor exactly once on both cards.
Holding Down still moved it a second time 16 frames later. A tap entirely
between two polls can still be missed.

## Backup memory

The five two-line title errors use 22 letters per line. A failed checksum
can leave a copied area ID in scratch RAM. With a nonzero area, `$C173`
restarts the glyph buffer for each row, so the second line overwrote the
first. The error path at sector 34 `$81BD` clears `$27E5` before displaying
the error. It does not erase the save. Tests cover both a fresh title and
a stale area ID. The emulator checks also exercised Resume and Guide with a
damaged checksum and compared all 2,048 bytes before and after dismissal.
