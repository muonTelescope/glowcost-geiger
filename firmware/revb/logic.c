#include "logic.h"
#include "fx.h"

void hv_init(struct hv *h) { *h = (struct hv){ .target = DV_DEFAULT }; }

static void off(struct hv *h) { h->ontime = 0; h->acc = 0; h->sp = 0; h->t_sense = h->t_low = 0; }

void hv_request(struct hv *h, bool on) {
    if (!on) { h->on = h->ovp = false; h->fault = FAULT_NONE; h->t_adc = 0; off(h); }
    else h->on = true;
}

static void fail(struct hv *h, uint8_t why) { h->fault = why; off(h); }

bool hv_ready(const struct hv *h) { return h->on && !h->ovp && !h->fault && h->sp == h->target && h->dv + DV_BAND >= h->target && h->dv <= h->target + DV_BAND; }

void hv_step(struct hv *h, uint32_t sense, uint32_t ref, unsigned n, int cal) {
    /* The reference is 1.2 V, so it reads 1489 at 3.3 V. Outside 2.4 to 4.1 V of supply the reading is not believable. */
    if (!n || ref < 1200 * n || ref > 2048 * n) {
        h->vdd = 0; h->ontime = 0;
        if (h->on && !h->fault && ++h->t_adc >= 10) fail(h, FAULT_ADC);
        return;
    }
    h->t_adc = 0;
    h->vdd = (uint16_t)(1200u * 4095u * n / ref);
    uint32_t dv = 4012u * sense / ref;                  /* 1.2 V x (40 M + 120 k) / 120 k, in 0.1 V */
    dv = dv * (uint32_t)(1000 + cal) / 1000u;
    h->dv = (uint16_t)(dv > 65535 ? 65535 : dv);
    if (!h->on || h->fault) { off(h); return; }
    if (h->dv < DV_TRIP) h->t_high = 0;
    else if (h->dv >= DV_TRIP + 200 || ++h->t_high >= 10) { h->ovp = true; off(h); return; }      /* 450 V at once, 430 V after 50 ms */
    if (h->ovp) { if (h->dv + 100 > h->target) return; h->ovp = false; }
    /* The setpoint climbs 2 V per step from where the output is now, about 1 s to 400 V, and proportional-integral control follows it. */
    if (!h->sp) { h->sp = h->dv < h->target ? h->dv : h->target; h->acc = ON_START * 256; }
    if (h->sp < h->target) h->sp = h->sp + 20 < h->target ? h->sp + 20 : h->target;
    else if (h->sp > h->target) h->sp = h->sp > h->target + 20 ? h->sp - 20 : h->target;
    int32_t err = (int32_t)h->sp - h->dv, push = err * KP, acc = h->acc + err * KI;
    int32_t on = (acc + push) >> 8;
    if (on < 0) on = 0;
    if (on > ON_MAX) on = ON_MAX;
    /* Stop integrating while the output is against a limit, unless that moves it back. */
    if (!(on == ON_MAX && err > 0) && !(on == 0 && err < 0)) h->acc = acc;
    if (h->acc < 0) h->acc = 0;
    if (h->acc > ON_MAX * 256) h->acc = ON_MAX * 256;
    h->ontime = (uint16_t)on;
    /* Asked for over 150 V but the divider shows under 50 V: it is open, or the output is shorted. Stop long before full drive. */
    if (h->sp > 1500 && h->dv < 500) { if (++h->t_sense >= 10) { fail(h, FAULT_NO_SENSE); return; } } else h->t_sense = 0;
    /* Out of reach but still high enough for the tube, for example next to a strong source: keep counting and only drop the ready bit. */
    if (on == ON_MAX && h->dv + DV_BAND < h->target && h->dv < DV_LOW) { if (++h->t_low >= 200) fail(h, FAULT_TOO_LOW); } else h->t_low = 0;
}

bool pulse_edge(struct counter *c, uint16_t t, uint32_t ms) {
    uint32_t d = ms - c->last_ms; uint16_t q = (uint16_t)(t - c->last_t);
    if (c->any && d <= 2 && q < DEAD_T) return false;
    c->gap_us = !c->any ? 0 : d < 15 ? q / 4u : d < 4000000 ? d * 1000 : 4000000000u;      /* the timer wraps every 16.4 ms */
    c->any = true; c->last_t = t; c->last_ms = ms; c->total++;
    return true;
}

void shape_start(struct shape *p, uint16_t t) { p->open = true; p->start = t; }
bool shape_end(struct shape *p, uint16_t t) {
    uint16_t w = (uint16_t)(t - p->start); if (!p->open || w >= 0x8000) return false;       /* the end of an echo, or of the pulse before */
    p->open = false; p->width = w; unsigned b = w / 8u; if (b >= BINS) b = BINS - 1;
    if (p->bin[b] < 65535) p->bin[b]++;
    p->avg = p->avg ? p->avg + w - p->avg / 16 : w * 16u;
    return true;
}

void second_tick(struct counter *c) {
    uint32_t t = c->total, d = t - c->seen; c->seen = t;
    if (d > 65535) d = 65535;
    c->cps = (uint16_t)d; c->sum += d; c->sum -= c->ring[c->at]; c->ring[c->at] = (uint16_t)d;
    if (++c->at >= 60) c->at = 0;
    c->cpm = (uint16_t)(c->sum > 65535 ? 65535 : c->sum);
}

void state_init(struct state *s) { *s = (struct state){ .tube = 2, .bright = 255, .mode = 2 }; hv_init(&s->hv); }

static void w16(uint8_t *p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
static void w32(uint8_t *p, uint32_t v) { w16(p, (uint16_t)v); w16(p + 2, (uint16_t)(v >> 16)); }

void snapshot(const struct state *s, uint8_t *o) {
    const struct hv *h = &s->hv;
    for (int i = 0; i < REG_LEN; i++) o[i] = 0;
    o[REG_ID] = ID_VALUE; o[REG_FW] = FW_VALUE;
    o[REG_STATUS] = (uint8_t)((h->on ? ST_HV : 0) | (h->ovp ? ST_OVP : 0) | (hv_ready(h) ? ST_READY : 0) | (h->fault ? ST_FAIL : 0) | (s->usb ? ST_USB : 0) | (s->wdt ? ST_WDT : 0));
    o[REG_CTRL] = h->on; w32(o + REG_COUNT, s->n.total); w16(o + REG_CPS, s->n.cps); w16(o + REG_HV, h->dv); w16(o + REG_ONTIME, h->ontime);
    w16(o + REG_TARGET, h->target); o[REG_TUBE] = s->tube; w16(o + REG_VDD, h->vdd); w16(o + REG_CPM, s->n.cpm); w32(o + REG_UPTIME, s->uptime);
    o[REG_ADDR] = s->addr; o[REG_CAL] = (uint8_t)s->cal; o[REG_LEDMODE] = s->mode; o[REG_BRIGHT] = s->bright; o[REG_FAULT] = h->fault;
    for (int i = 0; i < LEDS; i++) o[REG_LED + i] = s->led[i];
    w16(o + REG_WIDTH, (uint16_t)(s->shape.avg / 16));
}

bool addr_ok(uint8_t a) { return a >= 0x08 && a <= 0x77; }

void reg_write(struct state *s, uint8_t reg, uint8_t v) {
    if (reg >= REG_LED && reg < REG_LED + LEDS) { s->led[reg - REG_LED] = v; if (s->mode > 1) s->mode = 0; return; }
    switch (reg) {
    case REG_CTRL: hv_request(&s->hv, v & 1); break;
    case REG_TARGET: s->target_lo = v; break;
    case REG_TARGET + 1: {
        uint16_t t = (uint16_t)(s->target_lo | v << 8);
        s->hv.target = t < DV_MIN ? DV_MIN : t > DV_MAX ? DV_MAX : t; break; }
    case REG_TUBE: if (v <= 2) s->tube = v; break;
    case REG_CMD: if (v == CMD_CLEAR) s->clear = true; else if (v == CMD_SAVE) s->save = true; break;
    case REG_ADDR: if (!v || addr_ok(v)) s->addr = v; break;
    case REG_CAL: if ((int8_t)v >= -50 && (int8_t)v <= 50) s->cal = (int8_t)v; break;
    case REG_LEDMODE: if (v <= 2 + EFFECTS) s->mode = v; break;
    case REG_BRIGHT: s->bright = v; break;
    default: break;
    }
}

uint8_t light_us(uint8_t v, uint8_t bright) {           /* squared, so equal steps look about equal */
    uint32_t x = (uint32_t)v * bright / 255u;
    return x ? (uint8_t)(3u + x * x * 177u / 65025u) : 0;
}

uint16_t cfg_sum(const struct cfg *c) { return (uint16_t)(0xA55A ^ (c->addr << 8 | (uint8_t)c->cal)); }
bool cfg_ok(const struct cfg *c) { return c->magic == CFG_MAGIC && c->sum == cfg_sum(c) && (!c->addr || addr_ok(c->addr)) && c->cal >= -50 && c->cal <= 50; }
