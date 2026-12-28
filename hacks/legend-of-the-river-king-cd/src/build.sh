#!/bin/sh
# Build and verify the English data track and both distribution patches.
set -eu
cd "$(dirname "$0")"
TRACK="${KS_TRACK:-rom/Kawa no Nushitsuri - Shizen-ha (Japan) (Track 02).bin}"
NAME=KawaNoNushiTsuriShizenha_EN_v1.0.1

# Validate before writing any generated files, including the Japanese dump.
python3 tools/track.py "$TRACK"
mkdir -p out_build
cp "$TRACK" out_build/track02.bin
python3 tools/extract_iso.py out_build/track02.bin out_build/data.iso
python3 tools/dump_script.py out_build/data.iso out
python3 tools/build_patch.py out_build/track02.bin out_build/en_track02.bin
python3 tools/verify_release.py out_build/track02.bin out_build/en_track02.bin
python3 tools/export_script.py

# xdelta stores the source and target names. Use the same relative names every time.
python3 tools/make_ips.py out_build/track02.bin out_build/en_track02.bin "out_build/$NAME.ips"
cd out_build
xdelta3 -e -f -S lzma -s track02.bin en_track02.bin "$NAME.xdelta"
