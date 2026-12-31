# 400 V supply simulations (board 0v1)

Run 2026-12-23 with ngspice on chimera. `./ch.sh <script>.py > <file>` repeats any of them, each in about a minute.

**Choice: boost plus two multiplier stages (three levels of 133 V).** 5 diodes, 5 capacitors, 1 mH inductor, MMBTA42 transistor, 47 nF drive capacitor, and one SMAJ400A limiter diode on the 400 V output. PWM is 20 kHz, about 13 µs on in normal use, 20 µs at most.

## Which circuit (`sweep.py`)

Current delivered at 400 V with a 15 µs on-time. The two resistor chains need 20 µA.

| Levels | Diodes + capacitors | Delivered | 3.3 V input | Efficiency | Switch peak | Verdict |
|---|---|---|---|---|---|---|
| 2 | 3 + 3 | 15 µA | 4.3 mA | 42 % | 200 V | too weak here; 250 V diodes run at 200 V |
| **3** | **5 + 5** | **35 µA** | **5.8 mA** | **72 %** | **134 V** | **chosen** |
| 4 | 7 + 7 | 41 µA | 6.4 mA | 78 % | 101 V | works, but more parts |

A single-stage boost was not simulated: the switch would see the full 400 V, and no suitable part that a 3.3 V pin can drive turned up in the JLCPCB search.

## Chosen circuit

| Check | Result |
|---|---|
| Time to 380 V | 29 ms at a fixed 15 µs on-time (firmware will ramp more slowly) |
| Input current at 400 V, no tube current | 4 mA |
| Ripple on the 400 V | 0.9 V |
| Ripple put on Muon3's 3.3 V rail | 0.3 mV with 10 Ω + 22 µF input filter (2 mV with 1 Ω) |
| Fall to 50 V after power-off | 0.26 s; 0.51 s with one resistor chain broken |
| Worst of 40 random boards, 47 nF drive capacitor | 50 µA at 20 µs, 70 µA at 24 µs |

## Faults

| Fault | Result |
|---|---|
| Sense open, 25 µs on-time, no limiter | 694 V, switch 232 V |
| The same, with SMAJ400A at its highest / lowest breakdown | 495 V / 448 V, switch 167 V |
| Pin stuck high | one 99 mA pulse, then off |
| PWM stuck at half duty, output at 494 V | limiter absorbs up to 76 µA, about 40 mW |
| Shorted diode or capacitor in the multiplier, one at a time | no current reaches the output |
| Tube shorted | 338 V, limited by the 5.1 MΩ resistor |
| Shorted switch or first capacitor | about 200 mA from Muon3 through the 10 Ω resistor |

## What this changes in the design

- **The limiter diode is required.** Limiting by circuit design alone does not keep the voltage under 500 V.
- **Drive capacitor 47 nF, not 22 nF.** At 22 nF a weak board delivered as little as 3.5 µA at 24 µs, less than at 20 µs. More on-time then gives less power, and the control loop would push the wrong way.
- **Cap the on-time at 20 µs.** With 47 nF, 1 of the 40 boards still delivered less at 24 µs (72 µA) than at 20 µs (81 µA).
  On-times between 13 and 20 µs were not checked board by board.
- **The voltage reading needs a reference better than the 3.3 V rail.** Spread for 99.8 % of boards: 390 to 410 V with a 1 % rail, 375 to 425 V with a 5 % rail, 385 to 415 V with a 2.5 % reference. The CH32X035 reference is ±3.3 % by data sheet.
- **The 10 Ω input resistor burns about 0.4 W if the switch shorts.** Use a small resettable fuse in its place, or a resistor rated for it.

## The circuit as drawn (`final.py`, `pulse.py`)

Later changes for cost: 100 nF drive capacitor, 1 kΩ base resistor, BAV21 reset diode, 5.1 kΩ pull-down, and a resettable fuse (1.6 to 15 Ω) instead of the 10 Ω resistor. These replace the 47 nF choice above.

| Check, 40 random boards at 3.0 to 3.465 V | 47 nF | 100 nF (chosen) |
|---|---|---|
| Weakest board at 20 µs | 35 µA | 35 µA |
| Boards where 20 µs gives less than 16 µs | 2 | 0 |
| Pin stuck high | 94 mA pulse, then off | 120 mA pulse, then off |
| Full drive at 20 µs, limiter at its highest breakdown | 495 V, switch 166 V | 495 V, switch 166 V |

Pulse input without a transistor: 0.5 to 2 nC gives 3.6 V at the pin for 9 to 36 µs. A 0.2 nC pulse reaches only 2.2 V and could be missed. The leaflet's 50 V minimum pulse is about 0.5 nC with 9 pF of tube and wiring. Switching noise is 0.56 V with 0.2 pF of coupling, so keep the cathode trace away from the switch.

## Narrow board: flat inductor and noise (`flat.py`, `couple2.py`)

The board under the tube uses a flat 1 mH, 13 Ω inductor (CBC3225T102KR).

| Check, 40 random boards at 3.0 to 3.465 V | Result |
|---|---|
| Weakest / median board at 20 µs | 32 µA / 42 µA (20 µA needed) |
| Boards where 20 µs gives less than 16 µs | 0 |
| Boards where 24 µs gives less than 20 µs | 8, so 20 µs stays the cap |
| Peak inductor current | 61 mA (rated 100 mA) |
| Runaway with the limiter | 494 V, switch 166 V |

The switching parts sit beside the tube's shell. A 2D field solve of each piece adds up to 0.18 pF, which puts 0.52 V of noise on the pulse pin. The pin switches at about 1.7 V. Twice the coupling still passes (1.03 V); four times does not (2.04 V). This is with the tube 6.9 mm above the board, as in the final case.

Eight optional magnets in the base put at most 7.1 mT on the tube's axis when the counter sits on steel, and 4.9 mT in air. Each pulls about 2.8 N on thick flat steel through 0.7 mm (`magnets.py`, charge-sheet model of N42 discs).

The 42 light lines do not change this much: on the final layout they couple 0.45 pF·V per edge (worst case 0.53) against 26 for the supply, about 2 % (`couple3.py`).

## Waveforms (`waves.py`) and charts

`waves.py` runs the circuit as drawn and saves the traces: 380 V after 37 ms at a fixed 15 µs, 134 V at the switch, 42 mA peak in the inductor, 494 V with the sense open and the limiter fitted. `loop.csv` is the firmware's own control code against the supply model (`make trace` in `firmware/revb`). `./plots.sh` redraws every chart in `docs/images/revb`.

## Electric field and heat (`fields.py`)

`./fields.sh` runs both on chimera in under a minute and writes `fields.npz` and `fields.txt`.

- **Electric field:** cross-section at the limiter diode, treating parts as long bars. 283 V/mm at the anode, at most about 250 V/mm in open air. Air breaks down near 3000 V/mm. Corners will be higher.
- **Heat:** the board as a sheet with copper spreading, losing heat to still air through the case. Copper is derated by hand because tracks cut it up. Hottest spot above the room: 1.6 °C on Muon3 with the lights off (27 mW), 5.1 °C on USB with all lights on (91 mW), 5.2 °C with the sense broken and full drive (88 mW).

## Limits of these results

- Typical transistor and diode models, not the exact JLCPCB parts. The transistor model has no breakdown, so its 167 V fault peak was compared with the 300 V rating by hand.
- Assumed: 25 pF inductor capacitance (10 to 50 pF in the random runs), 25 % X7R loss at 200 V, Muon3's regulator and cable impedance, no inductor saturation, no leakage across a dirty board.
- 40 random boards show the trend, not a production yield.
- The first real board gives about a third of the current simulated above; see the next section.

## The first real board

One board, 31 December 2026, no tube, USB power. Voltages are the board's own reading, with no outside check. Data in `measured/`, taken by `firmware/revb/bench/bench.py`, charts drawn by `measured.sh`.

![Highest voltage by switching rate](../../docs/images/revb/board1-rates.png)
![On-time needed for each voltage](../../docs/images/revb/board1-ontime.png)
![Switching on and off](../../docs/images/revb/board1-start-stop.png)
![Holding the working voltage](../../docs/images/revb/board1-hold.png)

| | As built | R15 removed |
|---|---|---|
| Highest voltage at 20 kHz, the design rate | 344 V | 378 V |
| Highest voltage at 30 kHz, used from firmware 0x12 | 370 V | **420 V** (8 s; `ceiling_420.csv`) |
| Held for 47 s | 360.0 V, 357 to 363 V | 400.0 V, 397 to 403 V |
| On-time for that, limit 20 µs | 18.6 µs | 18.7 µs |
| False counts, all 42 lights on or off | 0 | 0 |
| Below 60 V after switching off | 0.31 s | 0.62 s |
| Below 10 V | 0.76 s | 1.55 s |

R15 is in the second drain chain (R15 to R18). Without it the load halves, from 20 to 10 µA at 400 V, but only the sense chain R10 to R13 still drains the high voltage. An open joint there would leave the board charged. The rates chart stops at 400 V because that was the target.

![The board with R15 removed](../../docs/images/revb/board1-r15-removed.jpg)

### With a tube

Full drive at 30 kHz supplies 18.5 µA at 370 V and 10.5 µA at 420 V. A straight line between the two gives, for a tube drawing a steady average current:

| Tube current | Voltage reached |
|---|---|
| under 3.7 µA | 400 V |
| 5 µA | about 393 V |
| 10 µA | about 366 V |

At an assumed 2 nC a pulse, 3.7 µA is about 1,800 counts a second. Background is around one count a second or less. A tube has not been tried, and a 3.3 V supply that sags lowers all of these: the model gives about 40 % less current at 3.0 V. Firmware 0x12 would have shut down when a strong source pulled the voltage down. From 0x13 it keeps counting above 330 V and only clears the ready bit.

### Why it is weak (`board1_fit.py`, `sheet.py`)

The design model gives three to five times the current the board needs at its real on-times. Losses were fitted to ten steady states, five before and five after the change, with F1 and L1 fixed at the measured 8 and 14 Ω:

| Change to the model | Error (rms) |
|---|---|
| 55 Ω more in series with the inductor | **1.7 µA** |
| 40 Ω more, and diodes that take 150 ns to recover | 1.6 µA |
| Diodes that take 900 ns to recover | 3.4 µA |
| Slow transistor | 3.7 µA |
| Core loss as a resistor across the inductor | 5.2 µA |
| Capacitance on the switch node | 9.4 µA |
| Low transistor gain | 13.9 µA |
| None | 34 µA |

What the datasheets say:

- **Diodes (BAV21WS):** 50 ns recovery at most, so diodes alone would have to be far outside their specification.
- **Transistor (MMBTA42):** about 0.11 V at 50 mA with a tenth of that current into the base, equal to 2 Ω. The board gives it about a twentieth, 2 to 2.5 mA, which the datasheet does not cover. Its output curves need up to 4 V to deliver full current at small base currents.
- **Inductor (CBC3225T102KR):** 13 Ω ±30 %, 100 mA. The datasheet gives no loss figure at any switching frequency, and the design assumed there was none.

With the transistor's gain, saturation and speed set to its datasheet, the model still needs about 60 Ω more (1.6 µA). So the loss is in the transistor's on-state or inside the inductor, and these measurements cannot tell which. An oscilloscope on the transistor's collector can (about 170 V, so a ×10 probe rated for it): 2 V or more late in the on-time means the transistor, a few tenths of a volt means the inductor.

The underlying mistake was margin. The weakest simulated board gave 32 µA where 20 µA is needed, but every simulated board left out the same loss. With about 75 Ω in all, the current also levels off after about 14 µs, so longer on-times add little.

### For the next board (`next_board.py`)

Current at 400 V, with 48 Ω of extra loss; 0v1's two chains need 20 µA:

| Inductor, rate, on-time | loss stays, 3.25 V | same, 3.0 V | loss halved, 3.0 V | loss gone, 3.0 V |
|---|---|---|---|---|
| 1 mH, 14 Ω, 30 kHz, 20 µs (0v1) | 16 | 10 | 25 | 49 |
| 1 mH, 6 Ω, 30 kHz, 20 µs | 21 | 14 | 32 | 60 |
| 680 µH, 4 Ω, 30 kHz, 16 µs | 11 | 6 | 22 | 50 |
| 470 µH, 3 Ω, 40 kHz, 14 µs | 6 | 1 | 20 | 56 |
| 330 µH, 2 Ω, 40 kHz, 12 µs | 0 | 0 | 10 | 46 |

The resulting changes are in the [design plan](../../docs/rev-b-plan.md#cheaper-or-better-next-time).
