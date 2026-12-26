# 7 Blades European 60 Hz edition | RC6

RC6 runs the European game (SLES-50109) at NTSC speed with 448 active lines in 480i. It keeps Konami's European gameplay changes, translations and balance. RC5 is the comparison build that passed Street 1 on a US PS2. RC6 is a separate test candidate awaiting its own hardware run.

## What changed since RC5

The movie decoder now finishes writing the new subtitle packet back to memory before making its address available to the display interrupt. This changes the order of three instructions. The 12 changed bytes are all in SLES_501.09. The startup, Street 1 fix, player controls, graphics layout, scripts, movie files and music data are unchanged.

An interrupt deliberately timed to fall before writeback selected the new packet 37 times out of 37 in RC5 and zero times in RC6. This demonstrates an ordering risk. We have no report of an RC5 console freeze caused by it. [Read the hardware audit](HARDWARE.md) for the test conditions and remaining uncertainties.

## Earlier fixes retained from RC4 and RC5

* **Street 1 passed the opening explosions on a US PS2 with RC5.** A branch in the converted UFO attack routine skipped the instruction that sets up the projectile array. RC5 corrected one byte of RC4 and preserved the attack rhythm. A memory card continue can take you straight back to this level.
* The giant sword special and other screen effects now sample the resized previous frame. Look for a clean windup and burst, especially near the bottom edge.
* The red defeat number and its label sit inside the picture, beside the minimap. The large milestone animation has extra room. Status messages such as Recovery move up with their animated copies.
* The lens flare tests visibility inside the resized depth buffer. RC3's fixes for the Tea shop runner, low sword trails and dust remain in place.
* RC5 keeps the startup tested on a US console with RC3N. The changes since RC3N are limited to 80 drawing instructions and one branch in the European executable. The movie and music files, disc layout and loader code match RC3N.

## Testing on a PS2

Boot the new image with video mode unforced and other conversion patches off. Keep your existing loader settings for the first comparison. Use a separate save slot. In an emulator, keep 100% speed and 4:3. Older save states can restore old code and disc offsets.

1. Once, let the logos and opening play to the title without pressing Start. Repeat with a skip. Watch the captions around the first map transition.
2. In 1B as Gokurakumaru, use the large sword special with a full meter (Circle + Triangle). Watch the bottom edge during the burst and when control returns. The katana test on RC5 did not exercise this specific weapon.
3. Continue past the collapsing bridge to Street 1. Watch both movies on one visit and skip them on another. Wait through the explosions until you can move and the radar responds.
4. If available, try 2I and the transition from the Sky Ninja fight into 2T. Watch for missing letters, frozen captions, a looping soundtrack or a hang at the first playable frame. Both routes through 2V are useful tests with larger level archives.

If a freeze occurs, record the build, loader and core version, storage path, whether the movies were skipped and whether the camera, radar, pause menu or player still respond. A capture of the last frame helped isolate the Street 1 bug.

## Upgrade RC3N, RC4 or RC5

Extract the ZIP and run the following from the extracted folder with Python 3.10 or newer and at least 5 GB free. Use your own input filename. The patcher checks the entire input, writes a separate output and verifies it. For RC3 and earlier builds, use both original discs.

~~~powershell
py -3 patch.py upgrade "7 Blades RC5.iso" "7 Blades RC6.iso"
~~~

| Accepted input | Required SHA-256 |
| --- | --- |
| RC3N | `a4c2e1aa9fd5430d1b2e8519073048ae814561c7c0f1f479359e03bc474b1f0a` |
| RC4 | `e54c418ca0a5b40cad8363909f2ef4cc234d424c303dc2f50a70396d7f77bae0` |
| RC5 | `a72fc80c0a2faa1f8778d1b7902c2f85e724c0889a6d23b90bd21724c2918c66` |

## Build from your two original discs

Extract this folder. Use Python 3.10 or later and 5 GB of free space. No pip packages or internet access are required. Run these commands from the extracted folder, substituting your paths. Use a fresh output filename.

~~~powershell
py -3 patch.py build "Europe.iso" "Japan.iso" "7 Blades 60Hz.iso"
py -3 patch.py verify "7 Blades 60Hz.iso"
~~~

On other systems use python3 in place of py -3. Both inputs must be uncompressed, unmodified 2048-byte-sector DVD images. The builder checks SHA-1 before writing, refuses to overwrite a file, verifies every movie and disc file, then checks the full output against SHA256.txt. After an interrupted build choose a new output name.

| Input | Required SHA-1 |
| --- | --- |
| Europe SLES-50109 | 1919d69221124fd5e89a90481290b8b980547d56 |
| Japan SLPM-65008 | faa45d3fa1d382b6f78ad31463981382885f24c4 |

The tested RC6 image has SHA-256 `2686a5990bf08f21fe4f4ff0f67e0c2d1f52e1a164298cb4eaa298a55894b4b0` and contains 2,273,890 sectors (4,656,926,720 bytes). The archive contains code, data manifests and test measurements. See [TESTING.md](TESTING.md) for commands and earlier evidence.

## Conversion features

* The display runs at NTSC field rate with about 30 gameplay updates per second. European game logic, languages, regional balancing, artwork and stage data remain the base.
* The builder remultiplexes all 94 Japanese video and audio streams with the European embedded data, relocates the movies and updates ISO9660 and UDF. Captions use the original 30-frame timing. A bounded final drain handles the opening M1 movie. Alternating subtitle buffers keep new drawing commands away from an active transfer.
* The shared step, mission events, camera and effect timers are retimed. This includes the 1E bridge, 2A, 2Q, 2H, 2I, 2U, both 2V routes and 3B controller pulses.
* NTSC output uses 448 active lines within 480i, following the Japanese framing. Gameplay keeps the European 512-pixel width. The projection and sprite transforms compensate for the different framebuffer proportions. Movies use a 640-pixel width. No artwork was resampled.
* This is a regional timing conversion. European translation choices, including Japanese calligraphy, remain intact. The Japanese audio and pictures can differ from the European movies, especially the character selections and ending.
