# Firmware for board 0v1 (CH32X035F8U6)

Runs the 400 V supply, counts pulses, drives the 42 lights, and answers on I²C and USB. It runs on the first real board (31 December 2026): USB, updates over USB, saved settings, all 42 lights and the 400 V supply work. As built, the supply reaches only 370 V; with R15 removed it holds 400 V (`sim/revb/README.md`). The tube input and I²C have only run in the emulator so far.

```
make            # builds build/geiger.bin (needs riscv64-elf-gcc, from Homebrew)
make test       # logic tests on the computer, then the real binary in the emulator
```

## Loading it

```
python3 flash.py build/geiger.bin       # needs only libusb, from Homebrew
```

- **New board:** start the command, then plug the board in. A blank chip waits in its USB loader for about 10 seconds.
- **Board with firmware 0x11 or later:** just run the command. It sends `boot` over USB and the chip restarts into its loader.
- **Neither works:** bridge the BOOT link while plugging in.
- macOS may ask to allow the accessory, separately for the loader and for the running board.

Debug port, not tried yet: a WCH-LinkE on the TC2030 pads or the pads underneath, during the first 200 ms after power-up. After that the two debug pins become I²C.

`make diag` builds a version for USB trouble. If USB does not come up in 12 seconds it stores the USB events and main registers at 0x8000 and restarts into the loader. Once USB works, `p 8000` prints 8 words from there, and `flash.py --decode` explains a saved copy. With the supply off, `t PERIOD` (hex, in 1/48 µs, 3c0 to 960) tries another switching rate. `bench/bench.py` measures the supply of a real board this way. It turns the high voltage on, so read its first lines before using it.

## Behaviour

- **High voltage is off after every reset.** Writing 1 to `CTRL` turns it on; 400 V takes about 1 second.
- The loop runs every 5 ms, never drives the switch longer than 20 µs, and corrects for the 3.3 V rail with the chip's 1.2 V reference.
- It switches off and stays off until `CTRL` is written 0 if the voltage passes 450 V (or 430 V for 50 ms), the sense connection is open, full drive leaves it below 330 V for 1 second, or the ADC stops.
- Between 330 V and the target it keeps counting at full drive, and the ready flag in `STATUS` stays off.
- A watchdog resets the chip if the loop stops, which also turns the voltage off.
- Pulses closer than 100 µs count as one.
- After a reset the lights loop through the effects until a host sets one.

## Light effects

After a reset the board shows each effect for 14 s: 1 comets, 2 breathing, 3 ripples, 4 swell, 5 scanner, 6 crossing lights, 7 twinkling, 8 radioactive decay (each light goes out at random), 9 fill and drain, 10 particle tracks, 11 heartbeat. Every counted pulse adds a spark on top. `fx 8` holds one, `fx 0` loops again.

![The effects over time](../../docs/images/revb/light-effects.png)

Each strip is one effect, from 1 at the top to 11: time runs to the right for 14 s, and the 42 lights are stacked in order round the ring. Drawn from the firmware's own code by `make strips`.

## Pulse shapes

The controller measures more than the count:

- **Length** of every pulse at the pin, in 0.25 µs steps, by the timer. `shape` prints how many fell in each 2 µs step.
- **Time since the pulse before**, in steps of 1 µs below 15 ms and 1 ms above.
- **Shape** of most pulses: 48 readings of the pin, one every 1.42 µs, starting about 8 µs after the edge. Pulses that arrive while the converter reads the supply (about 5 % of the time) or is still busy with the last shape get only a length.

`stream 1` prints all of this as it happens; `bench/pulses.py` saves it. `check` sends a test pulse through the pin's own pull-up, with the supply off.

The start of the pulse is not recorded and its top is cut off, because the pin clamps at about 3.6 V. The length still grows with the charge in the pulse. A Geiger tube gives nearly the same pulse whatever the particle, so none of this shows energy or particle type. It can show the tube's dead and recovery time, extra pulses that follow a real one, interference, and a tube that is ageing or running at the wrong voltage. No tube has been measured yet.

## Registers

I²C address `0x2F`, plus 1 and 2 for the links underneath, or the stored address. Write the register number, then read or write; the number moves on by itself. Multi-byte values are low byte first and are frozen at the start of each read.

| Reg | Name | | Meaning |
|---|---|---|---|
| 0x00 | ID | R | 0x47 |
| 0x01 | FW | R | 0x12 |
| 0x02 | STATUS | R | 1 voltage on, 2 over-voltage, 4 ready, 8 failed, 16 USB open, 32 last reset was the watchdog |
| 0x03 | CTRL | RW | 1 = high voltage on |
| 0x04 | COUNT | R | total pulses, 32 bit |
| 0x08 | CPS | R | pulses in the last second, 16 bit |
| 0x0A | HV | R | tube voltage in 0.1 V, 16 bit |
| 0x0C | ONTIME | R | switch on-time in 1/48 µs, 16 bit |
| 0x0E | TARGET | RW | target in 0.1 V, 3000 to 4200, 16 bit; takes effect on the high byte |
| 0x10 | TUBE | R | tube type |
| 0x11 | CMD | W | 0xA5 clears the count, 0x5A stores address and calibration |
| 0x12 | VDD | R | 3.3 V rail in mV, 16 bit |
| 0x14 | CPM | R | pulses in the last minute, 16 bit |
| 0x16 | UPTIME | R | seconds, 32 bit |
| 0x1A | ADDR | RW | own address, 0 = use the links; used from the next reset once stored |
| 0x1B | CAL | RW | voltage correction in 0.1 %, −50 to 50 |
| 0x1C | LEDMODE | RW | 0 lights as written, 1 flash on each pulse, 2 loop through the effects (after a reset), 3 to 13 hold effect 1 to 11. Writing any light goes back to 0 |
| 0x1D | BRIGHT | RW | overall brightness |
| 0x1E | FAULT | R | 1 no sense signal, 2 voltage too low, 3 ADC |
| 0x20 to 0x49 | LED | RW | brightness of lights 1 to 42 |
| 0x4A | WIDTH | R | average length of recent pulses, 0.25 µs, 16 bit |

## USB

A serial port. It prints one line a second (`s=5 count=1081 cps=333 cpm=1081 hv=400.1 status=0x15 fault=0 width=20.0`) and takes these commands: `hv 1`, `hv 0`, `clear`, `all N`, `led N V`, `fx N`, `shape`, `stream 0|1`, `check`, `r REG N`, `w REG V ...`, `save`, `boot`.

The USB ID 1209:0001 is for private testing only. Get a real one before giving boards to anyone.

## What the tests cover

`test/logic_test.c` runs the control loop against a model of the supply, from the weakest to the strongest board in the tolerance simulation: start-up, jumps in tube current, faults, pulse counting, and random register and command input.
`test/emu.c` runs the actual binary on a model of the chip: clocks, pins, I²C, USB, flash, watchdog and every light. The model was written from the same manual as the firmware, so a misreading of the manual would pass both. That happened once: the real chip reports an old endpoint number with a USB SETUP packet, which the first firmware took for a packet to another endpoint and ignored. The emulator now does the same. Bring the first board up with the clip empty and a high-impedance probe.
