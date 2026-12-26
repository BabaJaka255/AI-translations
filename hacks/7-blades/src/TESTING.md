# RC6 verification guide

See the [hardware audit](HARDWARE.md) for the findings, the one change from RC5 and a short console test plan. RC6 has passed offline checks and software-emulator tests. The console observations below were made on earlier builds.

## Running the hardware checks

Use Python 3.10 or later with assertions enabled. Run from the extracted folder. These scripts use the included code and the standard library. No emulator or BIOS is required.

~~~powershell
py -3 tests/hardware/verify.py
py -3 tests/hardware/verify.py "Europe.iso" "7 Blades RC6.iso" --code-only
py -3 tests/hardware/verify.py "Europe.iso" "7 Blades RC6.iso" --rc5 "7 Blades RC5.iso"
~~~

The first command checks previously recorded measurements. The second also checks the image digest, rebuilds the executable in memory, scans the instruction changes and reruns the bounded instruction tests. The third adds a direct comparison with RC5, replays the movie data loaders and rebuilds subtitle packets using the game's own instructions. It can take several minutes. Omit `--rc5` and its filename if you have only RC6. In that case the test reconstructs the prior executable in memory and checks its known digest.

These checks read images without modifying them. They do not start or replay the emulator. The input names are examples. Use a fresh boot when switching builds on a console or emulator.

## Previous RC5 evidence

RC5 fixes a reproducible PS2 freeze during the opening explosions in Street 1. A US console running the game over UDPFS got past the explosions and into playable Street 1. The tester also confirmed that the red defeat count is visible and the katana special looked correct. These results cover one setup. The giant sword burst has been checked in software emulation.

* RC5 ISO SHA-256 `a72fc80c0a2faa1f8778d1b7902c2f85e724c0889a6d23b90bd21724c2918c66`
* RC5 SLES_501.09 SHA-256 `0124681b31180ab4e2f8e0263051c66869dde5b5bd9080b0b7b62de97054cd73`
* The single difference from RC4 is at ISO byte `0x1EC908`. The branch at EE address `0x303908` changes from `0x1060003F` to `0x1060003E`.

## Why the old emulator check passed

In 2A, the opening attack drops 20 projectiles. When the countdown runs out, the game draws a longer delay. RC4 skipped the instruction at `0x303A04` that sets up the base register for the projectile loop. The loop used the new countdown as a pointer. PCEE2 kept advancing the camera, player and attack schedule while reading the wrong addresses. Watching for movement alone missed the bug.

The frozen console frame matched the last sky view before the camera returned. Two private emulator runs recorded register s7 at the loop using a temporary store at `0x303A34`. The diagnostic instruction is absent from the release. The traces in tests/rc5-pointers.csv start at update 104. The first sample precedes the first store. All 489 subsequent RC5 samples used the right base.

| Gameplay update | RC4 projectile array | RC5 projectile array |
| --- | --- | --- |
| 198 | 0x0053D790 | 0x0053D790 |
| 199 | 0xFFFFE848 | 0x0053D790 |
| 200 | 0xFFFFE847 | 0x0053D790 |

At 199 the projectile array checksums diverge. At 201 the displayed frame checksums diverge. The music read request still points to sector 2150086 on both sides of the transition. The timing of the server traffic drop alone cannot establish a network failure. No change to the music reader was needed.

The 2A instruction test executes the edited schedule including branch delay slots. It covers 4,678 countdown transitions and 3,600 random residues on each side of the distance threshold. It checks the drop decision and loop pointer together, and repeats the failing case with the old branch. The control-flow test checks the 40 changed branches, calls and returns, 60 other modified delay slots and direct entrances into rewritten code. It cannot prove all possible indirect execution paths.

## Transition checks

The emulator runs used PCEE2 software rendering with silent audio output. The two tests in tests/rc5-flyover.csv start at the 1E exit after a route assisted by player placement and health edits. A copy of the RC4 exit state received the one-byte fix before loading, and the in-memory 2A code was compared with RC5. No edits to the game state were made during the transition. These are focused transition tests, separate from the hardware result.

| Path | G0060 last counter | G0070_2A last counter | Control returned | Last update checked |
| --- | ---: | ---: | ---: | ---: |
| Watched both | 1498 | 989 | 199 | 2227 |
| Skipped both | 172 | 217 | 199 | 2227 |

Both runs reached three complete attack cycles and continued after music reads wrapped around to the beginning of the track. The counters are zero-based. The read positions come from the emulated game's request queue. They do not measure audio fidelity, physical disc behavior or UDPFS throughput.

## From boot to Street 1 on RC5

An independent run used only simulated controller inputs from a fresh boot of the verified RC5 disc. PCEE2 ran the software renderer with audio discarded and both card slots disabled. The test driver read positions and fight state to steer. It never loaded a save state or edited game memory. Earlier movies were skipped, then both the 1E exit and the 2A introduction played in full.

* The run cleared 1A and 1B, including five giant sword bursts in 1B. One attack in 1C took the defeat total from 49 to 54. The on-screen milestone still read “50 Defeated”.
* Gokurakumaru crossed the collapsing bridge above the water, took the side alleys, destroyed the last gate and cleared 1E. The two movie counters ended at 1498 and 989. Control returned on update 199 in Street 1.
* Gameplay continued through update 2300, three attack cycles and the music read wrap. This test covers the start of Street 1. The hardware result is reported separately above.

`tests/rc5-route.csv` contains 38,815 consecutive emulator callbacks. `i` counts callbacks, `k` is the libretro port 1 joypad mask and `upd` counts game updates. `g3` is the last gate’s unsigned health value. Damage below zero wraps in this field. `tests/rc5.py` checks the recorded route, including every update across the stage change from 1C to 1D. It reads the measurements without launching the game. The driver steered from the observed game state and replayed recorded controller inputs for the bridge and town. A fixed sequence of inputs from power-on can drift when emulator boots differ.

### Skipping the movies from an RC5 checkpoint

An earlier controller-only RC5 route used two emulator checkpoints to reach the last gate in 1E. Starting from its checkpoint at update 2180, the driver destroyed the gate and pressed Start during both movies. Their last counters were 174 and 217. Control returned at update 199. The game completed three attack cycles and passed the music read wrap through update 2300. See `tests/rc5-skip.csv`. This run used the code loaded by RC5 throughout.

### Recovering from a missed crossing

A separate RC5 run started from a checkpoint at update 42 of 1E. The driver let Gokurakumaru fall with the bridge and steered him along the riverbed to the sloped bank. His height reached -55. He climbed out, rejoined the road on the far side and reached update 1703 with 106 HP. The driver used only controller inputs after loading the checkpoint. See `tests/rc5-river.csv`.

## RC4 graphics retained in RC5

The second 512 by 448 color buffer starts at block `0x700`. RC3N still sampled it from block `0x800`, 32 lines too late. The giant sword distortion and zoom could also sample down to the old 512-line boundary. Both the texture address and the drawing routines now use the actual buffer. The earlier overlay depth correction remains in place.

The katana and giant sword use the same windup at `0x20A2A8`. Their main effects differ. The 1A trace calls `0x2DAD58` and the 1B trace calls `0x2D9F08`. Test both when checking another renderer.

* tests/rc4-combat.csv compares three identical-input replays, including the giant sword burst and a repeat. The initial states used RC3 gameplay code, identical to RC3N. The comparison copies received the drawing edits and matching texture descriptor. All 1,140 pairs matched for player coordinates, health, action, update, tracked effect ages and buffer selection. The spikes column counts adjacent horizontal pixel pairs in the last 90 rows with mean absolute RGB difference over 75. The peak dropped from 4,154 to 279 in the first 1B replay and from 1,639 to 332 in the repeat. These counts support visual inspection.
* tests/rc4-sword.csv covers a separate 1B fight on the actual RC4 disc after an assisted 1A. Controller inputs triggered the buildup and burst. tests/rc5-milestone.csv records a later controller-only RC4 run crossing 50 defeats. Separate forced values checked 100 and 999900. At normal size the digits originally began 16 rows above the active image. They now begin 32 rows inside it. The largest animation starts at row 16 and the group ends by column 412.
* tests/rc4-flare.csv records two 245-call opening views. The initial depth query changed from row 490 to 447, keeping a four-row aligned transfer within the surface. tests/rc4-effects.csv records 23 isolated effects inserted into a free slot, including 11 status messages. The short 7D effect retired on its first update. These checks exercise routines outside normal play. Some require additional scene data for a complete visual test.
* tests/rc4-flyover.csv preserves the false positive that prompted the new pointer test. tests/rc4-stream.csv compares an isolated, artificially stalled music reader with a normal run on earlier code. The 1,750 gameplay samples and 292 sampled frame checksums matched. This does not model a general IOP fault or a real network interruption.

## Earlier regression checks and release ledger

The first five commands check earlier recorded measurements. The ledger and filesystem tests and the tools use the indicated images. The last command is an optional historical comparison of RC4 with RC5.

~~~powershell
py -3 tests/rc5.py
py -3 tests/rc4.py
py -3 tests/compare.py
py -3 tests/second_pass.py
py -3 tests/graphics.py
py -3 tests/ledger.py "Europe.iso" "Japan.iso" "7 Blades RC6.iso"
py -3 tests/filesystems.py "7 Blades RC6.iso"
Get-ChildItem tools/*_test.py | ForEach-Object { py -3 $_.FullName "Europe.iso" }
py -3 tests/rc5.py "7 Blades RC4.iso" "7 Blades RC5.iso"
~~~

## Earlier RC3 evidence

The two-disc build and the RC2 upgrade target the same output. The only change from RC2 is at byte offset `0x1DB278` in the ISO, inside SLES_501.09. The immediate at EE address `0x2F2278` changes from `0x80` to `0x70`.

* RC3 disc SHA-256 `f6ae9dfe85ccd4bb12c4083c5b6030f82fee97102ecd126f3180939fdb46aaa1`
* RC3 SLES_501.09 SHA-256 `4094c43b72d92ea0d442566f9b5feaac5e06c2985b147f821e160f8b469deee9`

## Graphics regression

The European game used two 512 by 512 color buffers with 64 GS pages each. At 512 by 448 each takes 56 pages. Both draw environments correctly cleared depth starting at page 112, but a separate ZBUF_1 packet still tested depth starting at page 128. The 16-page displacement is 131,072 bytes, or 64 rows at 512 pixels and four storage bytes per Z24 pixel. From active row 384 the test read past the cleared range. The wrong depth can also hide sprites farther up the image. RC3 derives the packet's page from the gameplay buffer table. The movie layout is separate.

PCEE2 v2.9.138 in software mode booted each disc independently. The probe selected Gokurakumaru, skipped movies and set enemy HP to zero in memory to shorten the first battle. The game handled the clear, map and entry to 1B. The test used no memory cards. Each run reached at least gameplay update 41 in 1B. The measurements in tests/graphics.csv include both draw environments, the packet immediate, active GS page and counts of matching masked ZBUF_1 packets in EE memory. The map sample is 630 frontend calls after entering the transition. Different runs can show different animation phases.

| Disc | Cleared page | Overlay page | Gray pixels in bottom 64 map rows out of 32,768 |
| --- | ---: | ---: | ---: |
| Original PAL | 128 | 128 | 10 |
| RC2 | 112 | 128 | 30,812 |
| RC3 | 112 | 112 | 9 |

Gray means a channel range below four and an average within four of 128. The count detects a large area of uncleared color showing through. Visual checks also covered the runner at the Tea shop. Replaying the same map state with only the packet corrected removed the corruption.

Two further RC3 runs started at boot and cleared 1A using simulated controller input alone. The input script steered toward enemies using the current game state. It made no memory edits and loaded no saved states. One run skipped the three story clips surrounding the fight and map. The other played G0010_1A, G0020 and G0030_1B to their final zero-based counters of 3715, 2247 and 1453. Both map samples contained 9 gray pixels in the bottom 64 rows. Both runs continued into 1B through gameplay update 121, with movement and action changes. tests/first-route.csv samples every 15th call in each phase along with phase endpoints and the map check. These runs used silent audio and skipped the earlier startup sequence. They do not test sound sync, disc streaming via a loader or physical memory cards.

For effects, the probe replayed ten 300-call input sequences from an RC3 gameplay state and a copy with just the old instruction restored. tests/input-replays.csv records the first run and whether input, update count, game clock, health, controller state, action and player coordinates matched the second run on each call. All 3,000 samples matched. tests/effects.csv counts pixels with all RGB channels above the listed threshold in each sample rectangle, excluding its right and bottom boundaries. The low sword trail (super, call 107) and landing puff (land0, call 88) filled in below row 384. Pixel counts supplement visual inspection.

## Startup video

With fast boot disabled, Europe and US 2.20 firmware were each tested with RC3 and a temporary copy with VMODE changed from PAL to NTSC. Both European firmware splash samples were 50 Hz. Both US samples were 59.94 Hz. The game reached 512 by 448 at 59.94 Hz in all four cases. See tests/boot-video.csv. RC3 retains the original SYSTEM.CNF. These are emulator measurements. They do not identify the cause of a specific loader's read stalls or establish behavior on a physical console.

## Earlier RC2 disc and movie checks

The tested RC2 image and a fresh build from the two retail discs via an extracted patch.py matched byte for byte by SHA-256.

* Disc SHA-256 `39248355665807dee87c247a22e539bc0faf9f270b0e12afb61c270f90b3e1dd`
* SLES_501.09 SHA-256 `6069ba442a91ea7947a08d2d2cad57c2b009560728744b3491dc62cde500f02e`

The executable differs from RC1 at 191 bytes in 96 words. All 155 paths agree between ISO9660 and UDF on location and size. The normal boot ELF matches the cumulative builder. Emulator probes used separate state and temporary stage selectors.

* audit.csv contains per-movie sizes, hashes, timings and embedded data measurements. All 94 rebuilt files passed the original output hashes. The 66 embedded European archives include 14,838 members. The remux adds 3,107 packs for data capacity.
* movie-review.csv records the earlier offline decode of those same movie bytes. All 182,577 pictures decoded. M1, G0400, G0090_2D, Y0090 and Y0310 had warnings also found in the Japanese sources. The opening recovery is scoped to the M1 length, final frame range and drain timeout.
* caption-bounds.csv records estimated text widths and cue ranges for English, French and German. Active cues fit the movie durations, with a maximum estimated width of 505 out of 640 pixels. This measures layout and timing only. Placeholder cues, control bytes and baked-in text still need human language review.
* Direct-entry 2I previously stalled near movie frame 113 with a DMA error. With separate caption buffers, 2I and 2T reached gameplay at final movie counters 479 and 2309. The traces show both packet addresses in use. Direct entry does not prove every route into a stage.

## RC2 timing pass

An ordinary gameplay update has two half steps. Actors run on both passes. A mission callback runs only on the scheduled pass. In RC1 the bit that reports a whole elapsed tick could always land on the opposite pass. This explains why a door could animate correctly while its cooldown stayed at 50.

The clock now leaves a pending whole tick for the pass that feeds the mission callback. The accumulator still advances by the same amount. The marker is cleared on exit and pause clears the pulse. The phase test executes the edited branch and delay slots, checks 9,600 model calls with varying phase, stop, pause and slowdown, and verifies that altered source instructions are rejected.

The second comparison matched 428,726 of 483,328 four-byte positions in the European range 0x200000 through 0x3d7fff to candidate Japanese locations. These heuristic matches include data. They cannot measure game coverage. The build checks the original European instructions and Japanese opcode classes and operands for all 196 pairs. extra-timing.csv adds 12 operands from differently compiled or European-only expressions and four particle coefficients checked against Japan. See the phase and particle source modules for the separate control flow changes.

### Additional emulator measurements

The raw captures in tests/timing come from the original releases, RC1 and successive RC2 builds. A gameplay update here is approximately 1/30 second at NTSC speed, or 1/25 second on the original PAL disc. Measurements use game counters. Host time includes loading, emulator overhead and retries. Probe sessions used isolated PCSX2 instances, hidden and muted with Null audio and memory cards disabled. Direct entry, seeded values and assisted placement test the relevant code in isolation. Only the normal boot test follows the game from startup.

| Check | What happened |
| --- | --- |
| 2H single and linked door locks | Assisted triggers for entry 3 and pair 15/16. RC1 stayed at 50 for over 70 samples. RC2 counted down once per update to zero in two seconds, like Japan. The paired trace first observes 59. |
| 2I clock delivery | Seeded first and last entries of both tables at 60. All four traversed every value through zero under ordinary play, simulated hit slowdown, stop and a Start pause. The paused values stayed at 51. A separate unseeded pause held the mission tick at 217 and resumed. |
| Door motion | Five more assisted paths in 2H and 2I retained the eight rotation steps at updates 13 through 20, including opposing leaves. |
| 1E movement and bridge | First movement at clock 30.5, running speed about 38.97 units per game second, and the same side, rear and sliding wall limits. Longer paths varied with enemy contact. Six breaks occurred at updates 0, 30, 60, 90, 120 and 150. All 13 planks and 28 collision rows changed. The assisted crossing finished at 256 HP with enemies moved aside. |
| 2A, 2Q and 2U | The 2A opening countdown reached 199 and produced 20 drops at 9 or 10 update intervals. Yuri's 2Q exit fired at 1,800 updates. A separate assisted count from 49 reached the 50-spawn exit first. Both 2U sky rates matched the expected slopes and an assisted near-end run stopped at 1.0. |
| Both 2V routes and 3B | Repeated 2V cues were 108 updates apart with caption indices 54 and 22. The 3B motor commands followed the 240 ms schedule for 6 and 20 pulses. Physical vibration was not measured. |
| Late control return | Assisted position triggers in 3C, 3F and 3G returned control at 210, 90 and 280 updates respectively. |
| Effects | Isolated slots for 75, B5, 6B, 68, 79 and 74 released at post-increment ages 17, 62, 78, 72, 122 and 21, matching Japan. The 6B tail reached 16 instead of 13. C3 released at 21 in a separate test. These checks do not prove natural trigger order. |
| European weather | Japan has a stub for effect 10. In 1C the measured lifetime from 80 down to 20 was 60 PAL updates (2.4 seconds), 60 uncorrected NTSC updates (2 seconds) and 72 corrected NTSC updates (2.4 seconds). wind-v2 predates this last fix and wind-trial uses the final code. After 900 initialization iterations the handler uses the existing draw-only path every sixth update. Other clocks stay at 30. |
| Soft reset | Releasing the combination after 50 updates stayed in play. Holding it for 60 returned to the title. |
| Movie handoffs | Direct entries reached game logic after movie counters 479 in 2I and 2309 in 2T with both caption buffers active. In a separate run starting in the preceding Sky Ninja mission, controller inputs and emulator retries defeated all three targets. No HP or clear flags were set by the test. The game then loaded 2T itself, played through 2309 and reached at least 90 ticks with the map and player loaded. |
| Final ISO boot | Started with no level selector. The opening reached 2994 and returned to the title. Choosing Gokurakumaru and declining the tutorial led through frame 3715 into 1A. Button input, attacking, taking hits, temporary impact slowdown and recovery were observed. A longer retry sequence depleted three of four tracked enemies. The boss and one tracked enemy were still alive when that test ended. |

During testing, changing a live controller instruction through the emulator interface triggered a PCSX2 recompiler failure. That run is excluded. Restoring the pre-edit state and changing controller data only allowed the 1A test to continue with the original input instruction intact. Neither the test hook nor any stage selector is in the disc image. Those earlier captures used assistance. The separate RC5 route above cleared 1A using controller inputs alone.

## Cumulative timing evidence

gameplay.csv inventories 196 paired instruction changes, including 37 added for RC2. Several can implement a single timer. Separate modules cover the global step, seven early 1E edits, bridge, 2Q, 2A, 2U, 2V, doors, 3B, movie buffers and projection. All addresses are EE virtual addresses.

The earlier broad comparison produced 82 numerical candidates. tests/candidates.csv records all dispositions. Seventy now have their reference immediates. Twelve are record indices, stack size, object counts, distribution or data addresses. The 3B limit of 16 is also a European object bound. Raising it to 20 in a previous build was incorrect. Damage, jump tuning and initial player control were left alone.

The separate mission scan in tests/scan-*.csv covers 66 movie archives across 39 suffixes. It aligned 58,142 of 104,448 words in the mission region and paired 188 of 296 detected counter changes. Its goku60 hash is an intermediate baseline. These figures describe pattern matching, not a percentage of completed gameplay. Indirect callbacks, tables and substantially different regional code may escape detection.

| Test | Observed result |
| --- | --- |
| 2H and 2I | Assisted placement at door triggers. Eight 2,048-unit steps on updates 13 through 20, including linked and reversed panels. Final player coordinates and common samples matched Japan on three paths. Collision handoff remained in place. |
| 3B | Assisted activation in both states. Pulses followed the nearest-update schedule for 240 ms intervals with a six-count envelope. |
| 3C and 3G | Moving into the trigger with a position assist produced 210 and 280 updates through control return, matching Japan. A previous working note called stage 27 3E. It is 3C. The actual 3E is stage 57 and its threshold of 50 already matches. |
| 3F | Earlier assisted testing returned input after 90 updates in both 60 Hz versions. The nearby 25 and 30 values distribute objects. |
| Visual effects | Six routines were invoked separately via an unused effect slot in a 2I test session. Each ran through release. The zoom reached focal distance 192 at age 56, reset to 512 at 141 and released at 158. This preserves the European extra hold, rounded from 14 PAL updates to 17. These tests exercise the routines and do not establish natural trigger order. |

## Framing

The live Japanese viewport used center (320,224), scale (1,0.95), focal distance 512 and size 640 by 448. The old conversion left center (256,256), scale (0.75,1) and size 512 by 512. With the revised viewport, center (256,224), scale (0.8,0.95) and 512 by 448 give the same normalized focal lengths as Japan. Only full-screen setup and zoom calls use the new dimensions.

For 2I, matching 25-pixel grayscale patches in 640 by 480 captures gave estimated horizontal and vertical scales of 0.941 and 1.061 before correction. Afterward, 117 background and character matches gave 1.003 and 1.007, with median displacement (0,-2) pixels. HUD regions in 2I and 3E had median offsets of at most one pixel per axis. The 3E camera angle differs between releases and there were too few background matches for a reliable fit there. These comparisons are sampled checks. They do not establish every menu or overlay is safe on every CRT.

## Earlier RC1 normal boot

PCSX2 ran hidden with Null audio, muted output and both card slots disabled. The on-disc executable passed the opening M1 drain at frame 2994, displayed the title and ran attract-mode combat. After returning to the title, simulated controller input selected the tutorial and Yuri. Her selection movie led to stage 69. Dialogue advanced, the ammunition display fell from 004 to 003 after firing and the tutorial advanced to the L1 prompt. No DMA or past-end errors were found in the session log. tests/boot.csv covers the startup counters through title entry. The menu and tutorial observations are visual checks.

## Limits

This is a tested release candidate. The traces span development builds as individual fixes landed. Direct entry, triggered events and selected input tests do not constitute complete runs of both campaigns. Full endings, every transition and skip, memory-card compatibility, physical rumble and audible synchronization remain unverified. PS2 results cover only the reported portions of one US console setup. The character-selection movies have different audio from Europe. END is about 2.77 seconds longer with identical audio payload. The patch has no known repeatable freeze in the tested paths. An absence of failures in those paths does not establish that all regressions are gone.
