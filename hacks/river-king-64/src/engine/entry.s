    .set noreorder
    .section .text
    .globl en_entry_msg
en_entry_msg:
    j en_msg
    nop
    .globl en_entry_label
en_entry_label:
    j en_label
    nop

# Input snapshot (tools/build.py input_patch): the boot input consumer (0x8000381C) read the
# button words 0x8016407A (held since last frame) and 0x8016C2E2 (newly pressed) all through its
# body and cleared them at the end, so a controller read finishing in between lost the press.
# in_snap copies and clears them (and the new-data flag 0x800C368C) at the start, interrupts off;
# the consumer's loads are pointed at g_in / g_in+2.
    .globl in_snap
in_snap:
    mfc0  $t3, $12
    li    $t2, -2
    and   $t2, $t3, $t2
    mtc0  $t2, $12
    nop
    nop
    lui   $t0, 0x8016
    lhu   $t1, 0x407A($t0)
    sh    $zero, 0x407A($t0)
    lui   $t0, 0x8017
    lhu   $t2, -0x3D1E($t0)
    sh    $zero, -0x3D1E($t0)
    lui   $t0, 0x800C
    sh    $zero, 0x368C($t0)
    lui   $t0, %hi(g_in)
    sh    $t1, %lo(g_in)($t0)
    sh    $t2, %lo(g_in+2)($t0)
    mtc0  $t3, $12
    nop
    lui   $v0, 0x8016
    j     0x80003858
    lw    $v0, 0x6C00($v0)

    .section .data
    .globl g_in
    .balign 4
g_in:
    .half 0, 0
