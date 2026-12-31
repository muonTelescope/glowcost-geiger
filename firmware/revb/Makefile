# make: build/geiger.bin and .elf    make test: logic tests on this computer, then the real binary in the chip emulator
CC = riscv64-elf-gcc
F = -march=rv32imac_zicsr -mabi=ilp32 -Os -g -std=c11 -Wall -Wextra -Werror -ffreestanding -ffunction-sections -fno-tree-loop-distribute-patterns -msmall-data-limit=0
SRC = start.S main.c logic.c shell.c usb.c fx.c
all: build/geiger.bin
build/geiger.elf: $(SRC) $(wildcard *.h) link.ld lights.h | build
	$(CC) $(F) -nostdlib -T link.ld -Wl,--gc-sections,-Map=build/geiger.map -Wl,--no-warn-rwx-segments $(SRC) -lgcc -o $@
	riscv64-elf-size $@
build/geiger.bin: build/geiger.elf
	riscv64-elf-objcopy -O binary $< $@
diag: build/diag.bin
build/diag.bin: $(SRC) $(wildcard *.h) link.ld lights.h | build
	$(CC) $(F) -DDIAG -nostdlib -T link.ld -Wl,--gc-sections -Wl,--no-warn-rwx-segments $(SRC) -lgcc -o build/diag.elf
	riscv64-elf-objcopy -O binary build/diag.elf $@
lights.h: lights.py ../../pcb/revb/circuit.py
	python3 lights.py
build:
	mkdir -p build
build/logic_test: test/logic_test.c logic.c shell.c fx.c logic.h regs.h shell.h fx.h ledpos.h | build
	cc -std=c11 -g -O1 -Wall -Wextra -Wno-missing-field-initializers -Werror -fsanitize=address,undefined -I. test/logic_test.c logic.c shell.c fx.c -lm -o $@
build/emu: test/emu.c regs.h lights.h | build
	cc -std=gnu11 -g -O2 -Wall -Wextra -I. test/emu.c -lm -o $@
test: build/logic_test build/emu build/geiger.bin
	build/logic_test
	build/emu build/geiger.bin
strips: | build
	cc -std=c11 -O1 -Wall -Wextra -I. test/fx_strip.c fx.c -o build/fx_strip && build/fx_strip build
trace: | build
	cc -std=c11 -O1 -w -I. test/trace.c logic.c shell.c -lm -o build/trace && build/trace > ../../sim/revb/loop.csv
clean:
	rm -rf build
.PHONY: all diag test trace strips clean
