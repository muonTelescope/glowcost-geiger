#ifndef DIAG_H
#define DIAG_H
#include <stdint.h>
#define DIAG_MAGIC 0x44494147u
/* flash.py decodes the same layout */
struct diag { uint32_t magic, boots, cause, epc, ms, pc; uint32_t n_usb, n_rst, n_sus, n_tok[4], n_ev, n_er, pulses; uint16_t vdd, dv, uctl, i2c; uint8_t wdt, udev, mis, last_fg, at, sets, pad[2];
    struct { uint8_t fg, st, len, pad; uint16_t t, pad2; } ev[40]; uint8_t set[8][8]; uint32_t reg[24]; };
extern struct diag D;
#endif
