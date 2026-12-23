# gLowCost Geiger, Rev A (superseded)

The first design: ATtiny1616, 4-stage ladder. It was never built. The current design is in the [main README](../readme.md).

A 3.3 V Geiger module for an SBM-20. An ATtiny1616 PWM-drives a boost into a 4-stage Cockcroft–Walton ladder, counts pulses, and regulates the tube voltage from PA6. Power and I²C come in on STEMMA QT. TTL is a test point. Enable is firmware.

> Prototype. The board matches this schematic's parts. New nets are not fully routed, and the high-voltage design is not bench-qualified.

![Signal flow](images/signal-flow.png)

## Schematic

![Schematic](images/schematic.png)

![Power and I2C](images/sch-power.png)

![MCU](images/sch-mcu.png)

![Boost and multiplier](images/sch-boost.png)

![Tube and pulse](images/sch-tube.png)

STEMMA QT pins are 1 GND, 2 3V3, 3 SDA, 4 SCL. Open address straps read `0x2F`; bridging A0, A1, or both selects `0x30`, `0x31`, or `0x32`.

| Net | Pin |
| --- | --- |
| Collector / count | PA2 |
| HV sense | PA6 |
| SDA / SCL | PB1 / PB0 |
| A0 / A1 | PC0 / PC1 |
| HV PWM | PB2 |
| UART TX | PA1 |
| UPDI | PA0 |
| TTL | TP4, from the collector through R24 |

PA3, PA4, PA5, PA7, PB3, PB4, PB5, PC2, and PC3 are no-connect. PA4 and PA5 are not I²C on this part.

Q3 is a TN2404K-T1-GE3 (240 V, SOT-23, 1 gate, 2 source, 3 drain). L1 is a YNR6045-102M, 1 mH, 4.5 Ω. The ladder is 10 nF C0G 630 V and BAV21W, pin 1 cathode. Both tube ends are JLC C19184098 (MY-AA-03). A printed spacer holds the SBM-20. J4 and J5 are SM04B-SRSS-TB (C160404) on the stock 1.00 mm JST SH footprint. C11, across VDD, is 100 nF, 50 V, X7R, 0603 (CL10B104KB8NNNC, C1591).

## High voltage

ngspice, 3.3 V, 1 µA, re-run 2026-09-21. The deck’s sense clamp is the firmware loop, not a comparator on the board. Numbers: [`docs/sim/results.csv`](sim/results.csv), [`docs/sim/duty-sweep.csv`](sim/duty-sweep.csv).

| At 3.3 V, 1 µA | |
| --- | --- |
| Tube voltage, 150–190 ms | 399 V (396–404 V) |
| Time to ~396 V | 30 ms |
| Switch peak | 106 V |
| Inductor peak | 62 mA |
| Input current | 2.35 mA |

![Startup](images/sim-startup.png)

![Load](images/sim-load-sweep.png)

![Duty](images/sim-duty-sweep.png)

From 2% to 12% the plant rises about 30.5 V per percent of duty, about 1.5 V per timer count. The model holds 399 V once the sense node reaches 1.242 V. With that clamp removed, 20% duty runs to 604 V and the switch node to 155 V. TN2404K is 240 V, so that fault is inside the drain rating. Firmware stays at 0% until the host enables it, then starts at 1% and steps one count every 10 ms until PA6 is near 386. Duty cannot pass 20% (CMP2 400). Codes 405 and 376 remain the trip and the recover point.

![Readback](images/sim-readback.png)

| | Code | 3.135 V | 3.3 V | 3.465 V |
| --- | --- | --- | --- | --- |
| Recover | 376 | 370 V | 390 V | 409 V |
| 400 V | 386 | 380 V | 400 V | 420 V |
| Trip | 405 | 399 V | 420 V | 441 V |

The ADC reference is VDD, so those codes move about ±5% with the rail.

![Pulse](images/sim-pulse.png)

![Faults](images/sim-protection.png)

The fault traces follow the firmware. With the sense path open, nothing trips, so the converter sits at the 20% ceiling until the latch. With PA6 working, the duty clears when that divider crosses the trip. The ceiling traces start already at 20%; the climb from 1% takes about 3.8 s. After a real trip the firmware starts again at 1% once PA6 falls to code 376. This trip trace leaves the duty off.

| Case | Peak tube voltage |
| --- | --- |
| Enable held off | 1.7 V |
| Sense open, 20% for 200 ms, then latch | 705 V, switch 179 V |
| PA6 reaches the trip | 423 V, then the duty stays off |
| 1 kΩ across the tube, 20% for 200 ms, then latch | 281 V |

```bash
python3 scripts/simulate.py
python3 scripts/duty_sweep.py
```

## Firmware

`firmware/main.c` is the I²C slave and the HV loop. Boot leaves the boost off. A write to CTRL bit 0 starts at 1% and steps duty until PA6 is near code 386 (~400 V at 3.3 V). Trip is 405, recover is 376, and a 20% ceiling that still reads low latches off. Counts are a running total plus the previous second, on the strapped address (`0x2F` open). The register map is in [`firmware/README.md`](../firmware/README.md). Build with `make -C firmware` (`avr-gcc`, UPDI).

## Board

The outline is 120 × 48 mm. J2 and J3 are both JLC C19184098, at the ends of the SBM-20. The ATtiny, inductor, switch, and STEMMA QT connectors sit on the bay along the lower edge. Multiplier copper was kept where it still matched the sheet. DRC reports 56 open connections, so the new nets are not fully routed. The 0.4 mm VQFN is tighter than the 0.25 mm clearance rule. Creepage is not fab-qualified. Discharge the multiplier before handling. The printed spacer is not in the board file.

![Top](images/board-top.png)

![Bottom](images/board-bottom.png)
