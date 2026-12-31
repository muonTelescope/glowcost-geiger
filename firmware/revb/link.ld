OUTPUT_ARCH(riscv)
ENTRY(_start)
/* The last 256-byte page, 0xF700, holds the saved settings. */
MEMORY { FLASH (rx) : ORIGIN = 0, LENGTH = 62K - 256
         RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 20K }
SECTIONS {
    .text : { KEEP(*(.init)) *(.text*) *(.rodata* .srodata*) . = ALIGN(4); } > FLASH
    _data_load = LOADADDR(.data);
    .data : { . = ALIGN(4); _data = .; __global_pointer$ = . + 0x800; *(.data* .sdata*) . = ALIGN(4); _edata = .; } > RAM AT > FLASH
    .bss (NOLOAD) : { _bss = .; *(.sbss* .bss* COMMON) . = ALIGN(4); _ebss = .; } > RAM
    .noinit (NOLOAD) : { . = ALIGN(4); *(.noinit*) . = ALIGN(4); } > RAM
    _stack = ORIGIN(RAM) + LENGTH(RAM);
    ASSERT(_stack - ADDR(.noinit) - SIZEOF(.noinit) > 2048, "less than 2 KB left for the stack")
}
