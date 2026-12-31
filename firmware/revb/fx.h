#ifndef FX_H
#define FX_H
#include <stdint.h>
#include "regs.h"
/* Light effects. No chip code, so test/fx_strip.c can draw them on a PC. Call fx_step every 10 ms; which = 0 loops through all, 1 to EFFECTS holds one. */
#define EFFECTS 11
#define FX_SHOW 1400        /* 14 s each when looping */
#define FX_FADE 60          /* 0.6 s in and out */
struct fx { uint32_t rnd; uint16_t t; uint8_t now, held; uint8_t a[LEDS], spark[LEDS], out[LEDS]; struct { uint16_t age; uint8_t at; } drop[3]; uint8_t up; };
void fx_step(struct fx *f, unsigned which, unsigned counts);        /* counts: tube pulses since the last call, each adds a spark on top */
#endif
