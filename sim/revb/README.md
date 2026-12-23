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

The 42 light lines do not change this much: on the final layout they couple 0.45 pF·V per edge (worst case 0.53) against 26 for the supply, about 2 % (`couple3.py`).

## Waveforms (`waves.py`) and charts

`waves.py` runs the circuit as drawn and saves the traces: 380 V after 37 ms at a fixed 15 µs, 134 V at the switch, 42 mA peak in the inductor, 494 V with the sense open and the limiter fitted. `loop.csv` is the firmware's own control code against the supply model (`make trace` in `firmware/revb`). `./plots.sh` redraws every chart in `docs/images/revb`.

## Magnets, electric field and heat (`fields.py`)

`./fields.sh` runs all three on chimera in about half a minute and writes `fields.npz`, `fields.txt` and the field lines for the render.

- **Magnets:** N35 discs, 4 x 2 mm, 1.19 T remanence, as sheets of magnetic charge. 611 mT in the middle of the 1.1 mm gap between two cases, at most 3.2 mT on the tube's axis, 0.07 mT at the inductor. A 1 MeV electron curves with a radius of about 1.5 m in 3.2 mT, so counting is not affected.
- **Electric field:** cross-section at the limiter diode, treating parts as long bars. 283 V/mm at the anode, at most about 250 V/mm in open air. Air breaks down near 3000 V/mm. Corners will be higher.
- **Heat:** the board as a sheet with copper spreading, losing heat to still air through the case. Copper is derated by hand because tracks cut it up. Hottest spot above the room: 1.5 °C on Muon3 with the lights off (27 mW), 4.8 °C on USB with all lights on (91 mW), 4.9 °C with the sense broken and full drive (88 mW).

## Limits of these results

- Typical transistor and diode models, not the exact JLCPCB parts. The transistor model has no breakdown, so its 167 V fault peak was compared with the 300 V rating by hand.
- Assumed: 25 pF inductor capacitance (10 to 50 pF in the random runs), 25 % X7R loss at 200 V, Muon3's regulator and cable impedance, no inductor saturation, no leakage across a dirty board.
- 40 random boards show the trend, not a production yield.
- Nothing has been measured on hardware.
