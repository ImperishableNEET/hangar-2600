ENTRY(frame)
SECTIONS {
 . = 0x1800;
 .text : { *(.entry) *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.ARM.exidx*) *(.comment*) }
}
