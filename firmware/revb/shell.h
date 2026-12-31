#ifndef SHELL_H
#define SHELL_H
#include "logic.h"
#define OUT_MAX 160
unsigned shell_line(struct state *s, const char *line, char *out);     /* one command typed over USB; returns the length of the answer */
struct event { uint32_t ms, gap_us; uint16_t width; };          /* one line per pulse while "stream 1": time, time since the one before, length */
#define WAVE 48
struct wave { uint32_t ms; uint16_t lag, took, v[WAVE]; };       /* the pin's voltage from lag after the edge; all 48 readings took "took"; both in 0.25 us */
unsigned event_line(const struct event *e, char *out);
unsigned wave_line(const struct wave *w, char *out);
unsigned log_line(const struct state *s, char *out);
#endif
