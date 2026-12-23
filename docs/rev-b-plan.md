# Board 0v1: clean-sheet plan

This was called Rev B while it was designed, and the folders still are (`pcb/revb` and so on).

Written 2026-12-23. A 400 V Geiger module for one SBM-20 tube, built by JLCPCB, that plugs into Muon3's I²C port.
Done: the 400 V supply ([results](../sim/revb/README.md)), the schematic ([PDF](../pcb/revb/revb-schematic.pdf)), the board layout, the tube model ([results](../sim/tube/README.md)), and a gem-cut case that fits the board in CAD ([STEP](../cad/revb/cradle.step), [renders](images/revb/)). The [firmware](../firmware/revb/README.md) is written and passes its tests in an emulator. Nothing is ordered, printed or built, and nothing has run on real hardware. Costs are estimates from JLCPCB part prices looked up that day.

## Why start over

Checked with KiCad 10.0.6 on commit `24b9fe6`:

- The schematic passes ERC, but the board has 56 unrouted connections, 50 clearance errors and 30 copper-to-edge errors. It was never built.
- The 400 V limit exists only in firmware. With the sense connection open, the simulation reached 705 V.
- Eight C0G capacitors cost $3.13 per board. Rated X7R parts are about $0.02 each.
- The tube holder is an AA battery spring with 51 in stock.
- The boost draws current pulses of up to 62 mA (simulated) straight from the 3.3 V rail, with only 100 nF on the board. On Muon3 that rail also feeds the RP2040.

## Decisions

| Topic | Choice |
|---|---|
| Tube | SBM-20 only |
| Quantity | 5 prototypes, parts and panel chosen so 100 also works |
| Board | 119 × 31.4 mm, all parts on top, 2 layers, black, Economic (black costs nothing extra). Four layers were considered for more lights and not needed |
| Tube clips | Two LS-601 leaf-spring fuse clips, through hole (C182321, $0.045, 21,962 in stock), centres 101.4 mm apart. They grip the tube's 6.5 mm end caps directly. JLCPCB solders them by hand, which its FAQ says adds about a day |
| Controller | CH32X035F8U6 with a USB-C port (C42442062, C2765186). Loads over USB with the BOOT link bridged, or through a TC2030-NL cable on top (case off) or pads underneath |
| 400 V supply | Boost plus two multiplier stages, 134 V at the switch: 5 diodes, 5 X7R capacitors, MMBTA42 |
| Overvoltage | One SMAJ400A diode on the output (about $0.06), no separate comparator. Simulation showed 694 V without it, 495 V with it |
| Extras | 42 red 0603 lights (C2286), each controlled by itself on 7 pins, set by Muon3 over I²C. Two vertical I²C connectors on the long edge for daisy-chaining (C160390). USB-C at the minus end of the same edge. Buffered pulse pad |
| Case | Two clear PETG prints the size of the board, held together by four M3 × 8 screws from above that pass through M3 nuts soldered on the board (C2915633, $0.05) and bite into the lower part. The one-piece cover is cut like a gem (flat top, chamfered facets, smooth skin, 2 walls, 40 % gyroid), drops straight over the tube and closes both clips at the ends, sides and top. The shallow tray underneath covers the clip pins, which carry 400 V below the board. The USB-C port sits level with the board edge, so cases tile flat, side by side at 31.4 mm. Four 4 × 2 mm neodymium disc magnets per case snap them together. 26 g and 1 h 26 min for both in PrusaSlicer (Prusa CORE One); print `cad/revb/case-print.3mf`. The top is open over the tube's metal shell. No frame mount for now |
| Muon3 | Logs counts, tube voltage and status once a minute, and sets the lights |

### Controller comparison

Whole controller section per board, including about $1.55 loading per different part per order (the rate seen on the Muon3 order).

| | CH32V003 | CH32X035 + USB-C (chosen) | RP2040 + USB-C |
|---|---|---|---|
| Cost at 5 / 100 | $0.65 / $0.30 | $2.40 / $0.65 | $5.80 / $2.15 |
| Different parts added | 1 | about 5 | about 10 |
| Flash / RAM | 16 KB / 2 KB | 62 KB / 20 KB | 2 MB external / 264 KB |
| ADC | 10 bit | 12 bit | 12 bit |
| Works without Muon3 | needs another I²C host | yes, over USB | yes, over USB |
| Updating | WCH-LinkE, one wire | USB | USB, drag and drop |
| Extra work | none | done: keep USB power from feeding Muon3's 3.3 V rail | the same, plus flash and crystal layout |

## Layout

The parts sit in two strips beside the tube's axis: the 400 V supply on one side, the controller, USB and I²C on the other. The lights run round both.

- The tube's ribs come within 0.6 mm of the board, so no part fits directly below the axis. That strip holds ground copper.
- The cover has no wall between the tube and the parts, so that it can drop on in one piece. The nearest part, L1, is 1.64 mm from the tube's metal shell.
- The lights, clips, screws and both I²C connectors are symmetric about the middle of the tube, left to right. Front to back they are not: the row beside the controller is 8.3 mm from the axis and the row beside the 400 V parts is 12.3 mm. USB-C is at the minus end only.
- The silkscreen (`pcb/revb/silk.py`) carries the revision, date, maker and lab, the muon telescope logo, two solid boxes to write the I²C address and serial number in, and the 400 V warnings. `pcb/revb/silk.sh` reprints it without touching the routing.
- Nets above 60 V stay on the top side, with no vias. The only exceptions are the two pins of the plus clip: 1.5 mm clear on both sides, and covered by the tray.
- USB and I²C power never feed each other. A board powered by USB does not power the I²C chain.
- I²C shares two pins with the debug port, so a TC2030 cable and I²C cannot be used at once.

### Lights

42 lights in a ring: 17 along each side at 4.95 mm, and two at each corner. Any single light can be set, one line driven at a time.

Light was traced through the sliced plastic with Blender Cycles (`cad/revb/light.sh`). Spread is the variation in brightness along the case, front / top / back; lower is more even. It assumes ideal clear PETG, so use it to compare, not as a prediction.

| Case and lights | Spread | Glow within 8 mm of its light |
|---|---|---|
| One row of 28, first case | 0.77 / 0.90 / 0.70 | 93 % |
| Ring of 42, shouldered case, smooth | 0.57 / 0.35 / 0.44 | |
| Ring of 42, gem case, smooth, with the first clips | 0.25 / 0.36 / 0.32 | 81 % |
| Ring of 42, one-piece gem cover and fuse clips with flush USB (chosen) | 0.22 / 0.31 / 0.32 | 80 % |
| The same, brightness tuned per light | 0.13 / 0.19 / 0.23 | |

Tuning dims most lights to match the weakest spots, to 38 % on average. Bright spots right at the lights stay 2.7 to 4.4 times the average. Quick runs (48 samples) read higher because of their own noise, so they only compare with each other: there, textured skin was no evener than smooth on the gem case (0.45 / 0.42 / 0.40 against 0.43 / 0.43 / 0.45). A ring of 54, which would have wanted 4 layers, was about 30 % brighter but no more even.

In the renders, sanding the outside matte blends the dots into one smooth band, far more than any change of texture or light count did ([comparison](images/revb/frosted-compare.jpg)). The flat top stays dim either way.

### Other ways to mount the tube

| | Tube over the board (chosen) | Tube in a slot in the board | Tube between two boards |
|---|---|---|---|
| Boards and assembly runs | 1 | 1 | 2, plus a connector between them |
| Board width | 26 mm | about 26 to 30 mm (estimate) | about 26 mm each |
| Clips | leaf-spring fuse clips fit | fuse clips do not fit; edge contacts have too little travel for tubes 104.5 to 111.5 mm long | needs matched heights |
| Beta particles | through the open top | from both sides | mostly blocked by the boards |
| Main advantage | cheapest, 400 V on one covered side | thinnest | ground planes shield the tube |

## What changed for cost, and what was lost

| Change | Effect |
|---|---|
| USB-C as an extra port | Adds $0.84 a board at 5 and $0.34 at 100: connector, regulator, power switch, larger controller |
| Three RGB lights replaced by 42 red ones | Single control and more even glow. **Lost:** colour |
| Transistors for pulse input and lights removed | Pins do both jobs. ngspice: 0.5 to 2 nC pulses reach 3.6 V at the pin |
| Flat 1 mH inductor (CBC3225T102KR) | Fits under the tube. The weakest of 40 random boards gives 32 µA; 20 µA is needed |
| 0805 capacitors in the multiplier | Smaller, same 1 kV rating |
| Input resistor replaced by a resettable fuse | Protects Muon3's rail if the switch shorts |
| Through-hole fuse clips instead of surface-mount battery clips | $0.31 less in parts a board; JLCPCB adds a hand-soldering fee, about $4 an order (estimate), and about a day |

The links give four IDs. Muon3 can also store a different ID in the board's flash.

107 placed parts, 26 different, 8 with a loading fee. Parts are $2.82 a board plus $4.94 of loading at 5, by JLCPCB's quote. `pcb/revb/check.sh` checks the schematic, `pcb/revb/route.sh` builds and checks the board, `cad/revb/check.sh` looks for clashes in 3D.

## Fixed interface to Muon3

- JST-SH, 1 GND, 2 3V3, 3 SDA, 4 SCL. Same footprint as Muon3's C160404; this board uses the cheaper C51940130.
- 100 kHz. Muon3 gives up after 5 ms, so the board must never hold the clock longer than that.
- Address `0x2F` plus the bridged links underneath: +1 and +2, so `0x2F` to `0x32`. A stored ID replaces the links. Muon3 already uses `0x19`, `0x44`, `0x53`, `0x76`, and `0x46`/`0x47` for an optional BMP581.
- Muon3 has 5.1 kΩ pull-ups, so this board leaves its own unfitted.
- The register map is in `firmware/revb/README.md`. It keeps the old one, with `FW` raised, plus new registers for the lights and the stored ID.
- High voltage is off at power-up. The host turns it on, and must do so again after any reset.

## Requirements to design against

| Item | Target |
|---|---|
| Tube voltage | 400 V ± 20 V over 3.135 to 3.465 V, part tolerances and temperature |
| Worst voltage in any single fault | below every part's rating; target under 500 V |
| Average 3.3 V current | under 10 mA |
| Ripple put back on Muon3's 3.3 V | under 10 mV peak to peak, to be confirmed against Muon3's needs |
| Stored charge | below 50 V within 5 s of power-off, no firmware involved |

"Limited by design" means, as a starting point:

- **Gate driven through a capacitor.** A pin stuck high then turns the switch off instead of shorting 3.3 V through the inductor, and the longest on-time is set by parts, not code.
- **Bounded energy per cycle** against a permanent bleeder, so even full drive settles at a safe voltage.
- **Two resistor chains of the same 10 MΩ part,** one for sensing and one for bleeding, so one open joint cannot remove both.
- **Watchdog,** plus a latch-off when full drive still reads low.
- Simulation showed these alone do not hold 500 V, so the SMAJ400A limiter diode is required.

## Steps

1. **Measure a tube.** Overall length, end-cap diameter, and collar diameter on three SBM-20s. *Needs you.*
2. **Done. Choose the supply** in ngspice on chimera: boost plus 2 or 3 stages, single-stage boost, and the present ladder with X7R. Include capacitance lost under voltage, tolerance runs, and faults: open sense, stuck pin, full drive, shorted tube, shorted diode.
3. **Done. Lock the parts list.** Fewest different parts, Basic or Preferred where the rating allows, stock over 1,000.
4. **Done. Draw the schematic** as code, reusing Muon3's `circuit.py` flow. ERC 0, netlist matches on all 263 pins.
5. **Done. Lay out the board.** 400 V nets routed by hand, the rest with Freerouting on chimera. 0 errors, 0 unrouted. No field simulation of the 400 V spacing was run; the design rules check it instead.
6. **Done. Write the firmware** for the CH32X035 (I²C, USB, voltage control, lights). 109,828 logic checks, and 93 checks of the real binary in an emulator. Not yet run on a chip.
7. **Case matches the board in CAD** (130 pairs, no overlaps). Measure tubes, print one and try it.
8. **Quoted; files made by `pcb/revb/export.sh`.** It turns each part to match JLCPCB's own footprint: SOT-23 parts and D10 are drawn the other way round there. Check every rotation in the preview once more before ordering. *You approve and pay.*
9. **Muon3 driver,** as its own change in the Muon3 repo.
10. **Bench test:** voltage with a high-impedance probe, each fault, discharge time, then a count-rate against voltage curve.

Steps 2, 6 and the tube part of 7 can run side by side.

**Simulations left out on purpose:** OpenFOAM and KiTherm (the board should dissipate only tens of milliwatts) and openEMS (switching is in the tens of kilohertz). Conducted noise into Muon3 is covered in ngspice.

## Quoted cost

JLCPCB's quote page, 2026-12-23, from the files `pcb/revb/export.sh` makes. Nothing was put in the cart.

| | 5 boards | 10 boards |
|---|---|---|
| Economic, nuts left off | $62.06 ($12.41 each) | $76.88 ($7.69 each) |
| Standard, everything fitted | $106.52 ($21.30 each) | $124.82 ($12.48 each) |

Before shipping, tax, case and tube. The SMTSO-M3 nut is "Standard only" at JLCPCB, which alone moves an order from Economic to Standard, so solder the nuts by hand. Of the fees, $24.72 an order is loading for 8 part types ($3.09 each, not the $1.55 assumed earlier). The 5-board Economic page showed $62.97 because nitrogen reflow ($0.91) was carried over from the Standard quote; it isn't needed. 100 boards is not quoted; part prices suggest $3 to $5 each.

## Open risks

- **Clip fit.** The caps are 6.5 mm across and the clips are made for 6.35 mm fuses, so they open slightly further than intended. Clip shape and grip height come from the drawing of a near-identical part. Buy two and try them before ordering boards. SBM-20U tubes have no cap on one end and do not fit.
- **Economic assembly with hand-soldered clips** is confirmed by the quote ($3.61 labour an order plus $0.36 to $0.69), but not with the soldered nuts.
- **Clips with no pins underneath.** Two surface-mount contacts were checked from their drawings: MY-AA-03 (C19184098, $0.130, 51 in stock) and MY-ZJ-3030 (C964874, $0.109, 1,433 in stock). Both press on the ends of the tube instead of gripping its caps. By a beam estimate each bends about 1 mm before it stays bent, so one board would take tubes within about 2 mm of one length; the leaflet allows 3.5 mm either way. MY-ZJ-3030 is the better of the two. Its 3 mm recess could seat the cap's tip, but it holds the tube 8.45 mm up, so the case would grow about 1.6 mm. Kept the LS-601 until some tubes are measured.
- **The magnets do not disturb counting:** at most 3.2 mT on the tube's axis (`sim/revb/fields.py`).
- **Magnets.** Two pairs pull with an estimated 2 to 3 N through 0.5 mm of plastic each side (`sim/revb/magnets.py`, N35, not measured). They drop into pockets beside the screws from below and the board keeps them in. Every magnet's north pole must face the USB-C side, or cases push apart. They sit about 8 mm from the nearest 400 V pad. Price and supplier not looked up; JLCPCB does not fit them.
- **Screws into plastic.** The four screws cut their own thread, 2.4 mm deep, in the tray. Enough to hold a cover, not to carry load, and it wears if opened often.
- **Tiled cases** cover each other's USB-C ports; only the front one can be plugged in. The I²C ports open upwards and stay usable.
- **Gap round the tube.** Through the open top there is about 0.9 mm between the tube and the cover. A finger does not fit, but a thin wire could reach a 400 V part. Do not push anything in.
- **Inductor supply.** 7,519 in stock, but one distributor marks this part as not for new designs.
- **Voltage reading** depends on the controller's 1.2 V reference (±3.3 %). With exact resistors that puts the tube at 387 to 414 V; resistor tolerance adds to it. Calibrate each board once with a high-impedance probe (`CAL`, then save).
- **Programming** has not been tried, with either programmer.
- **Noise from the supply into the pulse input** is 0.52 V in simulation, against a switching level of about 1.7 V. The lights add about 2 % of the supply's charge (`sim/revb/couple3.py`).
- **X7R capacitors** lose capacitance under voltage; step 2 must model that.
- **400 V is dangerous to touch.** The case needs a tool to remove, and the board carries a discharge warning. With the cover and tray off, 400 V is exposed on both sides of the board.
- **The tube's shell can be touched** through the open top. It sits near 0 V through R24 (100 kΩ). If R24 or its joint opened, the shell could float up; the tube's current is limited by 5.1 MΩ, to under 0.1 mA.
- **Clear PETG** prints hazy, so the real glow will be softer and less even than the renders.
