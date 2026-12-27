# Kawa no Nushi Tsuri on Famicom

These notes describe English v1.1 and the [clean Japanese input](../src/BUILD.md#input).
A bank number is decimal. `$xxxx` is a CPU address. A PRG offset such as `0x14CBC`
excludes the 16-byte header and uses the original bank order unless specified.

## Mapper and layout

MMC3, 128 KiB CHR, 128 KiB original PRG expanded to 256 KiB. Each PRG bank is 8 KiB.

| Original bank | English bank | Purpose |
|---|---|---|
| 0–5 | 0–5 | Area data. R6 selects the bank at `$8000`. The normal area number is `$7B`. |
| 6–7 | 6–7 | Bank 6 looks empty but `$C5E5` selects it when `$DB = $1E`. Some `$07FC` states select 7. |
| 8–13 | 8–13 | R7 at `$A000`. Code, text, menus and graphics data. Bank helpers at `$D109–$D145`. |
| — | 14–17 | English text. Each bank reserves its first 256 bytes. |
| — | 18–29 | Expansion space. |
| 14–15 | 30–31 | Fixed `$C000` and `$E000`. Jump table at `$C010`, reset at `$FFD0`. |

The builder copies the fixed banks and CHR 128 KiB forward and edits them in place
in the expanded image. The BPS encodes unchanged portions as SourceCopy. The
[assembler](../src/asm/) emits linker labels under `build/asm/`. The fixed hook
area is `$FE42–$FFCF`. v1.1 occupies 389 of its 398 bytes, through `$FFC6`.

## Locating text

- `$C037` jumps to the printer at `$F11A`. Seven routines accept `LDX #hi / LDY #lo`
  stubs. Bank 8 has `$BE07`, bank 9 `$B134`, bank 10 `$AA57` and `$B242`, bank 12
  `$B0DB`, bank 13 `$A573` and `$B718`. Each has a final fall-through stub.
- The 284 stubs and two consecutive blocks account for 317 script entries. The
  opening is 17 entries at bank 11 `$B15A`. The River King scene is 16 at bank 8
  `$BAC8`. The return home uses ordinary stubs. `11E8D` is a one-space pause.
- The remaining caller of `$C037` handles fish. Bank 10 `$A151` originally combined
  bases `$AF6E/$AFB2/$AFED/$B02F/$B072` with offsets from `$AF33`. `$D0` selected a
  suffix based on `$074A`. The English dispatcher at `$A8F4` now calls
  [FISHPTR](../src/asm/fish10.s) at `$BD65`. The index is
  `3 × global catch ID + ($074A - $D1)`. `$D1/$D2/$D3` mean lost, landed and released.
  The King also has a dedicated story path.
- [verify_release.py](../src/tools/verify_release.py) checks all ten direct printer
  calls, the entry jump, fresh extraction, translated pointers, both sequential
  blocks, 177 catch strings and the name tables. It scans the original code banks
  for additional kana-like runs ending in `$FF`.

### Remaining candidates

| PRG offset | Finding |
|---|---|
| `0x10A2C` | Includes the bait affinity table at bank 8 `$AA2D`. |
| `0x11F76` | Sprite layout beginning at bank 8 `$BF4A`. |
| `0x14CBC` | Bank 10 `$ACBC`. Same Japanese as `14D96` and `1A800`, “You need a hook to attach bait.” |
| `0x1512E` | Bank 10 `$B12E`. Same Japanese as `132A5` and `1A9B6`, “What will you do?” |
| `0x1EC07` | Sound data starting at `$EC05`. |

Neither duplicate has a known reader. The little-endian bytes for `$ACBC` in bank 9
span the end of `JMP $BC05` and the start of `LDY $079B` at `$BBFB`. Two other hits
in bank 1 are map data. `$B12E` has no little-endian match. Both messages have been
seen in English. The original copies are left in place. A byte scan cannot exclude
every computed address or text drawn as pictures.

## Text buffer and typewriter

The Japanese font is at CHR `0x1000–0x17FF`. Digits occupy `$00–$09`, the star
`$0A`, space `$FE`, terminator `$FF`. Japanese `$1A/$2A` are prefixes drawn above
the next character. The original font shares $28 (り/リ), $45 (へ/ヘ) and $2F (ン/ソ).
Tile $5E is the m in cm. See
[the original table](../src/tables/jp.tbl) and [the English table](../src/tables/en.tbl).

The pointer is `$12/$13`. The printer writes two 18-tile rows at `$0650` and
`$0662`. `$F480` scrolls the pairs through `$0674`, `$0698` and `$06BC`.
`$07BC` is the column count. `$F0` and `$A0` expand numbers, `$F1–$F3` the
password rows, `$B0` a raw tile from `$07D8`, `$B1` a creature, and
`$B2/$B3/$C0–$C3/$C5` other numbers. See [WIDTH](../src/tools/knt_build.py)
for the maximum sizes.

- With bit 7 of `$13` clear, bits 6–5 select English bank 14–17 and bits 4–0 are
  the high five offset bits. `TXT_BEGIN` at the `$F127` hook maps R6 and checks
  the bank's identifying byte. `TXT_END` at `$F1EB` restores the pointer, byte
  count and map bank through `$C5E5`. A single row sits at the bottom as in Japanese.
- English `$1A` pads the top row at run time. `NEWROW` replaces the prefix
  handler at `$F13C`. Creature offsets at `$8010` and names at `$8030` appear
  in all four banks. `$0756` selects the opponent. Flying Squirrel takes 15 tiles.
- `PHASE` at `$07D5` makes the NMI routine at `$E56E` reveal the top row first
  while writing blank bottom tiles. The hook at `$E5A0` resets the column
  and reveals the bottom row on the next pass.

### Interrupt safety

The original sound routine at `$E844` calls `$C5E5` to restore the game bank
unless `$07C2` is set. At the end of NMI, `$ED16` writes CHR registers 5 through 0,
leaving register 0 selected. An interrupt during an English read could switch the
rest of the line to map data. An interrupt between the two writes of `$C5E5`
could direct a bank number to CHR register 0. A forced interrupt reproduced
both cases. No failure was observed in ordinary play.

The `$DA8D` call now goes through `NMI_BANK` at `$FFB1`. It runs the original
CHR update first. While `$078E` holds 6, it reselects R6. A nonzero `$0795` also
restores the active text bank. The reader clears `$0795` before handing R6 to
`$C5E5`, then clears `$078E` on return. `$078B` saves the pointer high byte
and `$0799` saves Y. The routine leaves the original sound call in place.
The CPU test injects the game's own NMI at each instruction boundary of a
plain prompt and an opponent introduction in both sound states.

## Windows and graphics

- [Window templates](../src/tools/knt_windows.py) cover status at bank 9 `$BEC3`
  (PRG `0x13EC3`), the lists and shops in bank 13 and the fixed command windows.
  Area titles start at bank 9 `$BFAB`. Food and items use one column of nine-tile
  rows. A shop price sits underneath the name. Menu code starts at bank 13 `$B985`.
- Bank 13 `$A5ED/$A60B/$A63A` and fixed `$E4DC` handle cursor movement.
  `$0757` or modes `$10/$12` select a list. Mode 2 and `$07A4 = $0C` select
  a shop. Nearby IDs are `$0B` inn, `$0D` fish buyer, `$0E` chest and `$0F` home.
- [Compact words](../src/tools/knt_menu_font.py) use 37 replacement tiles.
  Sweet Potato keeps its standard S because food selection checks that tile.
  The five star stores beginning at bank 13 `$AD32` target column 8, between
  the six-tile name and two count digits. The Yes/No window and both cursor
  bounds move together to leave the command heading visible.
- `$BE19` in bank 9 and fixed `$F5D7/$F65A` align the panel and HP sprites.
  `$F64C` preserves the middle zero in 100–109. `$C08B` still waits a frame
  without hiding the other digits. Bank 13 `$A74C/$A75D` refresh HP before
  both meal messages.
- [Town graphics](../src/tools/knt_gfx.py) cover INN, the hook, the fish and TEA.
  [The title](../src/tools/knt_logo.py) uses 98 of 137 available tiles from the
  project lead's PNG. Title packets begin at file offset `0x177A1`.

### Keeping tackle out of the first row

At the Coast, the south-facing hook and bait at X = 128 can sit across the top
of the dialogue box. The original Japanese font mostly used that row for
voicing marks. In English it can contain an entire sentence. The recorded
route exposed this while equipping the King Hook and King Bait.

[The sprite hook](../src/asm/tackle.s) replaces the store at `$DA7B` with a
call to `$F4D8`. The former offsets and names through `$F562` are available
because `$F3E0` and `$F3E5` now use English bank data. The adjacent size table
at `$F563` stays intact.

Only in the pre-cast pose (`$078D = 1`) with an open message (`$07B9` nonzero)
does the hook check for an intersection with X 48–207 and Y 144–223.
The pair shares an X coordinate and the bait hangs four pixels below the
hook. Each stored Y is one less than its first scanline. A hit temporarily
sets sprite slots 30 and 31 to Y = `$F0` for the `$4014` DMA and restores
both coordinates immediately afterward. The same slots remain available
to battles and reeling. The CPU tests sweep each axis and check both
the copied bytes and the restored RAM.

## Catches and quest credit

Bank 8 `$A734–$A8A0` handles drift and bites. The float needs a class `$40`
water tile, `$07E2` set, and a match between `$A9DF[bait]` and `$AA2D[fish]`.
`$07C6 = 2` means the float is under. Reel distance is drawn as sprites.

Bank 10 first increments one of five length counters at `$EE–$F2`. When their
sum reaches capacity `$97`, the Japanese code calls `$A9B2` for the full notice,
then jumps from `$A823` to the return at `$A857`. Changing just the low byte
at `$A824` from `$57` to `$35` rejoins the normal quest check at `$A835`.
The notice, sale value, release and escape paths are unchanged.

| Catch ID | Fish | Flag | Bank 12 conversation | Reward |
|---:|---|---|---|---|
| 10 | Black bass | `$07E5` | `$A923` | Map |
| 29 | Gold crucian carp | `$E4` | `$A971` | Washtub |
| 35 | Threespine stickleback | `$E5` | `$AA51` | Carbon Rod |

## Experience

Current HP is `$9D`, max HP is `$07D4` and total EXP is five decimal digits at
`$FB–$FF`. Fishing and battles each have a 106-row table. The original routines
multiply `max HP - 5` by five in an eight-bit register. At 56 HP the first
digit is at offset 255 and the second wraps to zero. At 57 HP that yields
`50001` in place of `04654`. A second wrap occurs at 107 HP.

| Path | Entry | Original table | Fixed hook | Original level-up |
|---|---|---|---|---|
| Fishing, bank 10 | `$B1F2` | `$B29D` | `$FF60` | `$B215` |
| Battle, bank 13 | `$B6C8` | `$B773` | `$FF6D` | `$B6EB` |

`ENOUGH_XP` at `$FF7A` computes a 16-bit pointer in `$0C/$0D` and compares
the five digits in order. Equality counts. Success returns to the appropriate
original gain and message code. Both table copies remain byte-for-byte intact.
The final playable increase is 109 to 110 at 17,420 total EXP. There is still
one check per eligible event and no change to password encoding.
