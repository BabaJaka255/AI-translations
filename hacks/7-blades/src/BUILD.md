# Building 7 Blades

## European 60 Hz edition, RC6

From this directory or the extracted [standalone ZIP](../patches/7-Blades-60Hz-RC6.zip),
run the following with Python 3.10 or newer, both unmodified ISO files and at
least 5 GB free. Choose a new output name. The standard library is sufficient.

```sh
python3 patch.py build "Europe.iso" "Japan.iso" "7 Blades 60Hz.iso"
python3 patch.py verify "7 Blades 60Hz.iso"
python3 tests/hardware/verify.py
```

The first command uses [audit.csv](audit.csv) to check the remux of each movie,
updates both filesystems and verifies the result against [SHA256.txt](SHA256.txt).
The second checks an existing image. The third checks the recorded measurements.
See the [release guide](README.md) for input hashes, Windows usage and upgrades
from RC3N, RC4 or RC5. [TESTING.md](TESTING.md) and [HARDWARE.md](HARDWARE.md)
cover the disc-dependent checks and the distinction between emulator and PS2 results.

In the repository, run `python3 tools/b7_pal60_check_zip.py` to verify the
published download against the source tree. For the batch of tests in
[TESTING.md](TESTING.md), narrow the PowerShell wildcard to
`tools/b7_pal60*_test.py` when working in a checkout. The standalone ZIP
contains only the European tests, while this directory also has Japanese tools.

The repository also contains [additional analysis tools](#european-pal60-full-movie-test).
The one-stage 1E prototype and the optional additions to the Japanese engine
are separate experiments. None of those steps are required to run `patch.py`.

## English patch for the Japanese disc, 2026-11-10

**Status: unverified.** This source has not yet been rebuilt into the full disc image and compared with the
published patch, because the Japanese disc image wasn't available when it was published. On 2026-11-22 the first two build
steps were rerun from a clean copy of this folder and completed without errors (results below), but the disc
step needs the full ISO. If you rebuild it, compare your image with the expected hashes at the end.

## Requirements
- Linux or WSL, Python 3.10+ (tested with 3.13), `pip install -r toolkit/requirements.txt` (Pillow).
- MIPS cross tools: `apt-get install gcc-mips64el-linux-gnuabi64 binutils-mips64el-linux-gnuabi64`
  (tested with Ubuntu 24.04's packages). The new code is compiled for the R5900 (`-march=r5900 -mabi=n32`).
- `xdelta3`. Optional: `pip install unicorn` (only to regenerate `code/subtitle/savefix.h`), Ghidra (scripts in
  `tools/ghidra/`), PCSX2 2.4.0 for testing (`toolkit/scripts/pcsx2-setup.sh`, `tools/emu.sh`).

The toolkit (`rhtk`) is included in `toolkit/`.

## The discs
You need **both** releases; the European one supplies the English text, font, images and subtitle scripts.
Put everything in the git-ignored `src/rom/`:

| | Japanese (target) | European (source of the English) |
|---|---|---|
| Serial | SLPM-65008 | SLES-50109 |
| Image | 4,596,269,056 bytes, CRC32 `CC8D415A`, SHA-1 `faa45d3fa1d382b6f78ad31463981382885f24c4` | 4,628,742,144 bytes, CRC32 `1E348FC5`, SHA-1 `1919d69221124fd5e89a90481290b8b980547d56` |
| Put at | `rom/jp.iso`, plus its files extracted to `rom/jp/` | its files extracted to `rom/pal/` |

```sh
cd src
sh toolkit/rhtk.sh ps2 extract rom/jp.iso rom/jp
sh toolkit/rhtk.sh ps2 extract rom/pal.iso rom/pal      # only SLES_501.09 and EFF/ are read
```
Files read: `rom/jp/SLPM_650.08`, `rom/jp/EFF/PEACE.NCB`, `rom/jp/FILES.TXT`, `rom/pal/SLES_501.09`,
`rom/pal/EFF/PEACE.NCB`, `rom/pal/EFF/SUBTITLE.NCB`, and the movies inside `rom/jp.iso`.

## Build
```sh
bash tools/build_iso.sh rom/jp.iso build/7blades-en.iso
```
Steps (work files in `build/work/`):
1. `tools/b7_build_jp.py` compiles `code/subtitle/*.c` (subtitle engine, text renderer, sword effects, pressure
   attacks, options and save fixes) plus `subdata.c`, which `code/subtitle/gen_data.py` generates from the European
   SUBTITLE.NCB, ELF tables and `eu_font.rh2`. It links them as a new PT_LOAD segment at 0x6d3200, moves the heap
   start past it, patches the hook calls in the Japanese ELF and writes the English strings (`tools/b7_strings.py`,
   from the European ELF, plus three new item names).
2. `tools/b7_peace.py` rebuilds `EFF/PEACE.NCB` with the European English images (and ○/✕ swapped prompts).
3. `tools/b7_stagedata.py` gives the level data carried inside 66 movies the same image swaps (movies must not grow).
4. The ISO is copied and those files replaced (`rhtk.ps2.patch_iso`).

Make the patch: `xdelta3 -e -9 -S djw -s rom/jp.iso build/7blades-en.iso ../patches/7Blades_EN_test-2026-11-10.xdelta`.

Expected (the published patch's output): `7blades-en.iso`, 4,599,506,944 bytes, CRC32 `5395EE5E`,
SHA-1 `96474e2e3c1ecd752c4dd192d7e721d73f9ae4ea`.

Results of steps 1 and 2 from this source on 2026-11-22 (not yet compared with the release):
`SLPM_650.08` 3,236,752 bytes, MD5 `e99e837ecd002f41fe4baf44f926230a`; `PEACE.NCB` 9,578,496 bytes,
MD5 `0d0b4267f8e52c4b309f24912de497ee`.

`B7_HOOKS` (default `play,pic,send,tut,str,font,status,kills,save,fx,press,opt`) turns individual hooks on or off
for bisecting. The debug menu used for testing is described in `../docs/ENGINE_NOTES.md` ("Debug menu").

## Optional Yuri sight test

Run this from `src` on an English ISO made with the published 2026-11-10 patch.
Choose a new output filename. This step is separate from the default release build.

```sh
python3 tools/b7_sight.py build/7blades-en.iso build/7blades-sight.iso
```

The tool also accepts an extracted English `SLPM_650.08` and writes a new ELF.
The test used GCC 12 and binutils 2.42 with `--prefix mips-linux-gnu-` and
little-endian n32 output. Other compiler versions may produce different bytes.
To check a resulting executable with Unicorn 2.1.4, run
`python3 tools/b7_sight_test.py path/to/SLPM_650.08`. The test exercises the
visibility checks and a full 64-draw pulse, intercepting polygon calls.

`code/subtitle/sight.c` draws a green ring, four ticks and a pulsing red dot
using the Japanese polygon renderer. It keeps the JP aim center (320, 232).
The Japanese character and aim checks still control the tail jump at 0x3b4184.
Only the jump destination changes there. The tool extends the English program
segment and adjusts the heap bounds. It leaves the stage archives untouched.
The PAL effect uses textures and randomized alpha. This version uses geometry
and a repeating pulse so aiming consumes no gameplay random numbers.

Test in Yuri's cliff tutorial. Check that the dot lines up with the shot,
the sight disappears after leaving aim mode, and Goku keeps his usual HUD.
PCSX2 2.8.2 replay checks used a temporary replay entry point and a simulated
aim flag. Physical controller alignment and PS2 hardware remain unverified.

## The script
- `script/subs_pal.json`: every European movie subtitle, per movie (G0010...), in English, French and German,
  each line with `id`, `start` and `end` (frames at 30 fps; they line up with the Japanese movies) and `text`.
  The Japanese movies have no written script (voice only), so there is no Japanese column. The build reads the
  subtitles from SUBTITLE.NCB directly; this file is the readable dump (`tools/b7_sub.py`).
- In-game text (tutorial, item/weapon/food names and descriptions, hints, names) is copied at build time from the
  European ELF by `tools/b7_strings.py`, matched to the Japanese message numbers and tables. Our own English for the
  three items the European release left in Japanese is in `b7_strings.py` (`EXTRA`). Rules: '-' must be ー (0x815B)
  and ' must be ’ for eu_font.

## Other tools
`b7_lz.py`/`b7_lz.c` (the "1.\." LZ), `b7_ncb.py`, `b7_peace.py` (NCB and .r archives), `b7_rh2.py`,
`b7_rh2edit.py`, `b7_gs.py` (RH2 textures and a GS memory model), `b7_font.py`, `b7_remux.py` (level data inside PSS
movies), `b7_optfix.py` (generates `optfix.h`), `b7_savefix.py` (generates `savefix.h` by running both games' setup
routines in unicorn), `b7_elfstr.py`, `b7_dis.py`, `b7_r5900_sanitize.py`, `b7_iso_add.py`, `emu.sh`, `ghidra/`.
`code/subtitle/eu_font.rh2` is the European release's font texture, extracted (`b7_font.py` adds the ○✕△□ button glyphs, which are blank in the European font).

## Optional PAL sunlight test

Start with the sight ISO from the optional step above and a European SLES-50109 disc image.
Use the same cross compiler as the sight build and install host gcc for the optimal LZ compressor.
Choose a new output file. Discard any partial output if a size or archive check fails.

```sh
python3 tools/b7_flare.py build/7blades-sight.iso /path/to/europe.iso build/7blades-flare.iso
```

The tool reads five textures from the European PEACE.NCB and inserts them into eight embedded
stage archives. It recompresses character models where necessary and checks the decoded bytes.
The English executable must occupy the end of the image. The tool extends its last segment,
adjusts the heap and updates the ISO9660 file length and volume size. The default build is unchanged.

The renderer targets Stage 1A, Stage 2J (G Hikou) and Stage 2V. It uses the Japanese camera,
light direction and 640-wide depth buffer. The PAL screen wash and random brightness variation
are omitted. Check natural camera angles, stage transitions, occlusion and frame pacing on hardware.
The GS depth readback is a potential stall. Only controlled Stage 1A views were tested in PCSX2.

## Optional Stage 1A waterwheel

Run from `src` after the sunlight step. Use the same MIPS compiler prefix and host gcc.
Supply a fresh output path. Both tools read the European disc directly.

```sh
python3 tools/b7_wheel.py build/7blades-flare.iso europe.iso build/7blades-wheel.iso
python3 tools/b7_wheel_test.py build/7blades-flare.iso europe.iso build/7blades-wheel.iso
```

The second command compares all five affected movie archives, including decoded members
and the bytes outside the embedded level streams. The build imports the European wheel,
the adjacent building and the terrain model in sector 1E. It copies the four grid cells
at columns 47–48 and rows 6–7 in each of the three map layers, preserving unrelated
Stage 1C changes on the Japanese base. The existing TEX0201_C texture matches PAL.

The stage and tutorial each have their own copy of the building loader. The hooks reuse
the stack request after placing the building, then load the wheel into the next slot.
The two original update tails are identical. Both paths use the same rotation code.
Assuming 50 and 60 updates per second, three Japanese updates advance the wheel by
640 angle units, preserving the European average rate of 256 per update at 50 Hz.

With GCC 12 the extension occupies 288 bytes and ends at 0x6f2f00. This leaves no
further heap-aligned expansion under the existing heap limit. Avoid placing code in
the apparently empty range at 0x3e7000. The engine writes there during stage play.

PCSX2 checks covered the Stage 1A replays and the opening of both tutorials. Camera
overrides for close inspection and direct stage selection were confined to test runs.
Verify movement around the mill, Stage 1C and stage transitions on hardware before release.

## Optional English weapon HUD and tutorial typography

Start with the waterwheel test image (SHA-1 `8c90eae392529e3bc0ef3aeb4a75ef3a88a9bbb3`).
The executable guard is specific to that build. Install NumPy and Pillow and use host
gcc for the LZ compressor. Use a new output filename.

```sh
python3 tools/b7_hud.py build/7blades-wheel.iso build/7blades-hud.iso
python3 tools/b7_hud_test.py build/7blades-wheel.iso europe.iso build/7blades-hud.iso
```

Both retail games use Japanese weapon textures. The HUD tool draws 19 English labels
in g_iten.rh2 and y_iten.rh2 using the existing eu_font texture, the European English
inventory names and the original palettes. It normalizes capitalization and spacing,
uses “7-Branch Cannon” for the untranslated hidden weapon, replaces the empty-slot
character with a dash and labels the fan. It updates item.r in PEACE.NCB and all
66 movies with embedded levels. It verifies the remuxed data and checks that audio
and video bytes outside the level stream stay unchanged.

The English patch already uses PAL tutorial text and glyphs. The tutorial-only hook
starts the renderer with neutral RGB modulation so antialiased edges stay gray.
It occupies part of the Japanese message switch bypassed by the English patch.
Goku records 61 and 62 now use the later PAL wording for duplicate IDs 51 and 53.
The test checks the order of the variants and the 81 Goku and 68 Yuri English
entries after reflow. Tutorial logic, controls and playback timing remain Japanese.

PCSX2 tests covered the opening tutorial screens for both characters. The other
weapon labels were reviewed on the decoded sheets. The entire tutorial sequences
and equipment changes on original hardware still need testing.

## Optional European reflections

Run from `src` with the HUD test ISO, the European disc and a new output filename.
This step also works on a clean Japanese disc with the original configurations.

```sh
python3 tools/b7_reflections.py build/7blades-hud.iso europe.iso build/7blades-reflections.iso
python3 tools/b7_reflections_test.py build/7blades-hud.iso europe.iso build/7blades-reflections.iso
```

The Japanese engine reads eight environment map names at 0x3a2060, compares them
against loaded textures at 0x383668 and checks matched handles at 0x3a1b98.
The European release adds KATANA01 in 2J, 2L and 2M plus A_OUGON, B_OUGON,
C_OUGON and E_OUGON in 2M. These are material names. A scene only shows a
reflection when the matching model and texture are active.

The tool checks the full decoded configuration before copying the PAL compressed
member into its existing sector. It rejects any other configuration differences or
insufficient padding. The test compares the executable, all nine config.txt files,
neighboring members, offsets and non-level bytes in the affected PSS files.

## Optional experimental PAL bridge

Run from src with the English reflections image and retail SLES-50109.

```sh
python3 tools/b7_bridge.py reflections.iso europe.iso bridge.iso
python3 tools/b7_bridge_test.py reflections.iso europe.iso bridge.iso
```

The builder checks the two PSS pairs and both executables. It imports the
bridge from the user's PAL image. The PAL initializer at 0x2fdb80 sets up the
boards, railings, supports and debris. The stage draw calls at 0x2fba0c and
0x30125c use the same function at 0x2fdd00 with model bases 46 and 173.
Stage 1E also installs the camera callback at 0x300368. The port redirects
calls to Japanese engine functions and uses the Japanese stage and player
addresses. It keeps the original tick counts, so elapsed time may differ.

The Japanese 4G and 5G tiles include a fixed bridge. The PAL replacements
remove that geometry. Both archives receive the PAL configuration, six models
and the stage sound bank with its extra sample. Stage 1D also receives tile
6D. All other members including the Japanese JLE grids are retained. The
test checks each member, the non-level data in both movies, file locations
and every byte outside the three edited files.

The code and state reuse Japanese routines already bypassed by the English
tutorial, text, status and sword effect patches. Do not combine this layout
with builds that restore those original routines. Extending the English
segment instead consumed enough heap to prevent the 1E map from loading
in a prototype. This build keeps the entire segment and heap boundary intact.

PCSX2 software rendering tests used separate stage-selection executables and
moved Goku into the trigger area in emulator memory. Observed debris from
beneath the bridge in 1D, the changing camera and fall through the deck in
1E, and both English tutorial openings. Normal stage progression, retries,
all attack effects, PAL timing parity and original hardware remain unverified.
The output ISO SHA-1 is 39bdee5ae35274c0ec31e448e8de15456d873e46.

## Separate European 60 Hz experiment for Goku stage 1E

Run from this src directory with Python 3.10+ and 5 GB free. Use clean
2048-byte sector ISOs. The output must be a new file.

```sh
python tools/b7_pal60.py "Europe.iso" "Japan.iso" "1E.iso"
```

The tool checks the full SHA-1 of both inputs, keeps the European executable
and stage assets, and remuxes the Japanese G0050_1E.PSS with the European
private data stream. It compares the non-data packs after masking the
replaced payloads, verifies the archive and padding, and reads both changed
files back from the ISO. The movie grows by 16 KiB over the European file.
It moves to the end of the disc with 256 extra sectors for read-ahead.
Read via ISO9660 because UDF still points to the original movie.

Boot with PCSX2 Fast Boot and memory cards disabled. Let the movie play
through. Acknowledge the memory card prompt with X if present. The stage
selector now runs after the game's own startup and subtitle font upload.
It bypasses the logos and menus. The renderer
uses 640 x 448 for movies and 512 x 448 for combat. The stage clock uses
two 0.5 steps per update and seven counters use their Japanese durations.
Movie captions use the original 30-frame cue units.

This is a one-stage diagnostic. Stop after testing 1E. Other movies still
use European timing. Skipping, retries, saving, normal progression, exact
audio sync and real hardware remain unverified. Japanese weapon artwork
remains in the European data. Keep this separate from the Japanese build.

Test image SHA-1 is a8385d71608c114dd774b3be149aa42a8f3498e5.

## European PAL60 full movie test

These developer commands expose the stages of the European build. Run from a
repository checkout of `src` with the same clean inputs as the 1E test. Use
new filenames for every output. The ISO requires 5 GB free. The optional
diagnostics below include dependencies outside the standalone ZIP.

```sh
python tools/b7_pal60_audit.py Europe.iso Japan.iso regenerated-audit.csv
python tools/b7_pal60_disc.py Europe.iso Japan.iso regenerated-audit.csv test.iso
python patch.py verify test.iso
python tools/b7_pal60_assets.py Europe.iso Japan.iso .
python tools/b7_pal60_cues.py Europe.iso regenerated-audit.csv captions.csv
python tools/b7_pal60_visual.py Europe.iso test.iso decoded.csv
```

The first command regenerates the 94-row movie manifest. The caption report
reproduces all 3,650 rows of `caption-bounds.csv` and adds a `placeholder`
column identifying nine late entries. Only the last step requires FFmpeg.
The manifest covers 94 movies, including
66 containing stage assets. The builder keeps non-movie LBAs fixed and
verifies every ISO9660 file. It updates all affected UDF extents, partition
lengths and the end anchor, then checks all 155 file mappings. The M1-only decoder drain
guard covers a hang observed at frame 2994 on PCSX2. The Japanese sources
for M1, G0400, G0090_2D, Y0090 and Y0310 have FFmpeg warnings that also
appear after remux. Test those transitions. Use separate saves.
A full playthrough and broad console compatibility remain unverified.

### European 60 Hz gameplay timing

The full-disc builder keeps the shared half-step and seven 1E changes, then
applies 196 more immediate edits from `tools/b7_pal60_timing.py`. The 1E
standalone builder remains a separate diagnostic. Each row records the two
virtual addresses, the expected European word and the Japanese immediate.
The builder verifies both discs, compares Japanese opcode classes and values,
then checks all European sites before editing. Preserve register allocation
when porting values. Negative offsets, comparison boundaries and floating-point
scales must agree with the surrounding timer logic.

The list covers stage events, actor delays, reminders, periodic sound triggers
and selected effect lifetimes. Object indices, counts and event IDs can also
differ by region. The additional clock helper in
`tools/b7_pal60_phase.py` defers the late half-step's whole tick until
the mission callback can see it. Each pair of actor passes still receives
one tick, including when a slow-motion interval changes the phase.
The pause path clears the tick. A standalone clock call can still advance.
Test 2H and 2I with a real cooldown as well as an unlocked door.

`tools/b7_pal60_particles.py` keeps European effect 10 at 25 simulation
updates per second within a 30-update render loop. The handler keeps its
900 initialization passes. The patch uses 76 bytes of alignment padding
in the ELF load segment following the executable code. The Japanese
handler is empty. Test the lifetime during 1C against the original PAL disc.
Regional scripts without a close match still need gameplay coverage.

### Stage and movie fixes

The builder also applies the bridge, Yuri 2Q, Gokurakumaru 2A, 2U sky and
both 2V cue corrections. The 2H and 2I door routines use the Japanese
eight-step close while preserving the 21-step crossing and collision checks.
The 3B motor pulse runs five times per 36 updates. The European object
limit of 16 at 0x348990 is independent of that timing and stays intact.

The movie subtitle routine now alternates the two existing 32 KiB packet
buffers. With a single reused buffer, G0190_2I repeatedly stalled at frame
113 in PCSX2. Check the first caption, frame 479 and the gameplay handoff
on stage 84. Validate the emitted instructions against a clean European disc.

```sh
python tools/b7_pal60_runtime_test.py Europe.iso
python tools/b7_pal60_phase_test.py Europe.iso
python tools/b7_pal60_particles_test.py Europe.iso
python tools/b7_pal60_doors_test.py Europe.iso
```

### Gameplay depth buffer and overlays

The 512 by 448 color buffers take 56 GS pages each. Both draw environments
clear depth at page 112. The separate ZBUF_1 packet at 0x2F2264 used the
European page 128 even after the resize. Its 16-page displacement left the
last 64 rows outside the cleared range. This hid the Tea shop runner and
caused a gray strip on the map and gaps in low sword trails and landing dust.
The builder now reads the page from the patched gameplay mode table for
the immediate at 0x2F2278. The movie buffer layout is unchanged.

From src, check both layouts and the original instruction guards with

```sh
python tools/b7_pal60_depth_test.py Europe.iso
```

### NTSC startup and 448-line gameplay effects

The full builder preserves the RC3N startup that worked on a US PS2. It reads
the first 12 sectors from the verified Japanese disc and puts VMODE = NTSC
first in SYSTEM.CNF. BOOT2 still selects SLES_501.09. Both filesystems record
the new length, and readback checks the sectors, configuration and executable.
Keep video forcing off and start from boot when testing a new image.

RC4 fixes a second use of the old buffer dimensions. The previous-frame
texture descriptor at 0x2F40CC used block 0x800 for frame two. Its correct
address is 56 GS pages times 32 blocks per page, or 0x700. Changing the
descriptor alone still left the giant sword sampling beyond the picture.
The distortion grids now subtract the 448-line Y origin and restrict V to
row 447. The zoom, blend and related effects use the new vertical bounds.
The lens flare reads an aligned four-row block no later than rows 444–447.

The red defeat count previously started above the viewport. Its group moves
down 48 rows and the widest animated count ends to the left of the radar.
The status messages and their animated copies move up 32 rows. The changes
leave combat, mission timing, movie data and streaming code as in RC3N.

From src, check the original instructions, both dynamic rectangle calculations,
all six counter widths and the depth readback limit with

```sh
python tools/b7_pal60_feedback_test.py Europe.iso
```

Test the giant sword special during the Tea shop fight, including the buildup
and the burst. Check the number at 50 defeats as well as at ordinary counts.

### Street 1 projectile pointer

In Gokurakumaru's 2A, the first long wait begins when control returns on
update 199. RC4 branched to 0x303A08 with the remaining delay in v0. The next
calculation subtracted 0x2870 from the delay. In the measured run this gave
0xFFFFE848, then 0xFFFFE847. Software emulation continued even though the
array address was invalid. The PS2 froze during the opening explosions.

RC5 makes the branch at 0x303908 land on 0x303A04, which loads 0x54 into
the upper half of v0. The short wait still uses the same load in its delay
slot and enters at 0x303A08. Both paths now reach the 20 projectile records
at 0x0053D790. The cadence, camera and random delay are unchanged. A US
PS2 running RC5 passed the reported freeze and showed the defeat count.

From src, check the schedule, loop entry address and control transfers with

```sh
python tools/b7_pal60_2a_test.py Europe.iso
python tools/b7_pal60_control_test.py Europe.iso
```

For a live check, continue through 1E, watch G0060 and G0070_2A and wait
until the camera returns to the player. Repeat with both movies skipped.
Exercise more than one attack cycle. Avoid restoring older emulator states
which include the obsolete code.

PCEE2 returned control on update 199 after a fresh RC5 boot, a bridge
crossing and both complete movies. Skipping both from an RC5 checkpoint
at the last gate returned control on the same update. For a debugger
check, inspect s7 in the projectile loop after the address calculation.
It should still hold 0x0053D790 after the long wait is selected. RC4
could continue running in the emulator with a bad address.

### RC6 movie packet publication

The original decoder at 0x38EA94 calls 0x2F3DB8. It builds a GIF chain
in cached RAM. In Europe and RC5, 0x2F3ECC published its address at
0x51DD04 just before calling FlushCache(0). The VBlank interrupt can
read that address at 0x38CA50 and submit it to channel 2 before the
writeback. RC6 keeps the previously completed buffer visible until
FlushCache returns. The two 32 KiB halves still alternate.

The full disc builder calls b7_pal60_packets.apply. The three instructions
at 0x2F3ECC through 0x2F3ED4 are now the call, its zero argument in the
delay slot and the pointer store. The null-allocation exit is unchanged.
The helper publish_after_writeback accepts the alternating version only.
The runtime check also verifies the syscall wrapper and DMA consumer.

~~~sh
python tools/b7_pal60_runtime_test.py Europe.iso
python tools/b7_pal60_control_test.py Europe.iso
~~~

In a private emulator test, extending the window before writeback let the
interrupt run 37 times during G0060 and G0070_2A. RC5 submitted the new
address in all 37 cases. RC6 submitted the previous completed address in
all 37. The instrumentation is absent from the builder. This test checks
ordering. It does not measure the frequency of an interrupt at that point
or demonstrate a freeze on a PS2.

For a console comparison, cold-boot each build with the same loader
settings. Watch the first captions, the transition through the bridge
and the first attack in Street 1. Try an early skip on the second visit.
The release candidate changes no stage data, movie sectors or gameplay
instructions relative to RC5.

### Replaying the 2T transition

Use the full European 60 Hz build with PCSX2 and a local ELF override.
Use a fresh image from the cumulative builder. From src run

```sh
python tools/b7_pal60_stage.py gameplay60.iso test-2T.elf
```

Boot the same ISO with the generated ELF override. Press X at the missing
card prompt if needed. Leave the movie running through the second caption
and the end of G0130_2T.PSS. The last zero-based frame is 2309. Check for
gameplay with the map and player loaded. Remove the override for normal play.
The generated ELF contains game code and must stay local.

The old direct selector skipped startup and injected a font upload during
movie setup. That path stalled at frame 147. The new selector changes only
the branch and delay slot at 0x3b3e4c after initialization. It keeps the
normal DMA reset, subtitles and movie contents intact. This test skips
the preceding mission and does not verify its exit logic.

To exercise the mission exit, start one entry earlier instead.

```sh
python tools/b7_pal60_stage.py gameplay60.iso sky-ninja.elf --stage 5
```

Finish the three Sky Ninja after G0120_2T.PSS. The game should select
stage 6 on its own and play G0130_2T.PSS. Verify the second caption,
the final frame and a running gameplay clock after the map reloads.
The player pointer alone can stay nonzero through the movie.
