#include "fx.h"
#include "ledpos.h"
void *memcpy(void *d, const void *s, __SIZE_TYPE__ n);

/* 0..255 in, one smooth 0..255..0 hump out */
static unsigned hump(unsigned p) { p &= 255; p = p < 128 ? p * 2 : 510 - p * 2; return p * p * (765 - 2 * p) / 65025; }
static unsigned rnd(struct fx *f, unsigned n) { uint32_t x = f->rnd ? f->rnd : 0x47474231u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; f->rnd = x; return (x >> 8) % n; }
static unsigned gap(unsigned a, unsigned b) { unsigned d = a > b ? a - b : b - a; return d > LEDS / 2 ? LEDS - d : d; }      /* steps between two lights round the ring */
static void add(uint8_t *p, unsigned v) { v += *p; *p = (uint8_t)(v > 255 ? 255 : v); }
static unsigned near(unsigned d, unsigned w) { return d < w ? 255 - 255 * d / w : 0; }
static void fade(uint8_t *a, unsigned num) { for (int i = 0; i < LEDS; i++) a[i] = (uint8_t)(a[i] * num >> 8); }

static void draw(struct fx *f, uint8_t *o) {
    unsigned t = f->t; uint8_t *a = f->a;
    if (!t) { for (int i = 0; i < LEDS; i++) a[i] = f->now == 7 ? 255 : 0; for (int i = 0; i < 3; i++) f->drop[i].age = (uint16_t)(65535 - 80 * i); f->up = 0; }
    for (unsigned i = 0; i < LEDS; i++) {
        unsigned x = ledx[i], v = 0;
        switch (f->now) {
        case 0: { unsigned h = t * 45, p = i * 256; for (int k = 0; k < 2; k++, h += LEDS * 128) { unsigned d = (h + LEDS * 256 * 8 - p) % (LEDS * 256); if (d < 13 * 256) v = 255 - 255 * d / (13 * 256); } break; }     /* two comets */
        case 1: v = 14 + hump(t * 256 / 420) * 241 / 255; break;                                            /* breathing */
        case 3: v = hump(x + 256 - (t * 3 / 2 & 255)); v = v * v / 255; break;                              /* a swell running end to end */
        case 4: { unsigned p = t * 2 % 560; p = p < 280 ? p : 560 - p; v = near(p > x + 12 ? p - x - 12 : x + 12 - p, 48); break; }       /* scanner */
        case 5: { unsigned p = t * 20 % (LEDS * 256), q = LEDS * 256 - 1 - p, w = i * 256;                   /* two lights crossing */
            unsigned d = p > w ? p - w : w - p, e = q > w ? q - w : w - q; if (d > LEDS * 128) d = LEDS * 256 - d; if (e > LEDS * 128) e = LEDS * 256 - e; v = near(d, 1100) + near(e, 1100); break; }
        case 8: { unsigned s = t % 700, d = gap(i, 8) * 256, n = s < 300 ? s * 19 : s < 350 ? 22 * 256 : s < 650 ? (650 - s) * 19 : 0; v = n > d ? (n - d > 255 ? 255 : n - d) : 0; v = v * 200 / 255; break; }   /* fill and drain */
        case 10: { unsigned c = x > 128 ? x - 128 : 128 - x; for (unsigned k = 0; k < 2; k++) { int s = (int)(t % 170) - (int)(k * 32) - (int)(c / 6); if (s >= 0 && s < 60) v += (unsigned)(60 - s) * (k ? 170 : 250) / 60; } break; }      /* heartbeat from the middle */
        default: v = 0; }
        o[i] = (uint8_t)(v > 255 ? 255 : v);
    }
    switch (f->now) {
    case 2:                                                                 /* ripples */
        for (int k = 0; k < 3; k++) {
            if (++f->drop[k].age >= 240) { if (f->drop[k].age >= 65000 && f->drop[k].age != 65535) continue; f->drop[k].age = 0; f->drop[k].at = (uint8_t)rnd(f, LEDS); }
            unsigned r = f->drop[k].age * 28u, s = 255 - f->drop[k].age * 255u / 240; for (unsigned i = 0; i < LEDS; i++) { unsigned d = gap(i, f->drop[k].at) * 256; add(o + i, near(d > r ? d - r : r - d, 620) * s / 255); }
        } break;
    case 6: if (t % 9 == 0) a[rnd(f, LEDS)] = 255; if (t & 1) fade(a, 248); memcpy(o, a, LEDS); break;     /* twinkling */
    case 7: {                                                               /* radioactive decay: each light goes out at random, half of those left every 1.7 s */
        unsigned left = 0; for (int i = 0; i < LEDS; i++) { if (a[i] == 255 && f->up == 0 && rnd(f, 250) == 0) a[i] = 254; else if (a[i] < 255 && f->up == 0) a[i] = (uint8_t)(a[i] * 240 >> 8); left += a[i]; }
        if (!left) f->up = 1;
        if (f->up) { f->up = (uint8_t)(f->up + 1); for (int i = 0; i < LEDS; i++) a[i] = (uint8_t)(f->up * 2); if (f->up >= 127) { f->up = 0; for (int i = 0; i < LEDS; i++) a[i] = 255; } }
        for (int i = 0; i < LEDS; i++) o[i] = (uint8_t)(a[i] * 190 / 255);
        break; }
    case 9: {                                                               /* a particle crossing the box: in on one side, out on the other, leaving a fading trail */
        unsigned s = t % 130; if (!s) { f->drop[0].at = (uint8_t)rnd(f, 17); f->drop[1].at = (uint8_t)rnd(f, 17); f->up = (uint8_t)rnd(f, 2); }
        if (t & 1) fade(a, 244);
        if (s == 0 || s == 7) { unsigned in = (s == 7) ^ f->up, c = in ? 21u + f->drop[1].at : f->drop[0].at; for (unsigned i = 0; i < LEDS; i++) add(a + i, near(gap(i, c) * 256, 700)); }
        memcpy(o, a, LEDS); break; }
    default: break;
    }
}

void fx_step(struct fx *f, unsigned which, unsigned counts) {
    if (which > EFFECTS) which = 0;
    if (which != f->held) { f->held = (uint8_t)which; f->t = 0; if (which) f->now = (uint8_t)(which - 1); }
    if (which ? f->t >= 60000 : f->t >= FX_SHOW) { f->t = 0; if (!which) f->now = (uint8_t)((f->now + 1) % EFFECTS); }
    draw(f, f->out);
    unsigned k = f->t < FX_FADE ? f->t : FX_FADE; if (!which && f->t + k > FX_SHOW) k = (unsigned)FX_SHOW - f->t;
    if (counts > 4) counts = 4;
    while (counts--) { unsigned c = rnd(f, LEDS); for (unsigned i = 0; i < LEDS; i++) add(f->spark + i, near(gap(i, c) * 256, 800)); }
    for (int i = 0; i < LEDS; i++) { f->out[i] = (uint8_t)(f->out[i] * k / FX_FADE); add(f->out + i, f->spark[i]); f->spark[i] = (uint8_t)(f->spark[i] * 236 >> 8); }
    f->t++;
}
