OUTPUT_ARCH(mips)
SECTIONS {
  . = 0x800A1998;
  .text 0x800A1998 : { entry.o(.text) *(.text*) }
  .rodata : { *(.rodata*) }
  .data : { *(.data*) *(.sdata*) *(.sbss*) *(.scommon) *(.bss*) *(COMMON) . = ALIGN(16); }
  /DISCARD/ : { *(.MIPS.abiflags) *(.reginfo) *(.pdr) *(.comment) *(.gnu.attributes) *(.mdebug*) }
}
