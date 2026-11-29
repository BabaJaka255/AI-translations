# River King 64 (Nushi Tsuri 64, N64, 1998): engine notes

What a developer needs to continue or port this patch. Addresses are for the Rev 1 ROM. Paths are relative to
`src/` (the engine source is in `src/engine/`, the tools in `src/tools/`).

## ROM
- Target dump: No-Intro "Nushi Zuri 64 (Japan) (Rev 1).z64", 16 MiB, CRC32 16414AE4, SHA-1 a33d47bf0007467c7380c9a37d9a0c30abc67df5, code NUTJ v1, CIC 6102. The build reads it from `rom/original.z64`.
- Rev 0 ("Nushi Zuri 64 (Japan).z64", CRC32 A6800EC0, SHA-1 5f20d41669458e1c981292f17cd8b29032406287) was checked too; its code is shifted, so the patch targets Rev 1 only.
- Used ROM ends at 0xED7770; 0xED7770-0x1000000 is 0xFF filled. Cart may grow to 32 MiB.
- No MIO0/Yaz0/zlib; graphics are custom-compressed, but all text is plain.
- Headless emulator: mupen64plus works with `--gfx mupen64plus-video-rice` (glide64mk2 gave black screenshots here).

## Memory map / segments
- Boot segment: ROM 0x1000-0x101000 -> RAM 0x80000400 (RAM = ROM + 0x7FFFF400). Code is unoptimised C (every local on the stack via $fp), easy to read and patch.
- Overlay loader `0x80000578(rom_start, ram, size)`; BSS clear `0x8007D450(ram, size)`. Overlays (ROM start-end -> RAM):
  - at 0x8037D000 (small UI overlays): 0xBDD60 fish guide, 0xC2BC0 lures, 0xCD010, 0xDCC40 food, 0xDEAC0 menus/options/items, 0xE3730 bait, 0xEBDA0 flies, 0xF0CB0 hooks, 0xF3C80 rods, 0xF6AA0 floats, 0xF8B10 animals, 0xFB2D0, 0x10EF00 insects, 0x129E50; 0xFBB30 and 0x104DA0 at 0x80381960.
  - at 0x801E1DF0 (game modes): 0x1970C0-0x20D7C0 (newspaper, boss lines), 0x2BEE50 (insects), 0x376360, 0x37BF30 (at 0x801F79D0), 0x580640 (flowers), 0x6D5CD0, **0x7CE6D0-0x8221E0 field/story (RAM = ROM + 0x7FA13720)**, 0x960510 (name entry tables), **0x97AEA0-0xA00830 events**.
  - 0xA009F0 at 0x80153210.
- The list is in `tools/analysis/n64strings.py` (SEGS/OV).

## Text encoding (tables/jp.tbl)
- 0x00 end, 0x01 line break, 0x02 blank line/page (adds 16 cells), 0x06 player name, 0x09 continued-page marker.
- 1 byte 0x20-0xEB = glyph (code-0x20) of the 1-byte font: 0x20-0x29 digits, 0x2A '.', 0x2B full-width space, 0x2C 、 0x2D 。 0x2E ぁ 0x2F ぇ, 0x30-0x7A hiragana in JIS order without small vowels (あいうえお かが きぎ ... わをん), 0x7B ィ 0x7C ェ, 0x7D-0xC7 katakana アイウエオ カガ ... ヲン, 0xC8 ・ 0xC9 ー 0xCA ！ 0xCB ？ 0xCC 「 0xCD 」 0xCE 々 0xCF ℃, 0xD0-0xEB ㎝ｍォァ＋（）Ａ㎏％／Ｂ㎜ぉぃＤゥぅ：(E2) _ Ｔ＜；［］ｇＧＦ.
- 2 bytes 0xF0-0xF5 + lo: kanji index (hi-0xF0)*256+lo, 0..0x50B (1,292 kanji). Built by OCR + template matching, every glyph checked by eye (tools/analysis/kmatch2.py, kocr2.py, kcombine.py, ksheet.py; corrections in tables/kfix.json). A mecab dictionary pass (tools/analysis/klm.py) then caught 10 look-alikes (緩 藁 童 丼 襲 穀 獰 態 衡 微); 0x3A6 態 and 0x492 熊 are different glyphs, 0x222 丼 and 0x4DC 井 too.
- Fonts: 1bpp 16x16, inverted (1 = background), two glyphs per 32-bit word (even index = high 16 bits). Kanji at RAM 0x800A1998 (ROM 0xA2598, ~42 KB; 1 KB blocks of 32 glyphs; word ((p>>4)<<8)+(p&15)+row*16 for pair p). 1-byte font at RAM 0x800ABDC8 (256 B blocks; ((p>>2)<<6)+(p&3)+row*4). `tools/analysis/n64font.py` renders both.

## How text is drawn
- Only two functions turn strings into glyph cells: `0x8003E508` (labels, 16 cells per row, 13 callers) and `0x8003E838` (message windows, 64 callers; handles 0x01/0x02/0x09; 16 cells per line; 2 or 3 lines per page depending on the state at 0x8016C0DC; continuation pointer at 0x801B421C, read only by this function). They call the glyph builders `0x8003F0F8` (kanji) / `0x8003FEE4` (1-byte) and copy a 0x20-byte per-cell template from 0x800ABDA0 / 0x800AD7D0.
- Cell texture: 16x16 4bpp, 0x80 bytes per cell, 0x800 bytes per 16-cell row. Glyphs are stored as bit planes (up to 4 glyphs share a 4bpp block; the builder sets one bit per nibble) and each cell's template picks the plane through its palette.
- Messages: the field overlay stores the message pointer at 0x8016BC08 (1,200+ sites); `0x80061308(str, ...)` copies it into 0x801A1980 (clears 0x100) expanding 0x06; the composer `0x80061FF8` (clears 0x200) builds messages with strlen 0x8007D528 + memcpy 0x8007D54C (item name + "をつけた。" etc.) and points 0x8019F178 at the buffer.
- Strings are reached by lui/addiu pairs in their own segment's code (one pair per use) and sometimes 32-bit words. `tools/analysis/n64strings.py` finds them; `tools/analysis/n64dump.py` writes script/*.json (with refs); `tools/analysis/n64junk.py` marks code bytes that only look like text as `SKIP`.

## Translation engine: the plan (2026-11-22)
- Each Japanese string is overwritten in place by a token `EC hi lo` + 00 (hi, lo in 0x80-0xEF), so copying and concatenation keep working. English text goes past 0xED7770 with an ID table.
- `0x8003E508` and `0x8003E838` get replaced by C versions that expand tokens (reading cart ROM at 0xB0000000 with aligned lw), pack two 8x16 Latin letters per 16x16 cell (32 per line), word-wrap, and paginate (token offset kept in our own global). Native bytes (sprintf digits, kana) still render with the original fonts.
- Code + 8x16 font go in the kanji-font area of the boot segment, which English no longer needs.

## Outdoor map files (found 2026-11-24)
- The town/field maps are NOT in the LZSS picture format. They are **LZHUF** files (Okumura/Yoshizaki: N=4096,
  F=60, THRESHOLD=2, adaptive Huffman, u32 big-endian size header, bits MSB first). Decompressor in the boot
  segment 0x80068F98 -> 0x80068C84; loader in the events overlay at RAM 0x80215144 (events overlay RAM = ROM +
  0x7F866F50). `tools/lzhuf.py` decodes and encodes (our output is smaller than the original packer's).
- File tables at RAM 0x80264370 = ROM 0x9FD420: 6 start tables x 40 u32 (0xA0 bytes each), end tables at
  +0x3C0. Index = area*4 + season (area byte 0x8014FAD0, season 0x8014FAD1; 10 areas; 0 spring .. 3 winter).
  - Table 0 (0xE7B100-0xED7770) object tiles: header {u16 0x40, 0, nsheet, ntile, npal; u32 o_pal, len, o_idx,
    len, o_pix, len}; 16-colour palettes; one palette number per tile; pixels are 64x32 CI4 sheets of eight
    16x16 tiles (tile t: sheet t//8, ty,tx = divmod(t%8, 4)). Spring and winter carry pixels; summer and autumn
    carry palettes only and reuse spring's pixels.
  - Table 1 (0xD74070..) map layout. Table 2 (0xE717A0..) objects: 770-byte records {u8 w, u8 h, 24 columns x
    16 u16 tile numbers, each column top to bottom, 0xFFFF empty}; same for spring and winter.
  - Table 3 water tiles (animated, 288 bytes a tile), table 4 collision, table 5 (0xDAB030..) ground tiles
    (64x64 CI4 sheets of sixteen 16x16 tiles). Ground and water were rendered and checked: no text.
  - Tables 11-16 (0xD060C0-0xD609D0) sprite files {w, h, nframes, npal, u32 o_pal, len, o_idx, len, o_pix, len}:
    player, NPC, animal, insect, flower sprites. All 107 rendered: no text.
- Text in the object tiles: 47 dark roof plaques over the 10 areas (魚 釣 宿 船 船宿 八百屋 寿司 土産 宝 釣堀 料理),
  red nobori banners (area 4 objects 9 ボート and 10 だんご, area 7 object 3 だんご, area 7 object 51 大明神 at
  the shrine: kept). Notice boards, grave stones and post boxes carry marks only. `tools/fieldart.py` paints
  them (spring and winter files), re-encodes, and checks every file still fits its ROM slot.
- A savestate keeps the old decompressed tiles in RAM: check new outdoor art from a fresh boot or after a map
  reload.

## Shop interiors
- 320x240 LZSS pictures at ROM 0x8221E0-0x92F440 (tools/pages.py format). Lettering in three shops only
  (tools/shopart.py): dango banners, souvenir banner, sushi board.

## Title logo (2026-11-24)
- Title overlay ROM 0x2BEE50 = RAM 0x801E1DF0 (RAM - ROM = 0x7FF22FA0). Images 9..17 of set 3 are nine 64x64
  CI4 logo pieces (rows bottom-up), loaded by 0x8037D000(idx, 3, dst, pal) into 0x80326200 + i*0x800; shared
  palette at 0x8037B110. Loader calls at 0x801E2CAC + i*0x20 (then image 7 "Start", image 8 copyright).
- Each piece is a quad: Vtx[4] at RAM 0x8022BCC0 + i*0x40 (ROM 0x308D20), sub display list at 0x8022BF00 +
  i*0x50 (F3DEX2: load 64x64 CI4, two triangles). All nine quads lie on one tilted plane; the per-frame list
  (built at 0x8028E400) loads one matrix per piece from 0x8024D000 + i*0x40 and the camera flies over the
  plane, then pulls back. Piece 8 (ladybug) has its own fade (prim alpha).
- 64x64 CI4 is the TMEM limit with a palette, so the logo budget is 9 x 64x64 texels. One plane texel is
  about 1.05 screen pixels at rest; the Japanese logo covers screen rows 21..140, the Start box starts at 158.
- `tools/logo.py`: draws the English logo, covers it with the 8 free quads, rewrites the vertices, stores the
  textures at ROM 0xEE0000 (9 x 0x800 + palette); engine title_tex() reads them with rom_dma.
  gfx/logo/title_edit.png overrides the drawn lettering (a logo drawn by hand in an image editor).
- The title sequence is long: from power-on the logo comes to rest at about frame 6,200 (103 s).

## Translation engine as built
- Source: `engine/textengine.c` (C, about 940 lines) and `engine/entry.s`, linked at RAM 0x800A1998 by
  `engine/link.ld` and built by `engine/build_engine.sh` (mips-linux-gnu-gcc, `-march=vr4300 -mabi=32 -G0 -O2`).
  The binary replaces the kanji font at ROM 0xA2598. The room is 0xA400 bytes; the engine is 31,608 bytes
  and the HUD data placed after it ends at 0x800ABCF8 (the area ends at 0x800ABD98, so 0xA0 bytes are left).
- Hooks (`HOOKS` in `tools/build.py`): 0x8003E838 jumps to `en_entry_msg` and 0x8003E508 to `en_entry_label`
  (stubs in `entry.s`, which call `en_msg` and `en_label`). A stub jumps, so `__builtin_return_address(0)`
  in the C code is the game's own caller; `en_label` uses that to tell screens apart.
- Tokens: every translated string is overwritten in place by `EC hi lo` + 00. The id is the index of the
  entry over all script files sorted by ROM offset. Template codes of the original (03 number, 04/05/07/08/0A
  strings) stay as raw bytes so the game's own formatter still fills them in. 0x06 (player name) stays in
  the English text and the renderer reads the name itself. Short ids `1C nn` exist for strings whose slot
  is too small for a 4-byte token.
- English bank at ROM 0xF00000 (the ROM was 0xFF there): an id table followed by the text. The engine reads
  it from the cartridge with its own `rom_dma()` and keeps a small cache (`c_data`).
- Font: `engine/font.h`, a proportional 16-row font made from Shinonome 8x16 by `engine/mkfont.py`. Two
  half-width letters fit a 16 px cell. Native bytes (digits, kana typed into names) are mapped to ASCII by
  `engine/native.h` (`engine/mknative.py`).
- Messages (`en_msg`): expand tokens, word-wrap to 256 px, paginate, and keep the continuation position in
  the engine's own globals. Text is revealed one 16 px cell per step, as in the original.
- Labels (`en_label`): by default the English is squeezed into the number of cells the Japanese label had
  (`g_jpcells`), because the callers place quads by that count. Rules that give more room:
  - list rows: texture inside 0x8019F180..+0x4000 on a 0x800 boundary gets 127 px (119 px for the fish sale
    receipt, caller return 0x8000E488);
  - Storage lists (return addresses 0x800310A4..0x800311BC): 191 px;
  - Items window name and help lines (returns 0x8001EA94 / 0x8001EACC): 255 px;
  - never less than the Japanese cell count; only one-line strings take this path;
  - `{@cell,count}` markup in the script places a segment at a given cell, for tables whose cells are
    copied one by one (character select buttons, the Animal Note table).
- Other entry points: `en_desc`, `en_desc3`, `en_desc8` (note descriptions that the overlays copy as a
  stream of cells), `en_wide8/10/14/16` and `en_diet` (labels drawn at natural width), `note_list` and
  `note_title_f/a/i` (note screens), `map_label`, `map_label_i`, `ml_more`, `ml_more_i` (map tags in a
  9-row micro font, `engine/maplabel.h`), `title_tex` (title screen images), `news_bg` and `news_status`
  (newspaper), `hud_loc` (location name on the status panel), `rec_fix` (see Save data), `in_snap` in
  `entry.s` (controller fix below).
- Cell textures: 16x16 4bpp cells, 4x4 cells per 0x800 block. Cell c of a table is at block
  (c >> 4) * 0x800 + ((c >> 2) & 3) * 0x200 + (c & 3) * 8, not c * 0x80.

## Save data and tokens
- The six tournament boards copy their default record holders (36 names, pointer table 0x800BC7A0, copied
  by 0x80069498 into the save at 0x801A1B90..0x801A1D22, 11-byte records) as raw string bytes, which in the
  patch are tokens. Adding script entries shifts token ids, so an older save then shows the wrong strings.
  `rec_fix()` rewrites the saved tokens from the name table on every draw. Anything the game copies from a
  string into save data has this problem.

## Controller fix (name entry ignored A)
- The input consumer 0x8000381C reads the button words 0x8016407A (held) and 0x8016C2E2 (new) all through
  its body and clears them at the end, racing the controller thread (0x800036EC). With the patch's slower
  text drawing a press could be lost. `in_snap` (entry.s, jumped to from 0x80003850) copies both words with
  interrupts off and clears them; 28 loads in 0x80003A80..0x80004040 read the copy and the late clears at
  0x8000404C/54/5C are nopped (`input_patch` in `tools/build.py`).

## HUD and menu graphics
- HUD lettering is in fixed tiles in the boot segment. `tools/hud.py` holds the tile lettering (`T`) and
  item edits (`EDITS`); the letters are hand-drawn in `tools/hud_letters.py`.
- A HUD screen is a list of 12-byte records {u16 tile, u16 slot, item pointer, u16 count, u16 0} ending
  with tile 0x63 (table from 0x800B0DA4). Items are 16 bytes {x, y, w, h, texel offset = t*64+s, ...}.
- Building names on the status panel come from the switch at 0x8004E71C (jump table 0x800BBC58; tile,
  width, x and offset per building id 0..94).
- Yes/No box: HUD tile 12 row 16, items 0x800ADC54 / 0x800ADC64 (32 px each in the patch).
- Tank menu: third record 0x800B0E94 now loads tile 6 ("Feed"). Tile 18 (48,0) is the menu cursor.

## Note screens (Fishing, Bug, Animal, Plant)
- The overlays copy fixed-width label cells; `tools/notes.py` replaces those copies with engine calls.
- Map tags were an 8x9 katakana font drawn by 0x8020742C (fishing), 0x802143EC (bug) and 0x801FABBC
  (animal/plant); the slot finders 0x802065C4 and 0x802136FC ask `ml_more()` how many grid cells a tag covers.
- Season marks are four extra font glyphs (0x80-0x83: blossom, sun, maple leaf, snowflake) made by
  `tools/icons.py`; script markup `{spring} {summer} {autumn} {winter}`.
- Animal/Plant Note population word: overlay 0x580640 (at 0x801E1DF0) reads the species' number (animals
  0x801A8B3F + idx, plants 0x801A8B71 + idx) and shows one of four states (below 0x60, 0xA0, 0xE0, and
  above). `status_patch` in `tools/notes.py` replaces the four cell-copy loops at 0x801FED20..0x801FF058
  with one call to the engine's `note_draw()`; the four English words sit in the freed code.
- The five Sea Fish in a new Fishing Note are in the original game: 0x80207A0C writes five records every
  time the note opens with argument 0.

## Other screens
- Tournament boards: routine 0x801FB200 in the name-entry overlay (screen mode 7 of 0x80167BC8, tournament
  index 0x8019AE33); `board_patches` in `tools/build.py`. A "cells" field in a script entry overrides the
  Japanese cell count.
- Character select: the two buttons are cells 0-3 and 5-9 of one label; save-slot names are at
  0x80166B91 + 18 * slot.
- Name entry: Latin letters sit on the hiragana codes; the two dakuten key caps (sprites at ROM 0x9F090 and
  0x9F110) are blank.
- Newspaper: the masthead is part of a 288x216 CI4 background; `tools/newsmast.py` draws the English one
  and the engine's `news_bg()` wraps the loader call at 0x8020F264.
- Pictures with lettering (invitation, letter, report card, stamp, Pause, four postcards) are 320x240 LZSS
  pictures redrawn by `tools/pages.py`.

## Image sets (loader 0x8037D000)
- `0x8037D000(idx, set, dst, pal)` is the entry of the overlay at ROM 0x129E50. Each set has a pointer table
  of records {u16 packed length, u16, u32 data pointer}; set 3 is loaded on first use from ROM
  0x15D9C0..0x166650 to RAM 0x80385050 (table at RAM 0x8038DC8C). The data is unpacked by 0x80004568 (LZSS:
  flag bytes, 12-bit window position and 4-bit length, window starting at 0, the same scheme as `lz()` in
  `tools/pages.py`) into {u16 w, u16 h, 16-colour palette, pixels}.

## RAM variables found
| Address | What |
|---|---|
| 0x8014FAD0 / D1 / D3 | area, season, building id |
| 0x8014FE20 | creel: count byte, then (fish id, cm) pairs |
| 0x8016407A / 0x8016C2E2 | controller buttons held / new |
| 0x8016BC08 | message pointer (field overlay) |
| 0x8016BC12 / 14 | shop price / Yes-No answer |
| 0x8016C0DC | message window state (2 or 3 lines) |
| 0x80167BC8 | screen mode |
| 0x80166B91 + 18n | save slot names |
| 0x8019AE33 | tournament index |
| 0x8019F180 + row*0x800 | list row textures |
| 0x801A1B90..0x801A1D22 | tournament record holders in the save |
| 0x801A8B3F.. / 0x801A8B71.. | animal / plant population numbers |
| 0x801B421C | message continuation pointer |

## Methods that worked
- Strings: scan each segment's code for lui/addiu pairs that point at valid text, then gap scans between
  known strings for single-kanji labels the first pass missed.
- Kanji table: render the 1,292 glyphs, OCR them, match against reference fonts, check every glyph by eye,
  then run a dictionary pass over the decoded script to catch look-alikes.
- Finding who draws a label: a build with `EXTRA=-DTRACE` logs the caller, string and texture of every
  `en_label` call at 0x80780000; read it from a RAM dump.
- Reaching screens in an emulator without playing there: poke the creel, the building id, the screen mode
  or the instruction at 0x800620CC (`2402000B/C/D/E` opens the Bug / Animal / Plant note or the postcard
  name entry from the Items window).
- A savestate keeps old decompressed graphics in RAM, and a state made on an older build keeps old engine
  data. Check art from a fresh boot.
- Compare against the Japanese ROM with the same inputs before blaming the patch for lag or a flash.
