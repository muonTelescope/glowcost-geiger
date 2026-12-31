/* Tests of everything that does not touch the chip. The supply model is a rough energy balance fitted to the ngspice start-up time
 * (380 V after 29 ms at 15 us), its discharge times (6.2 nF) and the board's two 40 M chains; the strength factor covers weak and strong boards. */
#include <stdio.h>
#include <string.h>
#include <math.h>
#include "shell.h"
#include "fx.h"
static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL line %d: %s  ", __LINE__, #c); printf(__VA_ARGS__); puts(""); } } while (0)

struct sim { double f, v, k, tube, vdd, vref; bool open, shorted; int tick; };
static void run(struct hv *h, struct sim *m, int ms, double *peak) {
    for (int i = 0; i < ms; i++) {
        double t = h->ontime / 48.0, c = 6.2e-9, e = .5 * c * m->v * m->v + m->k * 8.2e-5 * t * t * 1e-3 - m->v * (m->v / 20e6 + (m->v > 330 ? m->tube : 0)) * 1e-3;
        m->v = m->shorted ? 0 : sqrt(fmax(e, 0) * 2 / c); if (m->v > 494) m->v = 494;       /* limiter diode */
        m->f += (m->v * .12 / 40.12 - m->f) / 12;                                           /* 120 k and 100 nF at the pin */
        if (peak && m->v > *peak) *peak = m->v;
        if (++m->tick % 5 == 0) {
            double s = m->open ? 0 : m->f; int a = (int)(fmin(s / m->vdd, 1) * 4095 + .5), r = (int)(m->vref / m->vdd * 4095 + .5);
            hv_step(h, 32u * (unsigned)a, 32u * (unsigned)r, 32, 0);
            CHECK(h->ontime <= ON_MAX, "%u", h->ontime);
        }
    }
}

int main(void) {
    struct hv h; struct sim m;
    /* never drives unless asked */
    hv_init(&h); m = (struct sim){ 0, 0, 1, 20e-6, 3.3, 1.2, 0, 0 }; run(&h, &m, 3000, 0); CHECK(h.ontime == 0 && m.v == 0, "%g", m.v);
    /* start-up and regulation: weak to strong boards, light to heavy tube current, both ends of the 3.3 V rail */
    double worst = 0, slow = 0, dip[2] = { 1e9, 1e9 }, top[2] = { 0 };
    for (double k = .67; k <= 2.01; k += .33) for (int j = 0; j < 3; j++) for (int r = 0; r < 3; r++) {
        double peak = 0; hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, k, (double[]){ 0, 5e-6, 20e-6 }[j], (double[]){ 3.135, 3.3, 3.465 }[r], 1.2, 0, 0 };
        int t = 0; while (t < 8000 && !hv_ready(&h)) run(&h, &m, 10, &peak), t += 10;
        run(&h, &m, 4000, &peak); if (peak > worst) worst = peak; if (t > slow) slow = t;
        CHECK(fabs(m.v - 400) < 3 && hv_ready(&h) && !h.fault, "k=%g tube=%g vdd=%g gives %g V fault %d", k, m.tube, m.vdd, m.v, h.fault);
        for (int big = 0; big < 2; big++) {      /* tube current jumps by 5 uA, then between nothing and the most the tube may draw */
            double a = m.tube; m.tube = big ? (m.tube > 1e-5 ? 0 : 20e-6) : fabs(m.tube - 5e-6); double lo = 1e9, hi = 0; for (int i = 0; i < 3000; i++) { run(&h, &m, 1, 0); lo = fmin(lo, m.v); hi = fmax(hi, m.v); if (i == (big ? 800 : 300)) CHECK(fabs(m.v - 400) < 8, "%g uA to %g: %g V, not settled", a * 1e6, m.tube * 1e6, m.v); }
            CHECK(lo > (big ? 300 : 370) && hi < (big ? 460 : 430) && !h.ovp && fabs(m.v - 400) < 3, "k=%g big=%d %g uA to %g: %g to %g", k, big, a * 1e6, m.tube * 1e6, lo, hi); if (lo < dip[big]) dip[big] = lo; if (hi > top[big]) top[big] = hi; }
    }
    CHECK(worst < 420, "overshoot %g", worst); printf("start-up: ready within %.1f s, highest %.0f V; tube current jumps by 5 uA: %.0f to %.0f V, by 20 uA: %.0f to %.0f V\n", slow / 1000, worst, dip[0], top[0], dip[1], top[1]);
    /* the chip's reference is 1.16 to 1.24 V: how far off is the tube, and does the calibration register reach it */
    for (int s = -1; s <= 1; s += 2) { hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, 1, 5e-6, 3.3, 1.2 + s * .04, 0, 0 }; run(&h, &m, 8000, 0); CHECK(fabs(m.v - 400) < 15, "%g", m.v); printf("reference %.2f V: tube at %.0f V before calibration\n", m.vref, m.v); }
    /* open divider, shorted output, dead converter */
    double peak = 0; hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, 2, 0, 3.3, 1.2, 1, 0 }; run(&h, &m, 5000, &peak); CHECK(h.fault == FAULT_NO_SENSE && h.ontime == 0, "%d", h.fault); CHECK(peak <= 494, "%g", peak); printf("open divider: latched off after a peak of %.0f V\n", peak);
    hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, 1, 0, 3.3, 1.2, 0, 1 }; run(&h, &m, 5000, 0); CHECK(h.fault == FAULT_NO_SENSE && !h.ontime, "%d", h.fault);
    hv_request(&h, true); run(&h, &m, 100, 0); CHECK(h.fault && !h.ontime, "asking again must not clear the latch");
    hv_request(&h, false); CHECK(!h.fault && !h.on, "stop clears it");
    hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, .12, 20e-6, 3.3, 1.2, 0, 0 }; run(&h, &m, 9000, 0); CHECK(h.fault == FAULT_TOO_LOW && !h.ontime, "%d at %g V", h.fault, m.v);
    /* a board as weak as the first real one: tube current pulls it below 400 V, but it must go on counting, and recover */
    hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, .27, 0, 3.3, 1.2, 0, 0 }; run(&h, &m, 6000, 0); CHECK(!h.fault && hv_ready(&h), "%g V", m.v);
    m.tube = 4e-6; run(&h, &m, 20000, 0); CHECK(!h.fault && h.ontime && !hv_ready(&h) && m.v > 340 && m.v < 392, "fault %d at %g V", h.fault, m.v); m.tube = 0; run(&h, &m, 4000, 0); CHECK(!h.fault && hv_ready(&h), "%g V", m.v);
    hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, 1, 5e-6, 3.3, 1.2, 0, 0 }; run(&h, &m, 4000, 0); for (int i = 0; i < 10; i++) { hv_step(&h, 0, 0, 32, 0); CHECK(!h.ontime, "bad reading must stop the drive"); } CHECK(h.fault == FAULT_ADC, "%d", h.fault);
    /* over-voltage trip and restart */
    hv_init(&h); hv_request(&h, true); m = (struct sim){ 0, 0, 1, 5e-6, 3.3, 1.2, 0, 0 }; run(&h, &m, 4000, 0); m.v = 460; m.f = 460 * .12 / 40.12; run(&h, &m, 5, 0); CHECK(h.ovp && !h.ontime, "trip"); run(&h, &m, 4000, 0); CHECK(!h.ovp && hv_ready(&h), "restart, %g V", m.v);

    /* pulses */
    struct counter c = { 0 }; CHECK(pulse_edge(&c, 0, 0), "first"); CHECK(!pulse_edge(&c, 160, 0), "echo"); CHECK(pulse_edge(&c, 760, 0), "next"); CHECK(pulse_edge(&c, 800, 66), "timer wrapped to nearly the same value"); CHECK(pulse_edge(&c, 65500, 200) && pulse_edge(&c, 564, 200) && !pulse_edge(&c, 700, 200), "across the wrap"); CHECK(c.total == 5, "%u", c.total);
    c = (struct counter){ 0 }; for (int s = 0; s < 200; s++) { c.total += 7; second_tick(&c); } CHECK(c.cps == 7 && c.cpm == 420, "%u %u", c.cps, c.cpm); for (int s = 0; s < 60; s++) second_tick(&c); CHECK(!c.cpm && !c.sum, "%u", c.cpm);

    /* pulse lengths: an echo's end, a late end and the timer's wrap must not spoil them */
    struct shape h_ = { 0 }; CHECK(!shape_end(&h_, 50), "no pulse open"); shape_start(&h_, 65500); CHECK(shape_end(&h_, 44) && h_.width == 80 && h_.bin[10] == 1, "%u", h_.width); CHECK(!shape_end(&h_, 200), "echo"); shape_start(&h_, 100); CHECK(!shape_end(&h_, 90), "end of the one before"); CHECK(shape_end(&h_, 2100) && h_.bin[BINS - 1] == 1, "long");
    c = (struct counter){ 0 }; pulse_edge(&c, 65000, 10); CHECK(pulse_edge(&c, 3464, 11) && c.gap_us == 1000, "%u", c.gap_us); CHECK(pulse_edge(&c, 0, 5011) && c.gap_us == 5000000, "%u", c.gap_us);
    /* effects: every one lights something, none gets stuck, and the loop shows them all */
    for (unsigned e = 1; e <= EFFECTS; e++) { struct fx f = { 0 }; unsigned any = 0, used = 0; uint8_t seen[LEDS] = { 0 }; for (int t = 0; t < 70000; t++) { fx_step(&f, e, t % 500 == 0); if (t > 66000) for (int i = 0; i < LEDS; i++) { any += f.out[i] > 100; seen[i] |= f.out[i] > 60; } } for (int i = 0; i < LEDS; i++) used += seen[i]; CHECK(any && used == LEDS, "effect %u lights %u", e, used); }
    { struct fx f = { 0 }; unsigned shown = 0; for (int t = 0; t < FX_SHOW * EFFECTS; t++) { fx_step(&f, 0, 0); shown |= 1u << f.now; } CHECK(shown == (1u << EFFECTS) - 1, "%x", shown); }

    /* registers */
    struct state s; uint8_t o[REG_LEN], z[REG_LEN]; state_init(&s); snapshot(&s, o); CHECK(o[REG_ID] == 0x47 && !o[REG_CTRL] && !o[REG_STATUS], "defaults");
    s.n.total = 0x12345678; snapshot(&s, o); CHECK(o[4] == 0x78 && o[7] == 0x12, "little-endian");
    reg_write(&s, 0x0E, 0x10); CHECK(s.hv.target == 4000, "half a setpoint must not act"); reg_write(&s, 0x0F, 0x0E); CHECK(s.hv.target == 3600, "%u", s.hv.target);
    reg_write(&s, 0x0E, 0xFF); reg_write(&s, 0x0F, 0xFF); CHECK(s.hv.target == DV_MAX, "clamped"); reg_write(&s, 0x0E, 0); reg_write(&s, 0x0F, 0); CHECK(s.hv.target == DV_MIN, "clamped");
    snapshot(&s, o); for (int r = 0; r < 256; r++) if (r >= REG_LEN || r == 0x13 || r < 3 || (r >= 4 && r < 14) || (r >= 0x12 && r <= 0x19) || r == 0x1E || r == 0x1F) reg_write(&s, (uint8_t)r, 0xEE); snapshot(&s, z); CHECK(!memcmp(o, z, REG_LEN), "read-only registers changed");
    reg_write(&s, REG_ADDR, 0x03); CHECK(!s.addr, "reserved address refused"); reg_write(&s, REG_ADDR, 0x40); CHECK(s.addr == 0x40, "stored"); reg_write(&s, REG_CAL, 100); CHECK(!s.cal, "calibration limited");
    for (int v = 1, p = 0; v < 256; v++) { int u = light_us((uint8_t)v, 255); CHECK(u >= p && u >= 3 && u <= 180, "%d %d", v, u); p = u; } CHECK(!light_us(0, 255) && !light_us(255, 0), "dark");
    struct cfg g = { CFG_MAGIC, 0x31, -3, 0 }; g.sum = cfg_sum(&g); CHECK(cfg_ok(&g), "good"); g.cal = -4; CHECK(!cfg_ok(&g), "corrupt"); memset(&g, 255, sizeof g); CHECK(!cfg_ok(&g), "erased");

    /* typed commands, then a few hundred thousand random lines under the address checker */
    char a[OUT_MAX + 1]; unsigned n; state_init(&s);
#define SAY(l, want) (n = shell_line(&s, l, a), a[n] = 0, !strcmp(a, want))
    CHECK(SAY("hv 1", "ok\r\n") && s.hv.on, "%s", a); CHECK(SAY("hv 0", "ok\r\n") && !s.hv.on, "%s", a); CHECK(a[0] && !SAY("hv 2", "ok\r\n") && !s.hv.on, "%s", a); CHECK(SAY("led 42 200", "ok\r\n") && s.led[41] == 200, "%s", a); CHECK(!SAY("led 43 1", "ok\r\n"), "%s", a);
    CHECK(SAY("r 0 2", "47 14\r\n"), "%s", a); CHECK(SAY("w 0x0e 0x10 0x0e", "ok\r\n") && s.hv.target == 3600, "%u", s.hv.target); CHECK(!SAY("w 0x1d 5 999", "ok\r\n") && s.bright == 255, "a bad line changes nothing"); CHECK(!SAY("r 70 32", ""), "%s", a);
    s.hv.on = true; CHECK(SAY("boot", "ok\r\n") && s.boot && !s.hv.on, "boot turns the voltage off first"); CHECK(!SAY("boot 1", "ok\r\n"), "boot takes no argument"); s.boot = false;
    CHECK(s.mode == 0, "setting a light takes over"); CHECK(SAY("fx 3", "ok\r\n") && s.mode == 5, "%u", s.mode); CHECK(SAY("fx 0", "ok\r\n") && s.mode == 2 && !SAY("fx 12", "ok\r\n"), "%u", s.mode); reg_write(&s, REG_LEDMODE, 14); CHECK(s.mode == 2, "no such effect");
    s.hv.on = true; CHECK(!SAY("check", "ok\r\n") && !s.check, "no self-test with the supply on"); s.hv.on = false; for (int i = 0; i < BINS; i++) s.shape.bin[i] = 65535; n = shell_line(&s, "shape", a); CHECK(n < OUT_MAX && a[n - 1] == '\n', "%u", n);
    struct wave wv; memset(&wv, 255, sizeof wv); CHECK(wave_line(&wv, a) < OUT_MAX && event_line(&(struct event){ ~0u, ~0u, 65535 }, a) < OUT_MAX, "lines fit"); s.shape.avg = ~0u;
    unsigned x = 1; const char *bits[] = { "hv", "led", "r", "w", "all", "save", "clear", " ", "0", "1", "42", "0x1f", "65535", "99999", "-", "0x", "x" };
    for (int i = 0; i < 300000; i++) { char l[64] = ""; for (int j = 0; j < 7; j++) { x = x * 1103515245 + 12345; const char *w = bits[(x >> 16) % 17]; if (strlen(l) + strlen(w) + 2 < sizeof l) { strcat(l, w); if (x >> 30) strcat(l, " "); } } n = shell_line(&s, l, a); if (n > OUT_MAX) CHECK(0, "%u", n); }
    s.n.total = s.uptime = 0xFFFFFFFF; s.n.cps = s.n.cpm = s.hv.dv = 65535; CHECK(log_line(&s, a) < OUT_MAX, "log line fits");
    printf("%d checks, %d failed\n", checks, fails); return fails != 0;
}
