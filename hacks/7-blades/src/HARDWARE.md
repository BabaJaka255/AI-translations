# 7 Blades at 60 Hz | RC5 hardware audit and RC6 test build

**I found one packet ordering problem and no second instance of the Street 1 pointer bug in the paths tested.** RC6 changes when the movie decoder makes a finished subtitle packet available to the display interrupt. The change is preventive. The original European executable also makes the packet available early. No console failure has been traced to it.

RC5 remains the comparison build that passed Street 1 on a US PS2 over UDPFS. On that setup the defeat marker was visible and the katana special looked clean. RC6 has had offline and silent software-emulator testing. It still needs a console run.

## What to test on the PS2

Use the same loader settings and storage path as the successful RC5 run. Boot from the new image with any extra video forcing off. Keep RC5 available and use a separate save slot.

1. Let the opening run without input. It can linger briefly at the end. Confirm that the title appears, then try skipping on another boot.
2. Watch for incomplete captions, a previous line stuck on screen, a black frame that never clears or repeating audio. Try the giant sword special in 1B with a full meter. The earlier katana test leaves this particular weapon unconfirmed.
3. Cross or fall from the bridge, then enter Street 1. Watch both movies on one visit and skip them on another. Check the explosions and radar, then move and attack. If a continue is available, try loading from it too.
4. Later saves near 2I, 2T, either route through 2V, 3B or the final movies are useful. On 2V, test through the map if possible. That route has less spare heap memory than a direct entry.
5. If something freezes, record the build, character, stage, loader settings and last input. Note whether the radar, controller, music or camera still respond. Repeating the same steps on RC5 is the most informative comparison.

## Why the old test passed

In RC4 the branch at EE address `0x303908` jumped to `0x303A08`, bypassing the instruction at `0x303A04` that starts constructing the projectile array address. A countdown could then stand in for a pointer. RC5 restored the correct target. RC6 keeps that branch unchanged.

I repeated the defect by putting only the old branch back into a private instrumented RC6 run. The emulator reached gameplay update 275 even though **nine memory instructions had used bad addresses from update 199**. A check based on reaching the next scene can therefore accept a broken build. With the correct branch all 5,500 samples of the first projectile read stayed between `0x0053D794` and `0x0053D8C4`. The old-branch run reached `0xFFFFE7DA`. The precise bad value depends on the countdown.

A separate instruction test uses the earlier failing input, catches a word read at `0xFFFFE84C` and rejects the bad branch. See `tests/hardware/negative*.csv`, `live-access.csv` and `paths.py`. Addresses below refer to the Emotion Engine unless labeled as disc offsets.

## The change in RC6

The movie thread calls the caption builder at `0x38EA94`. It draws into alternating halves of a 64 KiB allocation. The finished packet contains the graphics commands and an END tag. The display interrupt reads the shared pointer at `0x38CA50` and can send it to GIF DMA channel 2 at `0x38CA5C`. The CPU reads the pointer. The DMA engine reads the referenced packet from memory.

The caption packets use cached main memory. The interrupt can preempt the producer between the pointer store and cache writeback. The PS2SDK's [kernel constants](https://ps2dev.github.io/ps2sdk/kernel_8h.html) identify VBLANK_S and data-cache writeback mode 0. The [EE syscall list](https://www.psdevwiki.com/ps2/Syscalls) identifies the interrupt registration and cache calls. See also the [PS2 memory map](https://psi-rockin.github.io/ps2tek/index.html) and the [PS2SDK DMA submission code](https://github.com/ps2dev/ps2sdk/blob/master/ee/dma/src/dma.c#L177-L202) for the memory aliases and writeback order.

| EE address | RC5 | RC6 |
| --- | --- | --- |
| `0x2F3ECC` | Publish the pointer at `0x51DD04` | Call `FlushCache` at `0x3DFDE0` |
| `0x2F3ED0` | Call `FlushCache` | Set argument 0 in the call's delay slot |
| `0x2F3ED4` | Set argument 0 in the delay slot | Publish the pointer after return |

The wrapper preserves `s0`, which holds the packet address. The null-buffer exit still goes directly to `0x2F3ED8`. The builder checks the expected routine and wrapper before editing them. RC6 adds no call, allocation, spin loop or extra cache flush.

A full comparison of both 4,656,926,720-byte images found **12 differing bytes**, all in `SLES_501.09` at disc offsets `0x1DCECC` through `0x1DCED7` inclusive. The rest of the disc, including the boot declaration, graphics layout, event timing, combat balance, movies and music, matches RC5.

### Interrupt and transfer tests

* A bounded delay before writeback deliberately gave the display interrupt time to run. The pending buffer was selected in 37 of 37 overlap observations on RC5 and 0 of 37 on RC6. Both halves were exercised in the 1E exit and Street 1 movies. This tests ordering directly. It does not estimate the frequency of overlap on a PS2 or prove a stale packet caused a visible failure.
* A separate probe read the GIF channel's control and address registers at the start of caption construction and its control register at submission. It found an idle channel at all 11,929 construction starts and 23,854 submission samples in five clips. A positive control substituted busy status and the candidate address in the probe's temporary registers. It detected all 101 simulated overlaps. Real hardware can have different DMA completion times.
* An ordinary watch-through of the two movies from the same 1E checkpoint matched across all 11,185 recorded rows and 27 fields, including packet checksums, load requests and control state. All six runs in three paired skip trials agreed on the 804 active playback samples and returned control at update 199. One pair matched to the end. Two diverged in gameplay after control returned, including final health. All reached update 2290. These tests do not establish deterministic combat after the handoff.
* A separate cold RC6 boot used only controller input to play from the beginning through Street 1 update 2300. It crossed the bridge, played both transition movies, followed three aircraft attack cycles and passed the music read wrap. The recorded route contains 38,813 callbacks. The harness read game state to steer, discarded audio and disabled both card slots. No state load or memory edit was used on this run.

The timing and address probes were confined to private emulator runs. The RC6 disc contains none of their test instructions or selector redirects.

## How much of the conversion was checked

The starting point was a byte comparison with the unmodified European executable. The verifier reconstructs the RC6 executable from the original and attributes each changed word to a specific build step. It also recreates and checks the RC5 executable by reversing the three-word change.

| Compared with Europe | RC5 | RC6 |
| --- | ---: | ---: |
| Changed words in code | 547 | 550 |
| Changed data words | 25 | 25 |
| Differing executable bytes | 1,055 | 1,067 |
| Changed control transfers in the finished code | 40 | 41 |
| Other changed branch delay slots | 60 | 60 |
| Changed loads and stores | 31 | 32 |

The scan decoded 78,598 transfers in the executable code range, including register jumps and returns. It reviewed 16 direct entries from outside 15 selected rewritten regions and one aligned literal pointing into them, the 3B state 3 dispatch entry. It found no changed delay slot with a direct branch landing on it and no new or touched candidate for the [R5900 short-loop erratum](https://ecos.sourceware.org/ml/binutils/2018-09/msg00398.html). All 27 changed values that fed integer divisors directly were fixed nonzero constants of magnitude at least two. The display setup also passed a nonzero width to a routine using it for division.

A local register analysis followed values to memory addresses and to arguments at 69 call sites in 39 direct callees. It also checked the input registers of 116 changed immediate comparisons. Twenty-three could also influence address calculations. The resulting list contained **93 distinct memory instructions** to observe in execution. The list is in `words.csv`, `calls.csv` and `guards.csv` under `tests/hardware`.

The offline interpreter ran **142,004 cases in 22 groups** and rejected 24 deliberately broken variants. Cases include the bridge release schedule, aircraft attacks, 2H and 2I object tables, 3B vibration and null-target handling, 1C wind particles, effect storage, draw rectangles, depth lookups, control flow through delay slots, counter wraparound and all 65,536 input angles in the table test. The model checks initialization, register widths, allowed writes, address ranges and alignment. It implements the instructions used by these tests and substitutes bounded test routines for selected calls. It does not simulate the entire EE, VU pipeline, caches or IOP.

### Actual addresses during emulation

| Private run | Distinct instructions | Recorded address calculations |
| --- | ---: | ---: |
| 69 instrumented stage entries through update 275 | 29 | 56,457,129 |
| Eight targeted bridge, effect and 3B runs | 84 | 49,188,212 |
| Combined, with overlapping sites counted once | 93 | 105,645,341 |

All observed addresses were in the expected user-memory range and met each instruction's alignment requirement. The tests recorded counts, minima, maxima and the bitwise OR of the addresses so a misaligned intermediate value could not hide between two aligned endpoints. They also checked individual table bounds at sensitive sites. Address counts include repeated uses of shared routines. The same game situation can account for many samples.

* On the bridge a run with forward movement and a deliberate fall both reached update 912. Falling to Y = −55 exercised nine extra instructions for the submerged path.
* Four isolated effects were started in a free slot during 1B. For effect 68 the two small array sites each recorded 128 writes. The two larger loops each recorded four batches of 640 entries. The 6B ring produced 416 observations at each of six sites. The C5 and C6 lookups stayed inside the intended nine-, ten- and eight-element tables.
* In a long 3B test, keeping the player alive with seven health refills allowed the game's own script to reach state 3 at update 6607. All 72 reads at `0x348BFC` used `0x004BCF04`, the selected target at `0x004BCE70` plus 148. The instrumented image is used only for address checks. It changes execution cost and can affect fight outcomes.
* One 3J entry showed health 65533 when read as an unsigned halfword. Its signed value was −3. Repeating the run with and without the probes reached the Continue prompt and restored play on each attempt. Another 3B run without health refills reached Continue and resumed the fight as well.

The test covers those sites with the inputs described, including many paths through unmodified helpers. It cannot exclude an in-range pointer to the wrong object, an unseen call through a register, or a rare race. A preexisting trigonometry boundary case can read the aligned word immediately before the sine table. That address is in zero-initialized storage and was zero in the checked snapshots. The new 6B angle input stays away from that boundary. No lookup code was changed.

### Additional pointer review

An address below the start of the executable can still be valid. The bridge runs exposed a cluster of writes near `0x001FFA14`. I traced the owner pointer and both saved return addresses on two more runs. All 200 such calls originated at `0x2FFC6C` or `0x3000EC` via `0x3BD310` and `0x3BB1B0`. The objects start at offsets `0x20` and `0x30` in the bridge routine's `0x520`-byte stack frame. The writes fit in that frame. The direct bridge calls at `0x2FE5C4` and `0x2FFD80` used the player object. The relevant calls and stack sizes match the original European code.

## Movies, level archives and transitions

The all-movie sweep and the stage checks serve different purposes. A private filename substitution let the decoder take each stream through the same playback slot with level loading disabled. Separately, every movie was observed at its own game call site across the stage, map, character-selection and ending runs. Testing all entries involved redirecting the initial selector in private emulator memory. The game still performed the subsequent film playback, level loading and scene initialization. Both campaigns still need uninterrupted console playthroughs.

| Test | Result |
| --- | --- |
| 94 isolated playback probes | All returned. 356,086 active samples and 555 checks of both video command buffers. |
| 69 direct stage entries with early skips | All reached update 275. Fifty took a Start request at counter 6. Nineteen were automatic loading sequences. |
| Same 69 entries without voluntary skips | All reached update 360. Checked 231,748 caption packet samples and 541 complete video chain pairs. |
| 32 map transitions | All reached update 275 in their destination. Checked 53 playback segments and 114,119 caption packet samples. |
| Character selection | Two fresh controller-only boots chose different characters, played their selection movies and reached update 300 in their respective first stages. |
| Endings | Both final sequences and credits reached the clear-data save question. Separate skip runs declined the save and returned to the title flow. |

The longest map case was selector 107. The first harness limit of 24,600 callbacks expired while the second movie was still progressing. A longer run finished `G0400` and `G0401`, loaded `G0410_3J` and reached update 275 in 28,113 callbacks. There was no game change between attempts.

### Disc and heap bounds

* The ISO9660 and UDF directories agreed on all 155 file locations and sizes. All 144 recorded entries in the game's boot index, including 94 movies, matched the disc. The two relocated tail files were verified separately. Rounding each stream to 32-sector reads and allowing another 80 sectors left a minimum margin of 144 sectors before the last UDF sector. This uses the game's observed read sizes. A loader can use its own buffering.
* The offline loader executed the European data callback for every one of 191,462 level-data packets in four configurations. It tested fresh and cached indexes at both the normal and map-adjusted heap limits. The tests checked the 128 KiB input ring, copy bounds, allocation rounding and restoration of the high heap pointer. They also rejected a deliberately undersized allocation at the allocator boundary.
* All 14,838 entries across 66 distinct archives were accounted for. At least 844 extra bytes were available after the final member of each archive, which matters for completion of the loader. In emulator memory, the normalized sector tables and data bodies matched the files through the end of the last member. Street 1 alone has 508 members.
* The map path placed level data 172,864 bytes lower than direct entry. The smallest measured gap between live allocations was 1,427,456 bytes for direct entry and 1,255,040 bytes after the map, on 2V. Reserving a full 2,048-byte subtitle script on the low side still left 1,252,992 bytes in the tightest modeled case. These measurements cover only the gap between the two allocations.
* Sampled gameplay used the expected 512 × 448 surfaces, alternating color pages 0 and 56, depth page 112 and bottom scissor row 447. The movie paths used 640 × 320 or 640 × 448 source video. Their field chains required 77,024 and 107,744 bytes respectively. The larger format leaves 1,568 bytes in its allocated half. The checks verified command boundaries, alignment, references and termination.

### Decoder end conditions and subtitles

Eighteen loading-only files automatically ended at counter 12 in the isolated probe because stage loading was disabled. Their full loader behavior was checked separately. Of the other 76 files, 74 reached their nominal final zero-based counter. The remaining two were compared with both source discs.

* The Japanese opening reached decoder counter 2994 with an empty queue and remained there until the test stopped after 901 repeats. RC6 reached the same value and exited after 146 repeats. The original 25 fps European opening exited normally. The existing timeout tests the exact M1 length and final counter, then uses elapsed CP0 Count. The code tests include wraparound and all 94 file lengths. The timeout was left unchanged.
* On Gokurakumaru's 2D film the highest sampled internal decoder value was 3279 on Japan and RC6. The RC6 caption counter reached 3280 before returning to the game. The nominal last index is 3281. The level archive loaded completely. This observation does not establish that every final picture was displayed.
* The other comparison clips were the Tea shop transition and Street 1 introduction. Two longer pauses seen once in the sweep did not recur in the paired channel-probe and uninstrumented repeats. The four internal decoder peaks agreed between Japanese and converted playback.
* The packet tests ran 3,650 cues from 216 English, French and German scripts, checking source bounds, copies, glyph regions and the end of each graphics command chain. The largest line contained 47 bytes. The largest packets used 5,568, 6,208 and 5,968 bytes respectively in a 32,768-byte half. Four overlapping cue schedules and nine late placeholder cues were also exercised. The patch leaves their timing and wording alone.
* Extra playback tests exercised the largest French and German packets, the longest unpacked script, the chapter openings and both endings. All 73,852 sampled packet checksums in those runs matched the independently reconstructed commands. This checks the drawing commands and their timing at the sampled counters. It cannot establish that the real GS fetched every field correctly.

## Rechecking this release

See `TESTING.md` for commands. The default hardware verifier checks saved measurements. With the disc paths it also reconstructs the executable, tests changed paths and recomputes the stream and subtitle results. The optional RC5 argument enables the full two-image comparison. Run with Python assertions enabled.

The package includes test code and measurement tables. It does not include game images, extracted game assets, memory snapshots, BIOS files or the local emulator harness. The recorded probes can be checked without launching an emulator. Recreating their live observations requires a separate instrumented setup.

**Limits.** The Street 1 result on a physical machine comes from the earlier RC5 run. Neither an emulator nor the instruction tests can certify real cache timing, DMA contention, controller vibration, IOP scheduling, network delivery, memory-card writes, CRT overscan or audible sync. The most valuable remaining check is a same-settings comparison of RC5 and RC6 on the PS2.
