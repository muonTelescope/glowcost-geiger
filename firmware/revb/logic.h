#ifndef LOGIC_H
#define LOGIC_H
#include <stdint.h>
#include <stdbool.h>
#include "regs.h"
/* Everything that does not touch the chip, so it also builds and runs on a PC (test/logic_test.c). */
#define ON_MAX 960          /* 20 us; the simulations showed some boards give less beyond it */
#define ON_START 96         /* 2 us */
#define KP 92                /* 3.6 timer counts per volt, x256 per 0.1 V */
#define KI 6                 /* 0.23 counts per volt every 5 ms */
#define DV_DEFAULT 4000
#define DV_MIN 3000
#define DV_MAX 4200
#define DV_TRIP 4300        /* stop above 430 V; the limiter diode starts at 448 V */
#define DV_LOW 3300         /* below 330 V at full drive for a second, stop: the tube no longer counts properly */
#define DV_BAND 80          /* +-8 V counts as ready */
#define DEAD_T 400          /* 100 us in the timer's 0.25 us steps: edges closer than this belong to one pulse; the tube itself needs about 190 us */

struct hv { bool on, ovp; uint8_t fault; uint16_t target, dv, vdd, ontime, sp; int32_t acc; uint16_t t_sense, t_low, t_adc, t_high; };
struct cfg { uint32_t magic; uint8_t addr; int8_t cal; uint16_t sum; };
#define CFG_MAGIC 0x47474231u

void hv_init(struct hv *h);
void hv_request(struct hv *h, bool on);
bool hv_ready(const struct hv *h);
/* sums of the same number n of 12-bit readings of the divider and of the chip's own 1.2 V reference; call every 5 ms. Sets h->ontime. */
void hv_step(struct hv *h, uint32_t sense, uint32_t ref, unsigned n, int cal);

struct counter { volatile uint32_t total; uint32_t seen; uint16_t last_t; uint32_t last_ms, gap_us; bool any; uint16_t cps, cpm; uint16_t ring[60]; uint8_t at; uint32_t sum; };
bool pulse_edge(struct counter *c, uint16_t t, uint32_t ms);      /* t: 0.25 us timer. gap_us: time since the pulse before */
#define BINS 24             /* 2 us each, the last one also takes everything longer */
struct shape { bool open; uint16_t start, width; uint32_t avg; uint16_t bin[BINS]; };
void shape_start(struct shape *p, uint16_t t);
bool shape_end(struct shape *p, uint16_t t);           /* true when this ends a counted pulse; width is then set */
void second_tick(struct counter *c);

struct state { struct hv hv; struct counter n; struct shape shape; uint32_t uptime; uint8_t tube, mode, bright, addr; int8_t cal; uint8_t led[LEDS]; bool usb, wdt, clear, save, boot, stream, check; uint8_t target_lo; };
void state_init(struct state *s);
void snapshot(const struct state *s, uint8_t *out);     /* REG_LEN bytes */
void reg_write(struct state *s, uint8_t reg, uint8_t v);
uint8_t light_us(uint8_t v, uint8_t bright);            /* on-time inside a 200 us slot */
uint16_t cfg_sum(const struct cfg *c);
bool cfg_ok(const struct cfg *c);
bool addr_ok(uint8_t a);
#endif
