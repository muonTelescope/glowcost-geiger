/* Draws the effects: one PGM per effect, a column per 10 ms and a row per light, going round the ring from light 1. build/fx_strip FOLDER */
#include <stdio.h>
#include "fx.h"
int main(int c, char **v) {
    for (unsigned e = 1; e <= EFFECTS; e++) {
        static unsigned char p[LEDS][FX_SHOW]; struct fx f = { 0 }; double sum = 0; int top = 0;
        for (int t = 0; t < FX_SHOW; t++) { fx_step(&f, e, 0); for (int i = 0; i < LEDS; i++) { p[i][t] = f.out[i]; sum += f.out[i]; if (f.out[i] > top) top = f.out[i]; } }
        printf("effect %2u: mean %3.0f, brightest %d\n", e, sum / LEDS / FX_SHOW, top);
        if (c > 1) { char n[256]; snprintf(n, sizeof n, "%s/fx%02u.pgm", v[1], e); FILE *o = fopen(n, "wb"); fprintf(o, "P5 %d %d 255\n", FX_SHOW, LEDS); fwrite(p, 1, sizeof p, o); fclose(o); }
    }
}
