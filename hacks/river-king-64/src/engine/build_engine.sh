#!/bin/sh
set -e
cd "$(dirname "$0")"
CF="$EXTRA -march=vr4300 -mfix4300 -mabi=32 -mno-abicalls -fno-pic -G0 -O2 -EB -ffreestanding -fno-builtin -nostdlib -fno-common -fno-zero-initialized-in-bss -Wall"
mips-linux-gnu-gcc $CF -c textengine.c -o textengine.o
mips-linux-gnu-as -march=vr4300 -EB -mabi=32 entry.s -o entry.o
mips-linux-gnu-ld -EB -T link.ld entry.o textengine.o -o engine.elf -Map engine.map
mips-linux-gnu-objcopy -O binary engine.elf engine.bin
mips-linux-gnu-nm -n engine.elf > engine.sym
