/* Runs the real build/geiger.bin: an RV32IMAC core plus models of the chip blocks the firmware uses, written from the reference manual.
 * It catches wrong addresses, clocks left off, bad pin modes, broken interrupts and protocol mistakes. It cannot catch a misreading of the
 * manual that is made both here and in the firmware, so the first real board still needs a careful bring-up. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include "regs.h"
enum { PA, PB, PC };
#include "lights.h"
#define F 48u
static uint8_t flash[0xF800], ram[20480]; static uint32_t x[32], pc, mstatus, mepc, mtvec, mcause; static uint64_t cyc, born; static bool dead;
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: %s  ", __LINE__, #c); printf(__VA_ARGS__); puts(""); } } while (0)
#define DIE(...) do { printf("STOP pc=%05x: ", pc); printf(__VA_ARGS__); puts(""); fails++; dead = true; } while (0)

/* ---- blocks ---- */
static uint32_t gpio[3][16], ahb, apb1, apb2, afio1, afioc, rstf, ien[4], adc2, adc_ch, adc_smp1, adc_smp2, adc3, stk[6], iw_k, iw_psc, iw_rl; static uint64_t adc_done, iw_t, dma_t, hi_until, tube_t; static uint32_t dma[4]; static bool tube_was; static bool iw_on;
static uint32_t t2[32], t3[32]; static double volts, sense, tube_a, vdd = 3.3; static bool open_divider; static uint8_t links = 3;
static uint32_t cc1, cc2, latency, flctl, fladdr, buf[64]; static int klock = 2, mlock = 2, loaded, bootk = 2, booted; static bool bootsel; static bool cfg48, diag; static bool page_ok(uint32_t a) { return a == 0x0800F700 || (diag && a >= 0x08008000 && a < 0x0800A000 && !(a & 255)); }
static uint16_t ic1, ic2, ioa, isr1, isr2, idr; static bool irx, itxw, sr1_read;
static uint8_t ub[0x74]; static uint32_t udma[8]; static uint16_t uctl[8], ulen[8];
static uint64_t lit[LEDS], lit_from; static int lit_now = -1; static uint64_t po_rise; static int po_count; static double po_min = 1e9, po_max;

static unsigned nib(int p, int n) { return gpio[p][n < 8 ? 0 : n < 16 ? 1 : 7] >> (4 * (n & 7)) & 15; }
static void pins(void) {                            /* which light do the seven lines feed now */
    int hi = -1, lo = -1, n = 0, now = -1;
    for (int i = 0; i < 7; i++) { unsigned m = nib(line[i].port, line[i].pin); if (m == 4) continue; if (m != 1 && m != 3) { if (m != 8 || gpio[line[i].port][0]) DIE("light line %d in mode %x", i, m); continue; } n++; if (gpio[line[i].port][3] >> line[i].pin & 1) hi = i; else lo = i; }
    if (n > 2) DIE("%d light lines driven", n);
    if (n == 2 && hi >= 0 && lo >= 0) for (int i = 0; i < LEDS; i++) if (light[i] == (hi << 4 | lo)) now = i;
    if (now != lit_now) { if (lit_now >= 0) lit[lit_now] += cyc - lit_from; lit_now = now; lit_from = cyc; }
    static bool was; bool po = nib(PB, 0) == 1 && (gpio[PB][3] & 1); if (po && !was) { po_rise = cyc; po_count++; } if (!po && was) { double w = (cyc - po_rise) / 48.0; if (w < po_min) po_min = w; if (w > po_max) po_max = w; } was = po;
    if (cyc - born > F * 1000000 / 4 && (nib(PA, 3) != 0xB || nib(PA, 4) != 0 || (nib(PA, 6) != 4 && !(nib(PA, 6) == 8 && !(uint16_t)t2[16] && volts < 60)))) DIE("supply or pulse pins in the wrong mode: %08x", gpio[PA][0]);
}
static uint32_t rd(uint32_t a, int n);
static void wr(uint32_t a, uint32_t v, int n);
static bool irq(int n) { return ien[n >> 5] >> (n & 31) & 1; }
static int pending(void) {
    if ((stk[1] & 1) && (stk[0] & 2) && irq(12)) return 12;
    if ((ic1 & 1) && (ic2 & 0x200) && irq(30) && ((isr1 & 0x12) || ((ic2 & 0x400) && ((isr1 & 0x40) || (isr1 & 0x80))))) return 30;
    if ((ic1 & 1) && (ic2 & 0x100) && irq(31) && (isr1 & 0x0F00)) return 31;
    if ((ub[6] & ub[2] & 7) && irq(45)) return 45;
    if ((t3[0x10 / 4] & t3[0x0C / 4] & 6) && irq(54)) return 54;
    return 0;
}
static double ontime(void) { return (t2[0] & 1) && t2[8] >> 12 & 1 && t2[0x44 / 4] >> 15 && (t2[7] >> 12 & 7) == 6 && nib(PA, 3) == 0xB ? t2[16] / 48.0 : 0; }
static uint32_t io(uint32_t a, uint32_t v, bool w) {
#define REG(r) do { if (w) r = v; return r; } while (0)
    if (a >= 0x40010800 && a < 0x40011400) {
        int p = (a - 0x40010800) >> 10, r = (a & 0x3FF) / 4; if (!(apb2 >> (2 + p) & 1)) DIE("port %d has no clock", p);
        if (r > 9) DIE("gpio register %x", a); if (!w) { if (r == 2) return p == PC ? (uint32_t)links << 14 : gpio[p][3]; return gpio[p][r]; }
        uint32_t *o = &gpio[p][3]; if (r == 4) *o = (*o & ~(v >> 16)) | (v & 0xFFFF); else if (r == 5) *o &= ~(v & 0xFFFF); else if (r == 8) *o = (*o & ~((v >> 16 & 0xFF) << 16)) | (v & 0xFF) << 16; else if (r != 2) gpio[p][r] = v;
        pins(); return 0;
    }
    if ((a & ~0x7Fu) == 0x40000000) { if (!(apb1 & 1)) DIE("TIM2 has no clock"); int r = (a & 0x7F) / 4; if (w) { t2[r] = v; if (r == 16 && v > 960) DIE("on-time %u above 20 us", v); if (r == 11 && v != 1599) DIE("period"); } return t2[r]; }
    if ((a & ~0x7Fu) == 0x40000400) { if (!(apb1 & 2)) DIE("TIM3 has no clock"); int r = (a & 0x7F) / 4; if (r == 9) return cyc / (t3[10] + 1) & 0xFFFF; if (w) { if (r == 4) t3[4] &= v; else t3[r] = v; return 0; } if (r == 13) t3[4] &= ~2u; if (r == 14) t3[4] &= ~4u; return t3[r]; }
    if (a >= 0x40012400 && a <= 0x40012450) {
        if (!(apb2 >> 9 & 1)) DIE("ADC has no clock");
        switch (a & 0xFF) {
        case 0x00: return cyc >= adc_done && adc_done ? 2 : 0;
        case 0x08: if (w) { if ((v & 1u << 22) && (v & 0x102)) { if ((v & 0x103) != 0x103 || adc_ch != 6 || (adc_smp2 >> 18 & 7) || (adc3 & 0x1FF) != 0x13 || !(ahb & 1) || dma[0] != 0x1581 || dma[2] != 0x4001244C || !dma[1]) DIE("ADC stream set up wrong: %x %x", v, dma[0]); dma_t = cyc + 68; } else if ((v & 1u << 22) && (adc2 & 1)) { if (v & 0x102) DIE("ADC still streaming"); if ((v >> 17 & 7) != 7 || !(v >> 20 & 1)) DIE("ADC trigger"); int s = adc_ch == 4 ? adc_smp2 >> 12 & 7 : adc_ch == 15 ? adc_smp1 >> 15 & 7 : 0; if (s != 7 || (adc3 & 0x1FF) != 0x7F) DIE("ADC sampling"); adc_done = cyc + (11 + 13) * 16; } adc2 = v & ~(1u << 22); } return adc2;
        case 0x0C: REG(adc_smp1); case 0x10: REG(adc_smp2); case 0x34: REG(adc_ch); case 0x50: REG(adc3); case 0x2C: return 0;
        case 0x4C: { adc_done = 0; double s = adc_ch == 15 ? 1.2 : adc_ch == 4 ? sense : adc_ch == 6 ? 0 : -1; if (s < 0) DIE("ADC channel %u", adc_ch); return (uint32_t)(fmin(s / vdd, 1) * 4095 + .5); }
        } DIE("ADC register %x", a);
    }
    if (a >= 0x40005400 && a <= 0x40005420) {
        if (!(apb1 >> 21 & 1)) DIE("I2C has no clock"); if (w && cyc - born < F * 200000) DIE("I2C takes the SWD pins too early");
        switch (a & 0xFF) {
        case 0x00: if (w) { ic1 = v; isr1 &= ~0x10; if (v & 0x8000) { ic2 = ioa = isr1 = isr2 = 0; } } return ic1;
        case 0x04: REG(ic2); case 0x08: REG(ioa);
        case 0x10: if (w) { idr = v; isr1 &= ~0x80; itxw = true; } else { isr1 &= ~0x40; irx = true; } return idr;
        case 0x14: if (w) isr1 &= ~0x0F00 | v; else sr1_read = true; return isr1;
        case 0x18: if (!w && sr1_read) { isr1 &= ~2; sr1_read = false; } return isr2;
        } DIE("I2C register %x", a);
    }
    if (a >= 0x40020008 && a <= 0x40020014) { if (!(ahb & 1)) DIE("DMA has no clock"); int r = (a - 0x40020008) / 4; if (w && r && (dma[0] & 1)) DIE("DMA changed while on"); REG(dma[r]); }
    switch (a) {
    case 0x40021004: if (w) { if (v) DIE("clock"); if (latency != 2) DIE("48 MHz before the flash wait states"); cfg48 = true; } return 0;
    case 0x40021014: REG(ahb); case 0x40021018: REG(apb2); case 0x4002101C: REG(apb1); case 0x40021024: if (w) { if (v >> 24 & 1) rstf = 0; } return rstf;
    case 0x40010004: if (!(apb2 & 1)) DIE("AFIO clock"); REG(afio1); case 0x40010018: REG(afioc);
    case 0x4002700C: if (!(ahb >> 17 & 1)) DIE("PD clock"); REG(cc1); case 0x4002700E: REG(cc2);
    case 0x40022000: REG(latency); case 0x40022004: if (v == (klock == 2 ? 0x45670123 : 0xCDEF89AB)) klock--; else DIE("flash key"); return 0;
    case 0x40022024: if (v == (mlock == 2 ? 0x45670123 : 0xCDEF89AB)) mlock--; else DIE("fast key"); return 0;
    case 0x40022028: if (v == (bootk == 2 ? 0x45670123 : 0xCDEF89AB)) bootk--; else DIE("boot key"); return 0;
    case 0xE000E048: if (w && v == 0xBEEF0080 && bootsel && !(mstatus & 8) && !(uint16_t)t2[0x40 / 4] && !ub[0]) booted++; else DIE("reset"); return 0;
    case 0x4002200C: if (w && v >> 14 & 1) { if (klock || bootk) DIE("boot mode locked"); bootsel = true; } return 0; case 0x40022014: REG(fladdr);
    case 0x40022010: if (w) { if (klock || mlock) DIE("flash locked"); flctl = v; if (v == (1u << 17 | 64)) { if (!page_ok(fladdr)) DIE("erase of %x", fladdr); memset(flash + (fladdr & 0xFFFF), 255, 256); } if (v == (1u << 16 | 1u << 19)) loaded = 0, memset(buf, 255, 256); if (v == (1u << 16 | 1u << 18)) loaded++;
        if (v == (1u << 16 | 64)) { if (loaded != 64 || !page_ok(fladdr)) DIE("program"); for (int i = 0; i < 256; i++) flash[(fladdr & 0xFFFF) + i] &= ((uint8_t *)buf)[i]; } if (v >> 7 & 1) klock = 2; if (v >> 15 & 1) mlock = 2; } return flctl;
    case 0x40003000: if (w) { if (v == 0xAAAA) iw_t = cyc; else if (v == 0xCCCC) iw_on = true, iw_t = cyc; else iw_k = v; } return 0;
    case 0x40003004: REG(iw_psc); case 0x40003008: REG(iw_rl);
    case 0xE000F000: REG(stk[0]); case 0xE000F004: REG(stk[1]); case 0xE000F008: REG(stk[2]); case 0xE000F00C: REG(stk[3]); case 0xE000F010: REG(stk[4]); case 0xE000F014: REG(stk[5]);
    case 0xE000E100: case 0xE000E104: if (w) ien[(a >> 2) & 3] |= v; return ien[(a >> 2) & 3];
    case 0x1FFFF7E8: case 0x1FFFF7EC: case 0x1FFFF7F0: return 0xABCD0000 + (a & 15);
    }
    if (diag && !w) return 0;
    DIE("%s of unknown address %08x", w ? "write" : "read", a); return 0;
}
static uint32_t usb(uint32_t a, uint32_t v, bool w) {
    if (!(ahb >> 12 & 1)) DIE("USB has no clock"); unsigned o = a & 0xFF;
    if (o >= 0x10 && o < 0x20) { if (w) udma[(o - 0x10) / 4] = v; return udma[(o - 0x10) / 4]; }
    if (o >= 0x20 && o < 0x30) { int e = (o - 0x20) / 4; if (o & 2) { if (w) uctl[e] = v; return uctl[e]; } if (w) ulen[e] = v; return ulen[e]; }
    if (o == 6 && w) { ub[6] &= ~v; return 0; }
    if (o == 8) return ub[8]; if (o > 0x0E) DIE("USB register %x", a);
    if (w) ub[o] = v; return ub[o];
}
static uint32_t rd(uint32_t a, int n) {
    uint32_t v = 0; uint8_t *p = a < 0xF800 ? flash + a : a >= 0x08000000 && a < 0x0800F800 ? flash + (a - 0x08000000) : a >= 0x20000000 && a < 0x20005000 ? ram + (a - 0x20000000) : 0;
    if (a & (n - 1)) DIE("misaligned read %08x", a);
    if (p) { memcpy(&v, p, n); return v; }
    return (a & ~0xFFu) == 0x40023400 ? usb(a, 0, false) : io(a, 0, false);
}
static void wr(uint32_t a, uint32_t v, int n) {
    if (a & (n - 1)) DIE("misaligned write %08x", a);
    if (a >= 0x20000000 && a < 0x20005000) { memcpy(ram + (a - 0x20000000), &v, n); return; }
    if (page_ok(a & ~255u) && n == 4 && flctl == 1u << 16) { buf[(a & 255) / 4] = v; return; }
    if (a >= 0x08000000 && a < 0x0800F800) { if (flctl >> 16 & 1 && page_ok(a & ~255u)) { buf[(a & 255) / 4] = v; return; } DIE("write to flash %08x", a); return; }
    if (n < 4) v &= (1u << 8 * n) - 1;
    if ((a & ~0xFFu) == 0x40023400) usb(a, v, true); else io(a, v, true);
}

/* ---- core ---- */
static int32_t sx(uint32_t v, int b) { return (int32_t)(v << (32 - b)) >> (32 - b); }
#define B(v, h, l) ((v) >> (l) & ((1u << ((h) - (l) + 1)) - 1))
static uint32_t csr(uint32_t n, uint32_t v, bool w) {
    uint32_t *r; static uint32_t sc, xs; switch (n) { case 0x300: r = &mstatus; break; case 0x305: r = &mtvec; break; case 0x341: r = &mepc; break; case 0x342: r = &mcause; break; case 0x340: r = &sc; break; case 0x804: r = &xs; break; default: DIE("csr %x", n); return 0; }
    uint32_t o = *r; if (w) *r = v; return o;
}
static void jump(uint32_t t) { pc = t; if (t & 1 || t >= 0xF700) DIE("jump to %08x", t); }
static uint32_t alu(int f, uint32_t a, uint32_t b, bool alt) { switch (f) { case 0: return alt ? a - b : a + b; case 1: return a << (b & 31); case 2: return (int32_t)a < (int32_t)b; case 3: return a < b; case 4: return a ^ b; case 5: return alt ? (uint32_t)((int32_t)a >> (b & 31)) : a >> (b & 31); case 6: return a | b; } return a & b; }
static uint32_t mul(int f, uint32_t a, uint32_t b) { switch (f) { case 0: return a * b; case 1: return (uint32_t)((int64_t)(int32_t)a * (int32_t)b >> 32); case 2: return (uint32_t)((int64_t)(int32_t)a * (uint64_t)b >> 32); case 3: return (uint32_t)((uint64_t)a * b >> 32); case 4: return !b ? ~0u : a == 0x80000000 && b == ~0u ? a : (uint32_t)((int32_t)a / (int32_t)b); case 5: return b ? a / b : ~0u; case 6: return !b ? a : b == ~0u ? 0 : (uint32_t)((int32_t)a % (int32_t)b); } return b ? a % b : a; }
static void step(void) {
    if (mstatus & 8) { int n = pending(); if (n) { mepc = pc; mcause = 0x80000000u | n; mstatus = (mstatus & ~0x88u) | 0x80; if ((mtvec & 3) != 3) DIE("mtvec"); pc = rd((mtvec & ~3u) + 4 * n, 4); cyc += 6; } }
    uint32_t i = rd(pc & ~1u, 2), p0 = pc; cyc += 2;
    if ((i & 3) != 3) {
        uint32_t d = B(i, 11, 7), s2 = B(i, 6, 2), a = 8 + B(i, 9, 7), b = 8 + B(i, 4, 2); int f = i >> 13; pc += 2;
        int32_t im = sx(B(i, 12, 12) << 5 | s2, 6), jo = sx(B(i, 12, 12) << 11 | B(i, 11, 11) << 4 | B(i, 10, 9) << 8 | B(i, 8, 8) << 10 | B(i, 7, 7) << 6 | B(i, 6, 6) << 7 | B(i, 5, 3) << 1 | B(i, 2, 2) << 5, 12), bo = sx(B(i, 12, 12) << 8 | B(i, 11, 10) << 3 | B(i, 6, 5) << 6 | B(i, 4, 3) << 1 | B(i, 2, 2) << 5, 9); uint32_t lw = B(i, 5, 5) << 6 | B(i, 12, 10) << 3 | B(i, 6, 6) << 2;
        switch ((i & 3) << 3 | f) {
        case 0: { uint32_t u = B(i, 10, 7) << 6 | B(i, 12, 11) << 4 | B(i, 5, 5) << 3 | B(i, 6, 6) << 2; if (!u) DIE("illegal %04x", i); x[b] = x[2] + u; break; }
        case 2: x[b] = rd(x[a] + lw, 4); break; case 6: wr(x[a] + lw, x[b], 4); break;
        case 8: x[d] += im; break; case 9: x[1] = pc; jump(p0 + jo); break; case 10: x[d] = im; break;
        case 11: if (d == 2) x[2] += sx(B(i, 12, 12) << 9 | B(i, 4, 3) << 7 | B(i, 5, 5) << 6 | B(i, 2, 2) << 5 | B(i, 6, 6) << 4, 10); else x[d] = (uint32_t)im << 12; break;
        case 12: switch (B(i, 11, 10)) { case 0: x[a] >>= s2; break; case 1: x[a] = (int32_t)x[a] >> s2; break; case 2: x[a] &= im; break; default: switch (B(i, 6, 5)) { case 0: x[a] -= x[b]; break; case 1: x[a] ^= x[b]; break; case 2: x[a] |= x[b]; break; default: x[a] &= x[b]; } } break;
        case 13: jump(p0 + jo); break; case 14: if (!x[a]) jump(p0 + bo); break; case 15: if (x[a]) jump(p0 + bo); break;
        case 16: x[d] <<= s2; break; case 18: x[d] = rd(x[2] + (B(i, 3, 2) << 6 | B(i, 12, 12) << 5 | B(i, 6, 4) << 2), 4); break;
        case 20: if (!B(i, 12, 12)) { if (s2) x[d] = x[s2]; else jump(x[d]); } else if (s2) x[d] += x[s2]; else { uint32_t t = x[d]; x[1] = pc; jump(t); } break;
        case 22: wr(x[2] + (B(i, 8, 7) << 6 | B(i, 12, 9) << 2), x[s2], 4); break;
        default: DIE("illegal %04x", i);
        }
        x[0] = 0; return;
    }
    i |= rd(pc + 2, 2) << 16; pc += 4; uint32_t d = B(i, 11, 7), a = x[B(i, 19, 15)], b = x[B(i, 24, 20)]; int f = B(i, 14, 12); int32_t im = (int32_t)i >> 20;
    switch (i & 127) {
    case 0x37: x[d] = i & ~4095u; break; case 0x17: x[d] = p0 + (i & ~4095u); break;
    case 0x6F: x[d] = pc; jump(p0 + sx(B(i, 31, 31) << 20 | B(i, 19, 12) << 12 | B(i, 20, 20) << 11 | B(i, 30, 21) << 1, 21)); break; case 0x67: x[d] = pc; jump((a + im) & ~1u); break;
    case 0x63: { bool t; switch (f) { case 0: t = a == b; break; case 1: t = a != b; break; case 4: t = (int32_t)a < (int32_t)b; break; case 5: t = (int32_t)a >= (int32_t)b; break; case 6: t = a < b; break; default: t = a >= b; } if (t) jump(p0 + sx(B(i, 31, 31) << 12 | B(i, 7, 7) << 11 | B(i, 30, 25) << 5 | B(i, 11, 8) << 1, 13)); break; }
    case 0x03: { uint32_t v = rd(a + im, 1 << (f & 3)); x[d] = f == 0 ? (uint32_t)sx(v, 8) : f == 1 ? (uint32_t)sx(v, 16) : v; break; }
    case 0x23: wr(a + sx(B(i, 31, 25) << 5 | B(i, 11, 7), 12), b, 1 << f); break;
    case 0x13: x[d] = alu(f, a, im, f == 5 && B(i, 30, 30)); break; case 0x33: x[d] = B(i, 25, 25) ? mul(f, a, b) : alu(f, a, b, B(i, 30, 30)); if (B(i, 25, 25) && f > 3) cyc += 16; break;
    case 0x0F: break;
    case 0x73: if (!f) { if (i == 0x30200073) { pc = mepc; mstatus = (mstatus & ~8u) | (mstatus >> 4 & 8) | 0x80; } else DIE("system %08x", i); } else { uint32_t n = i >> 20, v = f & 4 ? B(i, 19, 15) : a, o = csr(n, 0, false); int k = f & 3; if (k == 1) csr(n, v, true); else if (B(i, 19, 15)) csr(n, k == 2 ? o | v : o & ~v, true); x[d] = o; } break;
    default: DIE("illegal %08x", i);
    }
    x[0] = 0;
}

/* ---- time: the counter, the supply, the watchdog, tube pulses ---- */
static double pulse_every, edge_next; static uint64_t pulses, plant_t; static bool echo; static double peak;
static void reset(uint32_t why) { memset(gpio, 0, sizeof gpio); for (int p = 0; p < 3; p++) gpio[p][0] = gpio[p][1] = gpio[p][7] = 0x44444444; memset(t2, 0, sizeof t2); memset(t3, 0, sizeof t3); memset(dma, 0, sizeof dma); memset(stk, 0, sizeof stk); memset(ien, 0, sizeof ien); memset(ub, 0, sizeof ub); ahb = apb1 = apb2 = afio1 = adc2 = latency = ic1 = ic2 = isr1 = isr2 = 0; iw_on = false; mstatus = 0; pc = 0; born = cyc; klock = mlock = 2; rstf = why; lit_now = -1; for (int i = 0; i < 32; i++) x[i] = 0xDEADBEEF; x[0] = 0; for (unsigned i = 0; i < sizeof ram; i++) ram[i] = rand(); }
static int resets;
static void tick(uint64_t to) {
    while (cyc < to && !dead) {
        uint64_t c0 = cyc; step(); uint32_t dc = cyc - c0;
        if (stk[0] & 1) { uint32_t o = stk[2]; stk[2] += dc; if (o < stk[4] && stk[2] >= stk[4]) { stk[1] = 1; if (stk[0] & 8) stk[2] = 0; } else if (o > stk[4] + 2000) DIE("light timer ran past its end: %u of %u", o, stk[4]); }
        while (plant_t < cyc) { plant_t += F * 100; double t = ontime(), c = 6.2e-9, e = .5 * c * volts * volts + 12.3e-5 * t * t * 1e-4 - volts * (volts / 20e6 + (volts > 330 ? tube_a : 0)) * 1e-4; volts = fmin(sqrt(fmax(e, 0) * 2 / c), 494); if (volts > peak) peak = volts; sense += ((open_divider ? 0 : volts * .12 / 40.12) - sense) * .1 / 12; }
        bool hi = cyc < hi_until || (nib(PA, 6) == 8 && (gpio[PA][3] >> 6 & 1));
        if (hi != tube_was) { tube_was = hi; tube_t = cyc; if ((t3[0] & 1) && (t3[8] >> (hi ? 0 : 4) & 1)) { if (t3[6] != 0x8281 || (t3[8] & 0xFF) != 0x31) DIE("capture set up wrong"); t3[hi ? 13 : 14] = (uint32_t)(cyc / (t3[10] + 1)) & 0xFFFF; t3[4] |= hi ? 2 : 4; } }
        if ((adc2 & 0x102) == 0x102 && (dma[0] & 1) && dma[1] && cyc >= dma_t) {       /* a flat top, then a 3 us decay */
            uint16_t q = (uint16_t)(4095 * (hi ? 1 : exp(-((cyc - tube_t) / 48.0) / 3))); unsigned k = (dma[3] & 0xFFFFFF) + 2 * (48 - dma[1]); if (dma[3] < 0x20000000 || k + 2 > sizeof ram) DIE("DMA address %x", dma[3]); memcpy(ram + k, &q, 2); dma[1]--; dma_t += 68;
        }
        if (iw_on && cyc - iw_t > (uint64_t)(iw_rl + 1) * (4u << iw_psc) * 1024) { resets++; reset(1u << 29); }
        if (pulse_every && cyc / 48.0 > edge_next) { bool on = volts > 330; if (on) hi_until = cyc + F * (echo ? 3 : 20); if (echo) { echo = false; edge_next += pulse_every - 40; } else { if (on) pulses++; echo = true; edge_next += 40; } }      /* each pulse rings once, 40 us later */
    }
}
static void us(double u) { tick(cyc + (uint64_t)(u * F)); }
#define UNTIL(c, limit) ({ uint64_t t_ = cyc; while (!(c) && !dead && cyc - t_ < (uint64_t)((limit) * 48.0)) tick(cyc + 1); (cyc - t_) / 48.0; })

/* ---- Muon3 as the bus master, 100 kHz: 90 us a byte ---- */
static double stretch; static void hold(double t) { if (t > stretch) stretch = t; }
static bool start(uint8_t ad, bool read) { us(100); if (!(ic1 & 1) || !(ic1 & 0x400) || (afio1 >> 2 & 7) != 3 || (afio1 >> 24 & 7) != 4 || nib(PC, 18) != 0xB || nib(PC, 19) != 0xB) return false; if ((ioa >> 1 & 127) != ad) return false; isr2 = 2 | (read ? 4 : 0); isr1 |= 2 | (read ? 0x80 : 0); hold(UNTIL(!(isr1 & 2), 20000)); if (isr1 & 2) return false; return true; }
static bool i2c_w(uint8_t ad, const uint8_t *p, int n) { if (!start(ad, false)) return false; for (int i = 0; i < n; i++) { us(90); idr = p[i]; irx = false; isr1 |= 0x40; hold(UNTIL(irx, 20000)); } isr1 |= 0x10; isr2 = 0; UNTIL(!(isr1 & 0x10), 20000); return true; }
static bool i2c_r(uint8_t ad, uint8_t reg, uint8_t *o, int n) {
    if (!start(ad, false)) return false; us(90); idr = reg; irx = false; isr1 |= 0x40; hold(UNTIL(irx, 20000));
    if (!start(ad, true)) return false; itxw = false; hold(UNTIL(itxw, 20000)); uint8_t sh = idr; itxw = false; isr1 |= 0x80;
    for (int i = 0; i < n; i++) { us(90); o[i] = sh; if (i == n - 1) break; hold(UNTIL(itxw, 20000)); sh = idr; itxw = false; isr1 |= 0x80; }
    isr1 = (isr1 & ~0x80) | 0x400; isr2 = 0; UNTIL(!(isr1 & 0x400), 20000); return true;
}
static uint32_t get(uint8_t ad, uint8_t r, int n) { uint8_t b[4] = { 0 }; CHECK(i2c_r(ad, r, b, n), "no answer from 0x%02x", ad); return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24; }
static void put(uint8_t ad, uint8_t r, uint8_t v) { uint8_t b[2] = { r, v }; CHECK(i2c_w(ad, b, 2), "no answer"); }

/* ---- a PC on the USB port ---- */
static uint8_t *ubuf(int e) { return ram + (udma[e] - 0x20000000); }
static void ufire(uint8_t st, int len) { ub[7] = st; ub[8] = len; ub[6] |= 2; UNTIL(!(ub[6] & 2), 5000); us(10); }
/* the real chip reports an old endpoint number, often 2, with a SETUP */
static bool uout(int e, int pid, const void *p, int n, int *tog) { if ((uctl[e] >> 2 & 3) != 0 && pid != 3) return false; bool ok = pid == 3 || (uctl[e] >> 7 & 1) == *tog; memcpy(ubuf(e), p, n); if (pid != 3 && (uctl[e] & 0x10) && ok) uctl[e] ^= 0x80; ufire(pid << 4 | (pid == 3 ? 2 : e) | (ok ? 0x40 : 0), n); *tog ^= 1; return ok; }
static int uin(int e, uint8_t *o, int *tog) { if ((uctl[e] & 3) == 3) return -2; if (uctl[e] & 3) return -1; int n = ulen[e]; if ((uctl[e] >> 6 & 1) != *tog) return -3; memcpy(o, ubuf(e), n); if (uctl[e] & 0x10) uctl[e] ^= 0x40; ufire(2 << 4 | e, 0); *tog ^= 1; return n; }
static int control(uint8_t t, uint8_t r, uint16_t v, uint16_t i, uint16_t n, uint8_t *d) {
    uint8_t s[8] = { t, r, v, v >> 8, i, i >> 8, n, n >> 8 }; int tg = 0, got = 0; uout(0, 3, s, 8, &tg); if ((uctl[0] & 3) == 3) return -1; tg = 1;
    if (t & 0x80) { for (;;) { int k = uin(0, d + got, &tg); if (k < 0) return -2; got += k; if (k < 64 || got >= n) break; } tg = 1; if (!uout(0, 0, s, 0, &tg)) return -3; }
    else { if (n && !uout(0, 0, d, n, &tg)) return -4; tg = 1; if (uin(0, s, &tg) != 0) return -5; }
    return got;
}
static int intog, outtog; static int serial(char *o, int max, double wait_us) { int n = 0; for (double t = 0; t < wait_us; t += 200) { uint8_t b[64]; int k; while ((k = uin(3, b, &intog)) >= 0 && n + k < max) { memcpy(o + n, b, k); n += k; } if (k == -3) CHECK(0, "data toggle"); us(200); } o[n] = 0; return n; }

int main(int c, char **v) {
    FILE *f = fopen(c > 1 ? v[1] : "build/geiger.bin", "rb"); memset(flash, 255, sizeof flash); if (!f || !fread(flash, 1, 0xF700, f)) return puts("no binary"), 1; fclose(f);
    setvbuf(stdout, 0, _IOLBF, 0); reset(0); uint8_t A = 0x2F, b[256];
    if (c > 2) {        /* build/emu build/diag.bin OUT: the diagnostic build with a host that never configures it; writes its flash record to OUT */
        diag = true; us(1000000); ub[6] |= 1; us(100); control(0x80, 6, 0x100, 0, 64, b); for (int i = 0; i < 130 && !booted; i++) us(100000);
        FILE *o = fopen(v[2], "wb"); fwrite(flash + 0x8000, 1, 0x2000, o); fclose(o); printf("record after %.1f s, %d restart into the loader\n", cyc / 48e6, booted); return booted != 1;
    }
    us(100000); CHECK(!(afio1 >> 24 & 7), "SWD must stay open at first"); us(200000); CHECK(volts == 0 && ontime() == 0, "no voltage at power-up");
    CHECK(get(A, REG_ID, 1) == 0x47 && get(A, REG_FW, 1) == 0x14, "identity"); CHECK(!i2c_w(0x30, b, 1), "answers to a foreign address"); CHECK(i2c_r(A, 0, b, REG_LEN) && b[0] == 0x47 && b[REG_BRIGHT] == 255 && b[REG_LEN - 1] == 0, "whole map"); CHECK(fabs(get(A, REG_VDD, 2) - 3300.0) < 15, "rail %u mV", get(A, REG_VDD, 2));
    put(A, REG_CTRL, 1); us(2000000); tube_a = 3e-6; us(300000); CHECK(fabs(volts - 400) < 5 && get(A, REG_STATUS, 1) == (ST_HV | ST_READY), "%g V status %x", volts, get(A, REG_STATUS, 1)); CHECK(fabs(get(A, REG_HV, 2) - 4000.0) < 50, "%u", get(A, REG_HV, 2)); CHECK(peak < 420, "%g", peak);
    printf("400 V: %.1f V after 2.3 s, peak %.1f, on-time %.1f us\n", volts, peak, ontime());
    /* pulses with an echo each, while the bus and every light are busy */
    put(A, REG_CMD, CMD_CLEAR); us(20000); uint8_t w[LEDS + 1]; w[0] = REG_LED; for (int i = 0; i < LEDS; i++) w[i + 1] = i * 6 + 5; CHECK(i2c_w(A, w, LEDS + 1), "lights"); CHECK(i2c_r(A, REG_LED, b, LEDS) && !memcmp(b, w + 1, LEDS), "lights read back"); us(20000);
    uint32_t n0 = get(A, REG_COUNT, 4); CHECK(!n0, "%u", n0); memset(lit, 0, sizeof lit); uint64_t t0 = cyc; edge_next = cyc / 48.0 + 10; pulse_every = 2137; po_count = 0; stretch = 0;
    for (int i = 0; i < 200; i++) i2c_r(A, i % 0x20, b, 8); us(2100000); uint32_t cps = get(A, REG_CPS, 2); pulse_every = 0; us(1000); pins(); double T = cyc - t0;
    CHECK(get(A, REG_COUNT, 4) == pulses && pulses > 600, "%u counted, %llu sent", get(A, REG_COUNT, 4), (unsigned long long)pulses); CHECK(po_count == (int)pulses, "%d outputs", po_count); CHECK(po_min > 150 && po_max < 450, "pulse output %g to %g us", po_min, po_max); CHECK(fabs(cps - 468.0) < 4, "%u", cps); CHECK(stretch < 1000, "clock held %g us", stretch);
    CHECK(abs((int)get(A, REG_WIDTH, 2) - 80) <= 2, "length %u", get(A, REG_WIDTH, 2)); printf("pulses: %llu sent, %u counted; longest hold on the I2C clock %.0f us\n", (unsigned long long)pulses, get(A, REG_COUNT, 4), stretch);
    double worst = 0; for (int i = 0; i < LEDS; i++) { double x_ = (i * 6 + 5), on = 3 + floor(x_ * x_ * 177 / 65025), e = fabs(lit[i] / T * 8400 - on) ; if (e > worst) worst = e; } CHECK(worst < 6, "a light is %g us off", worst); printf("lights: all 42 within %.1f us of their set time\n", worst);
    for (int i = 0; i < 40; i++) { w[1] = 0; } memset(w + 1, 0, LEDS); i2c_w(A, w, LEDS + 1); us(20000); memset(lit, 0, sizeof lit); us(50000); uint64_t s = 0; for (int i = 0; i < LEDS; i++) s += lit[i]; CHECK(!s, "dark");
    /* USB: enumerate, open the port, read the log, type a command */
    ub[6] |= 1; us(100); CHECK(ub[0] == 0x29 && (afioc & 0xCF) == 0xCC + 1 - 1 && nib(PC, 17) == 8 && nib(PC, 16) == 4 && (gpio[PC][3] >> 17 & 1), "USB pins %x", afioc);
    CHECK(control(0x80, 6, 0x100, 0, 64, b) == 18 && b[0] == 18 && b[7] == 64, "device descriptor"); CHECK(control(0, 5, 9, 0, 0, b) == 0 && ub[3] == 9, "address %d", ub[3]); CHECK(control(0x80, 6, 0x200, 0, 9, b) == 9 && b[2] == 75, "short read"); CHECK(control(0x80, 6, 0x200, 0, 255, b) == 75, "configuration");
    int walk = 0, ends = 0; while (walk < 75 && b[walk]) { if (b[walk + 1] == 5) ends++; walk += b[walk]; } CHECK(walk == 75 && ends == 3, "descriptor chain %d, %d endpoints", walk, ends); CHECK(control(0x80, 6, 0x303, 0x409, 255, b) == 50 && b[2] == 'A', "serial number"); CHECK(control(0x80, 6, 0x600, 0, 10, b) == -1, "unknown descriptor must stall");
    CHECK(control(0, 9, 1, 0, 0, b) == 0, "configure"); uint8_t lc[7] = { 0, 0x4B, 0, 0, 0, 0, 8 }; CHECK(control(0x21, 0x20, 0, 0, 7, lc) == 0 && control(0xA1, 0x21, 0, 0, 7, b) == 7 && !memcmp(lc, b, 7), "line coding"); CHECK(control(0x21, 0x22, 3, 0, 0, b) == 0, "open");
    char t[4096]; intog = outtog = 0; serial(t, 4096, 1100000); CHECK(strstr(t, " count=") && strstr(t, " hv=") && strstr(t, "\r\n"), "log: %s", t); printf("USB log: %s", strstr(t, "s=") ? strstr(t, "s=") : "none\n");
    CHECK(uout(2, 0, "r 0 2\rle", 8, &outtog), "send"); CHECK(uout(2, 0, "d 7 99\r", 7, &outtog), "send"); serial(t, 4096, 20000); CHECK(strstr(t, "47 14\r\n") && strstr(t, "ok\r\n"), "%s", t); CHECK(get(A, REG_LED + 6, 1) == 99, "light set over USB"); CHECK(get(A, REG_STATUS, 1) & ST_USB, "USB status");
    /* a typed line for every pulse and the shape of most, with the supply on and off */
    CHECK(uout(2, 0, "stream 1\r", 9, &outtog), "send"); edge_next = cyc / 48.0 + 10; pulse_every = 30011; serial(t, 4096, 400000); pulse_every = 0; int np = 0, nw = 0, good = 0; for (char *q = t; (q = strstr(q, "p=")); q++) if (q[-1] == '\n' && !strncmp(strstr(q, "width=") ?: "", "width=20.", 9)) np++; for (char *q = t; (q = strstr(q, "w=")); q++) { char *z = strstr(q, "took="); if (!z || !(z = strchr(z + 5, ' ')) || strlen(z) < 99) continue; nw++; good += !strncmp(z + 1, "ffffffffffff", 12) && !strncmp(z + 91, "000000", 6); }
    CHECK(np >= 13 && nw >= 11 && good == nw, "%d pulses, %d shapes, %d right: %s", np, nw, good, t); printf("pulse stream: %d lengths, %d shapes; %.90s\n", np, nw, strstr(t, "w=") ? strstr(t, "w=") : "none");
    CHECK(uout(2, 0, "stream 0\r", 9, &outtog), "send"); us(20000);
    int bad = outtog ^ 1; memcpy(ubuf(2), "hv 0\r", 5); CHECK(!uout(2, 0, "hv 0\r", 5, &bad), "repeat"); us(5000); CHECK(get(A, REG_CTRL, 1) == 1, "a repeated packet must be ignored");
    /* over-long line, then the port closed with data waiting */
    char lg[64]; memset(lg, 'a', 64); for (int i = 0; i < 3; i++) { uout(2, 0, lg, 64, &outtog); us(2000); } uout(2, 0, "\rr 0 1\r", 7, &outtog); serial(t, 4096, 20000); CHECK(strstr(t, "47\r\n") && !strchr(t, '?'), "%s", t); control(0x21, 0x22, 0, 0, 0, b); us(1200000); CHECK(get(A, REG_ID, 1) == 0x47, "alive with the port closed");
    /* stored address and calibration, across a power cycle */
    put(A, REG_ADDR, 0x44); put(A, REG_CAL, (uint8_t)-10); put(A, REG_CMD, CMD_SAVE); us(50000); CHECK(flash[0xF704] == 0x44, "%x", flash[0xF704]); CHECK(get(A, REG_ID, 1) == 0x47, "old address until the reset");
    CHECK(uout(2, 0, "boot\r", 5, &outtog), "send"); us(60000); CHECK(booted == 1, "boot command: %d restarts into the loader", booted); klock = 2;
    volts = sense = tube_a = 0; links = 0; reset(0); us(300000); CHECK(get(0x44, REG_ID, 1) == 0x47 && (int8_t)get(0x44, REG_CAL, 1) == -10, "stored settings"); CHECK(!volts && !get(0x44, REG_CTRL, 1), "off again after a reset"); put(0x44, REG_ADDR, 0); put(0x44, REG_CAL, 0); put(0x44, REG_CMD, CMD_SAVE); us(50000);
    for (int i = 0; i < 4; i++) { links = i; reset(0); us(300000); CHECK(get(0x2F + (3 - i), REG_ID, 1) == 0x47, "links %d", i); }
    /* power-up: the lights run by themselves; the self-test gives one 20 us pulse; setting a light stops the show */
    CHECK(get(A, REG_LEDMODE, 1) == 2, "loops after a reset"); memset(lit, 0, sizeof lit); us(3000000); int on_ = 0; for (int i = 0; i < LEDS; i++) on_ += lit[i] > 0; CHECK(on_ == LEDS, "%d lights used", on_);
    ub[6] |= 1; us(100); control(0, 5, 9, 0, 0, b); control(0, 9, 1, 0, 0, b); control(0x21, 0x22, 3, 0, 0, b); intog = outtog = 0; put(A, REG_CMD, CMD_CLEAR); us(5000); CHECK(uout(2, 0, "check\r", 6, &outtog), "send"); us(20000); CHECK(get(A, REG_COUNT, 4) == 1 && get(A, REG_WIDTH, 2) >= 78 && get(A, REG_WIDTH, 2) < 130, "self-test: %u counts of %u", get(A, REG_COUNT, 4), get(A, REG_WIDTH, 2));
    put(A, REG_LED, 9); us(20000); CHECK(get(A, REG_LEDMODE, 1) == 0, "host takes over"); memset(lit, 0, sizeof lit); us(50000); CHECK(lit[0] && !lit[5], "only the host's light");
    /* faults */
    open_divider = true; peak = 0; put(A, REG_CTRL, 1); us(2500000); CHECK(get(A, REG_FAULT, 1) == 1 && !ontime() && peak <= 494, "open divider: fault %u, %g V", get(A, REG_FAULT, 1), peak); put(A, REG_CTRL, 0); CHECK(!get(A, REG_FAULT, 1), "cleared"); open_divider = false;
    put(A, REG_CTRL, 1); us(1500000); CHECK(ontime() > 0, "running"); put(A, REG_CTRL, 0); us(300); CHECK(!ontime(), "stops at once");
    put(A, REG_CTRL, 1); us(1500000); ien[0] &= ~(1u << 12); us(700000); CHECK(resets == 1 && !ontime(), "watchdog: %d resets", resets); us(300000); CHECK(get(A, REG_STATUS, 1) == ST_WDT, "status %x", get(A, REG_STATUS, 1));
    isr2 = 2; us(400000); isr2 = 0; CHECK(get(A, REG_ID, 1) == 0x47, "bus restart");
    printf("%d checks, %d failed, %.1f s of chip time\n", checks, fails, cyc / 48e6); return fails != 0;
}
