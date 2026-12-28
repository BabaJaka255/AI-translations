# Kawa no Nushi Tsuri 2 (SFC) — engine notes

File paths below are relative to this hack's folder (`hacks/super-legend-of-the-river-king/`).

What we learned about the game's internals while making *Super Legend of the River King*.
Addresses are SNES `bank:addr` (LoROM) unless marked **ROM** (file offset, no header).

    ROM offset = (bank & 0x7F) * 0x8000 + (addr & 0x7FFF)

The original work used Mesen-S captures. See the [v1.4 audit](AUDIT.md) for Snes9x and bsnes checks, including the difference between controller playback and staged tests. Historical observations marked *(inferred)* have no independent check.

---

## 1. Cartridge layout

| | |
|---|---|
| Original | 12 Mbit LoROM, 1,572,864 bytes, CRC32 `716D3EFF` |
| Patched | Expanded to 16 Mbit (2 MiB). The patch allocates space in banks `$30`–`$3F` |
| Checksum | recomputed at ROM `0x7FDC`–`0x7FDF` (see end of `build_patch2.py`) |

Data banks in the original:

| ROM | SNES | Contents |
|---|---|---|
| `0x28000`– | `$05:8000`– | fish records, name lists, main script, pointer table |
| `0x30000`– | `$06:8000`– | main 16×16 font (1bpp) |
| `0x38000`–`0x3B2FF` | `$07:8000`– | pre-rendered menu label art (2bpp) |
| `0x4C000`, `0x56000`, `0x58000`, `0x5C000` | | raw (uncompressed) 4bpp sprite sheets: gear and item icons |
| various | including `$0C`, `$1E`–`$27` | LZSS-compressed tilesets, tilemaps and title graphics |

---

## 2. Text

### 2.1 Script and pointer table
* There are 537 pointers at **ROM `0x2BAD5`** (`$05:BAD5`), each a 16-bit address in bank `$05`. They point to 526 unique strings, and the original text ends immediately before ROM `0x2F379`.
* `dump_script.py` writes `script.json` (id, address, aliases, Japanese, raw hex).
* `reinsert.py` packs the strings back in place. Its round trip is byte-identical, which makes it a good first sanity check.

### 2.2 Encoding (Japanese)
| Byte | Meaning |
|---|---|
| `00` | end of string |
| `01`–`CB` | single-byte glyph: font index `(b-1)+0x2C0` (digits, punctuation, kana; see `knt2_single_byte.tbl`) |
| `CC` | line break |
| `CD`–`DF` | control codes, handled at `$82:871E` |
| `E0`–`EF xx` | two-byte kanji: glyph `((b&0x0F)<<8) \| xx` |

The insert dispatcher at `$82:871E` determines the substitutions in [text_rules.py](../src/build/text_rules.py). A zero in the second byte of a kanji is data. For example, `E1 00` is 化. Always advance over both bytes before looking for the terminator.

| Code | Inserts |
|---|---|
| `CD` | player name (up to 8 letters) |
| `CE` | bait name |
| `CF` | lure name |
| `D0` | fly category, selected by `$1240` from IDs 105–109 |
| `D1` | hook name |
| `D2` | float or sinker name |
| `D3` | rod name |
| `D4` | second number |
| `D5` | food name |
| `D6` | tool or boat name |
| `D7` | compass direction |
| `D8` | fish name |
| `D9` | creature name |
| `DA` | a number |

The kanji were identified by matching glyph bitmaps against Noto Sans CJK:
* `src/tools/match_kanji.py` and `run_match2.py` do the matching, with results in `src/data/match_res2.pkl`.
* Manual fixes are in `src/tables/kanji_overrides.txt`.
* `src/tables/knt2_kanji.tbl` is the merged table; `src/tables/knt2_single_byte.tbl` covers codes `01`–`CB`.

### 2.3 How English was added
* **English marker.** Byte `DF` (unused in the original) switches the rest of the string to English mode by setting bit `0x100` in `$0C`. In English mode, bytes `0x20`–`0x7E` are ASCII.
* **English glyphs.** An 8×16 ASCII font sits at **`$30:A000`** in the main font's 16×16 slot layout. Character `c` is drawn from

      $30:A000 + ((c-0x20)&7)*0x10 + ((c-0x20)&0xF8)*0x20

  using the game's own glyph blitter (`JSR $8956`) with `$06/$08` pointing at it.
* **Relocation.** The builder reserves banks `$31`–`$32` for English strings. The v1.4 payload fits in `$31:8000`–`$31:FC5F`. A lookup routine `xl` (in bank `$82` free space from `$F882`) maps old pointers to new ones:
  * It runs only when the low byte of `$0C` is 5 and `$0A` ≥ `$8000`.
  * It uses a 128-entry index at `$30:8000` (keyed by the high byte), then a sorted table at `$30:8200` of 6-byte entries (`old ptr, new ptr, new bank`), terminated by `FFFF`.
  * The 1,003 entries cover 511 dialogue and menu strings, 426 names and Uses phrases and 66 guide descriptions. Strings with no entry fall through unchanged. The remaining 15 distinct script entries consist of the role label, six keyboard strings and eight bare substitution codes.
* **Three text loops are hooked.** Each has an entry hook (`t1`/`t3`/`t5`, which runs `xl` and restores) and a character hook (`t2`/`t4`/`t6`):

  | Loop | Entry hook | Character hook |
  |---|---|---|
  | `$82:8B47` (dialogue) | at `8B4D` | at `8B59` |
  | `$82:861F` (windows/menus) | `861F` | `862B` |
  | `$82:D695` | `D695` | `D6A1` |

* **String copies.** Some code copies a string into a buffer instead of drawing it. Copy sites that start with `LDA #5 / STA $0C` get a `JSL cp1`:
  * `$81:B898`
  * `$83:8823`, `8A21`, `8BB2`, `8BD3`, `8E54`, `90D0`, `928B`, `92A7`, `AEF7`, `AF45`
* **Postcard copies.** The four ending-letter copies at `$81:DEDC`, `DF42`, `DFA8` and `E00E` go through `cp3`, which copies 0xA0 bytes to `7F:2B90`. Each letter has a separate padded record, so a fixed-size copy cannot consume the next string or cross a bank.
* **Names.** Player names and typed messages lack the `DF` marker. In the player-name path, `$0C` can be `$0100` (English WRAM mirror), `$0170` (English SRAM), or `$0138` (display copy of a recognized Japanese name). The low byte selects the bank. `name_entry.py` checks the original four defaults and bonus name before testing for printable ASCII. Unambiguous Japanese custom names can use the native renderer. A custom name containing only printable ASCII byte values cannot be reliably identified.
* **Line limits** (characters at 8 px):

  | Text | Limit |
  |---|---|
  | dialogue | 23 |
  | wide windows (ids 289, 297) | 32 |
  | contents page (id 53) | 48 |
  | postcards (ids 527, 528, 531, 534) | 28 per line, 5 lines, 0xA0 bytes |
  | Fishing Note description | 22 on line 1, then 27 on lines 2–4 |
  | Fishing Note Uses | 23 |
  | board title / ranked names | 176 pixels / 11 letters |
  | district / locality / sender | 13 / 16 / 16 characters |

### 2.4 Name lists and fish records
There are 73 records of 23 bytes starting at ROM `0x28018`. The final three words address the species name at `+0x11`, description at `+0x13` and Uses text at `+0x15`, all in bank `$05`. IDs 1–66 have Fishing Note pages, ID 67 has no name, and IDs 68–73 are other catches. Neither the blank slot nor a blank fly cell needs English text.

The raw ranges in `src/data/zones.pkl` mix names, descriptions and blank cells. [text_rules.sources](../src/build/text_rules.py) also checks a bait at ROM `0x29FE7` and 13 lure entries starting at `0x2A5EC`. It verifies 426 nonempty label addresses after removing 66 descriptions and 73 blank cells.

| Kind | Nonempty locations |
|---|---:|
| Catch names | 72 |
| Uses | 73 |
| Bait | 23 |
| Hooks | 13 |
| Floats and sinkers | 10 |
| Lures | 81 |
| Rods | 21 |
| Flies | 70 |
| Food | 10 |
| Items | 23 |
| Creatures | 30 |

The 426 addresses reduce to 281 category and Japanese-text pairs in [names.csv](../src/script/names.csv). Loach and Frog each occur in two categories, giving 279 translation keys in [user_edits.py](../src/build/user_edits.py). [text_rules.py](../src/build/text_rules.py) validates both the limits in each category and the space left by punctuation and other text around each substitution.

| Display | Width and source |
|---|---|
| Fishing Note heading | 128 pixels, measured from the full English name |
| Fishing Note map | 9 cells, 46 short forms |
| Fishery price list | 13 cells, 19 short forms |
| Creel | 16 cells before the length. Eight longer names use the fishery list |

### 2.5 Dialogue rendering (useful for the simulator)
* The staging buffer is at `7F:F000`, and the column → tile-offset table is at **ROM `0x10A22`**.
* `src/tools/sim.py` runs the real text routines in a small 65816 interpreter (`cpu65816.py`) and renders the staging buffer as a PNG. This shows the initial window. It does not cover scrolling, menu tilemaps, sprite overlap or delivery of a postcard.
* `src/tools/regression.py` compares every string against a baseline patch (`KNT2_REG_IPS`).

---

## 3. Graphics

### 3.1 LZSS compression (decoder at `$00:E5C2`)
* **Header:** 2-byte little-endian decompressed size.
* **Flag bytes** are read LSB-first: 1 = a literal byte, 0 = a 2-byte reference.
* **References** `b0 b1`: length = `(b1 & 0x0F) + 3`, position = `b0 | (b1>>4)<<8`. The window is a 4K ring, and the distance is `(out_len - pos) & 0xFFF`.
* The decoder handles bank crossing. `replace_tail()` preserves the compressed prefix before an edited tile region, repacks the tail and checks the decoded result against the entire expected block.
* In `src/build/lzss.py`:
  * `compress()` is a real greedy compressor.
  * `compress_literal()` stores all-literals (bigger, but trivially correct).
* **Typical loader:**

      LDA #src : STA $3E
      LDA #bank : STA $40
      LDA #dest : STA $42
      JSL $00:DA62 / $00:DA66

  `src/tools/gfx/scan.py` locates loaders with this byte pattern. Table-driven or indirect loads require other checks. To replace a compressed asset, store a new blob in free space and rewrite the `#src`/`#bank` immediates at the call site. That's what `ui_font.py`, `content_page.py`, `cs_names.py`, `title_logo.py` and `map_labels.py` do.

### 3.2 DMA helpers
* `JSL $00:DA6A`: VRAM DMA with `$42/$44` = source, `$46` = VRAM word address, `$3E` = size.
* `JSL $00:DA52`: the same, used by name entry and postcards.
* `$00:DA42` multiplies `$3E*$42 → $46` (the simulator hooks it).

### 3.3 Fonts and label art
| What | Where | Format |
|---|---|---|
| Main font | ROM `0x30000`, glyph `g` at `0x30000+(g&0xFF8)*32+(g&7)*16`; TL/TR `+0/+8`, BL/BR `+0x80/+0x88` | 1bpp 16×16 |
| Window UI font (HP/Yen/EXP, Cmd) | LZSS `$0C:F800` → patched copy `$30:C000`; tiles `$100`–`$19F`, 8×16 = tile t + t+0x10; five loaders | 2bpp |
| Menu labels | ROM `0x38000`–`0x3B2FF`. 12-tile rows (0x180 bytes: 12 top tiles, then 12 bottom) to `0x3A3FF`, then 16-tile rows (0x200) | 2bpp, bg 1 / ink 3 |
| Map label font | LZSS `$06:F000` (80 tiles, loaded at `$81:C0F6`); tile = code + `$84` | 2bpp 8×8 |
| Name-entry keyboard | VRAM `$2A00` (48 cells) + `$3000` (62 cells); selection tables at `$01:B518…` | 16×16 cells, staging layout |
| Postcard keyboard | VRAM `$3400`, 3 modes × 50 cells, code `$01:E7EE`, `$01:EDxx`–`F480` | same |

"Staging layout" means 8 glyphs per 0x200-byte line, with TL/TR at `+0/+0x10` and BL/BR at `+0x100/+0x110`.

### 3.4 Screens we changed
| Screen | Data | Code site |
|---|---|---|
| Title logo + START | LZSS `$1E:EFE5` (0xC000 bytes; OBJ tiles at +0x8000); OBJ palette 0 at ROM `0x3FBC0`. Logo = sprite group `$01:9B08` (192×48); START = `$01:9CD0` | `$81:9819` |
| Fishing Note contents | tilemap LZSS `$21:A67F` → `7F:B800`, labels drawn from string 53 into tiles `$140`–`$19F` | ROM `0xCE3B` |
| Character select | tilemap LZSS `$21:9674` (two identical screens) | `$81:A664` |
| Fishery price window | template `$02:C7F6`, drawn at `$82:AAE6`; name tiles `$1A0`/`$1B0` | `$82:ABE0`, `ABFE`, `AC16` |
| Creel window | fish name copied at `$82:A9CA`, `A9FF` | |
| Fishing Note map labels | `$81:D143`–`D1AB` | |
| Field (town) tilesets | table at **ROM `0x74E`**: 4-byte (addr, bank) entries, one per area. Tilesets: `21:FAF7`, `22:E0AF`, `23:CE21`, `24:BDBB`, `25:A381`, `26:91D1`; shared interiors `26:F1EA`. Inn, fish-shop and tackle plaques are 2×2 tiles; five BG2 dango banners use 2×4 tiles. Lake uses palette index 15 for both lettering and shadow. The Coast pennant is a separate 1×2 pair, tiles `0AD` and `0BA`. The 832 field characters start at VRAM byte `0x4400` | |
| Item icons | raw 4bpp, 16 tiles per 0x200-byte row from ROM `0x56000`. Stereo/Mono = row 12, cols 8–11 and 12–15 | |
| Empty gear slots | raw 4bpp. ROD `0x58000` r28 c14; FLOAT `0x5C000` r4 c14; SINKER r4 c12; HOOK r12 c14 (16×32 each); NONE `0x4C000` r26 c12 (32×16). Background 1, ink F | |

### 3.5 Screen-specific changes in v1.4

- **Family roles.** `$81:A409` loads a 512-byte block for BRO, SIS, PA and MA at VRAM word `$2E00` on both selection panels. The eight cells for each name remain intact.
- **Cave status.** Area 13 skipped the location transfer at `$82:8238`, exposing the stock 山上湖 after closing the guide. The two lookups at `$82:823F` and `$82:8257` now call `$82:FB00`. The cave uses six cells at `$07:9FE0` with a second row at `$07:A0A0`. The shared location table is intact. Each 8-pixel cell contributes the top scanline of the frame. The six spare cells for Cave originally lacked it. Copy that scanline from the Stream heading and preserve it in the window font at tiles `$160`–`$16F`.
- **Fishing Note.** The old centering routine counted Japanese glyphs. `$81:D212` now selects a 128×16 strip by species ID. `$81:D257` retains the new source for the original DMA and page flip. The red 大物 stamp in `$20:9B9E` is a separate compressed graphic. `note_stamp.py` keeps its red frame and checks the entire decoded block after changing the lettering.
- **Guide maps.** `$81:D143` calls the map lookup. Use byte writes with one terminating zero at `$0534`. The placement hook at `$81:D15B` moves grid columns 2 and 12 to 1 and 11, and caps the right column at 21. This leaves room for nine letters before the border while keeping the stored coordinates and cursor logic intact.
- **Catch result.** The original routine at `$81:8F24` loads the map at `$21:D97D`. The transparent window occupies scanlines 16–63. The line swings in front of its border and letters. The release keeps the original map and the code from `$81:8F24` through `$81:96FF`, including the fish and line positions and splash. The test reads the BG3 text directly from video memory to avoid treating the moving line as a broken letter.
- **Rankings.** Title selection at `$81:D8D5` reads six addresses in bank `$34`. Both compressed board maps omit the repeated suffix after each rank. The name transfers now handle eleven characters, including the blank entry. Sorting, lengths, scores and prizes stay in the original code.
- **Postcards.** `$81:F90C` orders ten address slots with nine unique texts. Line one uses a compact district font beside the postal code. Line two goes through the normal translation table. `$81:E597`, `$81:E0DA` and `$81:F4CA` update the two addresses. The pencil and sender positions use `$81:E739`, `$81:F5E3` and `$81:F68B`. Check the two untouched 128-byte rows at ROM `0x3AC80` and `0x3AD80` against the Japanese image to protect the maker's mark. The hook at `$81:F814` sends only fixed key labels. The 2,048-byte illustration map from `$20:CDE8` stays in video memory across the three keyboard modes.

### 3.6 Other facts
* **Secret name:** `$81:B077` compares 8 bytes of the brother's name with **ROM `0xB0F0`** (originally つり太郎). It unlocks a fully stocked tackle box. The patch sets it to `FishTaro`.
* **Postcard buffer:** `7F:2B90`, 0xA0 bytes, 5 lines × 28 columns.
* **Name length.** `$81:B389` now checks the byte count at `$10` against eight and refuses mixed input while non-ASCII bytes remain. The original `$16C0` counted glyphs. A second byte per glyph could let the terminator hit the equipped rod at `$0874`. `$81:B3E6` and `$81:B3EE` set cursor spacing.

---

## 4. Free space used by the patch

| Where | Contents |
|---|---|
| `$30:8000` / `$30:8200` | relocation index and table |
| `$30:A000` | 8×16 ASCII font |
| `$30:C000`, `$30:D000` | window UI font, contents tilemap |
| `$31`–`$32` | English strings, with `$32` reserved for future edits |
| `$33:8000`–`$34:91FF` | 73 heading slots at 512 bytes each, including the unused ID 67 |
| `$34:9400` / `9C00` / `9E00`–`9Fxx` / `A000` | district font, ten address rows, address and pencil helpers, postcard tilemap |
| `$34:A800` / `AC00` / `B000`–`C1FF` | two ranking tilemaps and six pre-rendered headings |
| `$34:C200` / `C300` / `C400` | ranking pointers, blank name art and family role tags |
| `$38:8000`–`9D3F` | name-entry blocks, tables and code |
| `$38:9D40` / `9F80` | name detection and byte guard, five English name records |
| `$38:A000`–`CAB2`, `CC00` | postcard blocks, tables, code |
| `$38:CD00` / `CE80` | fishery short names / code |
| `$38:CF80` | map ASCII→slot table |
| `$38:D000` | character-select tilemap |
| `$38:E600` / `E700` | fixed postcard keys and upload routine |
| `$39:8000` | title graphics (literal LZSS) |
| `$3B:8000` | map label font |
| `$3B:8800`–`$3E:9293` | recompressed field tilesets |
| `$3F:8000` | map-only short names |
| `$82:F882`–`FA73` | text trampolines (`xl`, `t1`–`t6`, `cp1`, `cp3`) |
| `$82:FB00` / `FB40` | cave location dispatch and map label positioning |
| `$82:FD00` | creel helper |
| `$82:FD80` | map label helper |

---

## 4a. RAM variables found

Addresses are in bank `$7E` unless shown with a bank. These were identified in code, Mesen-S dumps (`src/data/dumps/`) and live emulator tests.

| Address | Meaning |
|---|---|
| `$0A` / `$0C` | text pointer and its bank. In `$0C`, the low byte is the bank and bit `0x100` is the patch's English-mode flag |
| `$10` | current column (in 8px units) while drawing text. `$14`/`$16` are set before the window-text loop `$82:D692` (layout parameters; exact meaning not traced) |
| `$06` / `$08` | glyph source pointer/bank passed to the blitter `$82:8956` |
| `$3E`, `$40`, `$42`, `$44`, `$46` | parameters for the LZSS loader (`$3E/$40` source, `$42` destination) and the DMA helpers (`$42/$44` source, `$46` VRAM word, `$3E` size) |
| `$0834` / `$085A` / `$085C`–`$085E` | mode, current area and tile coordinates |
| `$0860` | current player during gameplay, 1–4 (Taro, Kyoko, Yuzo, Noriko) |
| `$086A`–`$0872` | name being edited on the name-entry screen (the patch allows 8 bytes plus a terminator) |
| `$084E` | set to 3 by the palette routine `$81:B6EA` (the patch's helpers do the same) |
| `$0874` | equipped rod, immediately after the ten-byte name area |
| `$0B7A` / `$0BB6` | first creel slot species and length |
| `$0C18` / `$0C1A` | family quest and travel event bits |
| `$0C3C` / `$0CC0` / `$0D44` / `$0DC8` | recorded area, map X, map Y and length. Each array holds 66 words |
| `$11E8` / `$11EC` | one-based catch ID and species maximum |
| `$120A` | pointer to the current fish's name string (used by `{D8}`, the creel and the map labels) |
| `$130C` | pointer to the current creature's name string (`{D9}`) |
| `$1A29` | line buffer for shop, fishery and creel lines; item names are copied here before drawing |
| `$1A7B` | price for the shop line |
| `$1EA3` / `$1EB1` | catch actor height and landed length |
| `$0534` | map-label buffer (tile codes, written by the patch's helper at `$82:FD80`) |
| `$134A` | new-press joypad bits, as read by the name-entry code (inferred from the simulator tests) |
| `7F:2B90` | postcard text buffer, 0xA0 bytes (5 lines × 28 columns in English) |
| `7F:2C30` / `7F:2C32` | keyboard cursor column / row on the name-entry and postcard screens |
| `7F:B800` | Fishing Note contents tilemap after decompression |
| `7F:F000` | text staging buffer (2bpp glyph tiles, laid out per the column table at ROM `0x10A22`) |
| SRAM `$70:xxxx` | 8 KiB battery save. Character records start at offset `$10` with stride `$4D0`. Names begin at `$1C + $4D0 × slot` for slots 0–3 |

## 5. Finding things you can't locate in the code
1. **Plane-mask scan** (`src/tools/gfx/maskscan2.py`). Take a screenshot, threshold the white text, and slide 8×8 bit patterns over the raw ROM to find uncompressed tiles. This found every gear placeholder.
2. **Match against decompressed blocks** (`gfx/match.py`, `where.py`). Decompress every LZSS block found by `scan.py`, index its tiles by shape (palette-independent), and look up the tiles in a screenshot or VRAM dump.
3. **VRAM / CGRAM / WRAM dumps from Mesen-S** are the quickest way to find a screen's tiles. They were how the BG2 banner was found.
4. **Check the original bytes at each hook site** before patching (`assert orig[...] == ...`). In a related game this turns "patched the wrong place" into an immediate, readable error.
