# SBM-20 tube model

`sbm20.py` holds one set of dimensions and writes both the Geant4 geometry (GDML) and the SolidCraft model. `geiger.cc` counts events that leave any ionisation in the gas. `./ch.sh jobs.txt` builds and runs on chimera in about 1.5 minutes; `results.txt` is that output.

## Where the dimensions come from

| Item | Value | Source |
|---|---|---|
| Length | 108 ± 3.5 mm (a second passport says ± 1) | Maker's leaflet drawing |
| End caps | Ø 6.5 −0.2 mm, 8.5 mm long at most | Leaflet drawing |
| Shell | Ø 10 ± 1 mm, five ribs to Ø 11 +0.2 −0.5 mm | Leaflet drawing |
| Shell wall | 0.05 mm stainless steel, 40 mg/cm² | GSTube data sheet |
| Rib spacing | 9.75 mm | Scaled from the drawing |
| Shell length | 78 ± 4 mm, partly under the collars | Scaled from photos with the ends removed |
| Gas length | 70 mm | Rad Lab. The "91 mm effective length" in the data sheet is the tube without its caps |
| Anode | Ø 1.5 mm rod, not a fine wire, fixed at the + end | Rad Lab; about 1.4 mm in the photo |
| Gas | Ne 99.3 %, Ar 0.5 %, Br 0.2 %, 0.224 mg/cm³ | Rad Lab. Pressure is not published |
| Glass seal (+), glass pumping stem (−) | visible in the photo, sizes estimated | GC-20 build guide |

Estimated, with no source: solid brass caps, collar material and inside shape, seal thickness, the free end of the rod. No X-ray or cut-open picture was found. The model weighs 8.6 g; the leaflet says 10 g at most.

Sources: [data sheet and leaflet (UCSB copy)](https://web.physics.ucsb.edu/~phys128/lipman/handouts/counting/sbm-20.pdf), [Rad Lab by Gissio, MIT licence](https://github.com/Gissio/radlab), [GC-20 build guide](https://pra22.github.io/Documents/GC-20%20Build%20Guide.pdf), [MightyOhm tube variants](https://mightyohm.com/blog/2014/11/a-spotters-guide-to-the-sbm-20-geiger-counter-tube/).

## Results

Beam across the tube, no overlaps in the geometry.

| Check | Model | Published |
|---|---|---|
| Cs-137, 70 mm gas | 59 ± 1 counts/µR | 60 to 70 (leaflet) |
| Cs-137, 74 mm gas | 64 ± 2 counts/µR | 60 to 70 |
| Co-60 | 43 ± 1 counts/µR | 79 (22 cps per mR/h, GSTube) |

Cs-137 agrees. **Co-60 does not**, and the published figures also disagree with each other: a second passport gives 100 to 110 counts/µR without naming a source. Trust the model for Cs-137 and for comparisons, not for absolute dose at other energies.
Conversion used: 2,820 photons/cm² per µR at 662 keV and 1,640 at 1.25 MeV.

Beta particles still counted behind a PETG wall, compared with a bare tube:

| Wall | 0.5 MeV | 0.8 MeV | 1.2 MeV | 2.0 MeV |
|---|---|---|---|---|
| 0.8 mm | 10 % | 77 % | 99 % | all |
| 1.2 mm | 0 % | 50 % | 89 % | all |
| 1.6 mm | 0 % | 22 % | 77 % | all |
| 2.4 mm | 0 % | 0 % | 45 % | 99 % |

So the cradle has open slots over the shell. A 2 mm wall leaves muons unaffected and raises the Cs-137 count by about 25 %, because the plastic adds electrons.

## Tracks and ionisation (`tracks.sh`)

`./tracks.sh > tracks.json` keeps every step of the counted events: 2 million Cs-137 gammas, 8,000 betas of 1.2 MeV and 8,000 muons of 4 GeV, about a minute on chimera. The renders `ionize` and `ionpairs` draw them.

| | Counts | Median energy left in the gas | Median ion pairs (36 eV each) | Ionising particle born in |
|---|---|---|---|---|
| Cs-137 gamma | 1,385 | 346 eV | 10 | shell 77 %, anode 16 %, the rest seals, glass, air, gas |
| 1.2 MeV beta | 1,366 | 196 eV | 5 | the beam itself |
| 4 GeV muon | 1,556 | 197 eV | 5 | the beam itself |

36 eV per pair is the textbook figure for neon. The admixtures in the gas could give somewhat more pairs. The avalanche at the rod is not simulated.
