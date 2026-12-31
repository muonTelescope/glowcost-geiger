/* USB serial port (CDC-ACM) on the chip's full-speed USB block. Endpoint 0 control, 1 notifications (declared, never used), 2 data in from the PC, 3 data out. */
#include "chip.h"
#include "usb.h"

enum { ACK = 0, NAK = 2, STALL = 3, R_TOG = 0x80, T_TOG = 0x40, AUTO = 0x10 };
#define RES(r, t) ((r) << 2 | (t))
static uint8_t ep0[64] __attribute__((aligned(4))), ep1[64] __attribute__((aligned(4))), ep2[64] __attribute__((aligned(4))), ep3[64] __attribute__((aligned(4)));
static uint8_t coding[8] = { 0x00, 0xC2, 0x01, 0x00, 0, 0, 8 };        /* 115200 8N1, stored and ignored */
static volatile bool configured, dtr, busy, asleep;
static const uint8_t *tx; static uint16_t left; static uint8_t request, new_addr, config;
static uint8_t rx_ring[128]; static volatile uint8_t rx_in, rx_out;
static char tx_ring[512]; static uint16_t tx_in, tx_out;

/* 1209:0001 is the pid.codes number for private testing. It needs its own number before boards go to other people. */
static const uint8_t dev_desc[18] = { 18, 1, 0x00, 0x02, 0xEF, 2, 1, 64, 0x09, 0x12, 0x01, 0x00, 0x00, 0x10, 1, 2, 3, 1 };
static const uint8_t cfg_desc[75] = {
    9, 2, 75, 0, 2, 1, 0, 0x80, 50,                 /* bus powered, 100 mA */
    8, 11, 0, 2, 2, 2, 1, 0,
    9, 4, 0, 0, 1, 2, 2, 1, 0, 5, 0x24, 0, 0x10, 0x01, 5, 0x24, 1, 0, 1, 4, 0x24, 2, 2, 5, 0x24, 6, 0, 1, 7, 5, 0x81, 3, 8, 0, 255,
    9, 4, 1, 0, 2, 0x0A, 0, 0, 0, 7, 5, 0x02, 2, 64, 0, 0, 7, 5, 0x83, 2, 64, 0, 0 };
static const uint8_t lang[4] = { 4, 3, 0x09, 0x04 };
static uint8_t text[52];

static uint16_t string_desc(uint8_t i) {
    static const char *const s[] = { "gLowCost", "Geiger 0v1" }; char id[25]; const char *p = id; unsigned n = 0;
    if (i == 1 || i == 2) p = s[i - 1];
    else if (i == 3) { for (int k = 0; k < 24; k++) { uint32_t w = UID(k / 8); id[k] = "0123456789ABCDEF"[w >> (28 - 4 * (k % 8)) & 15]; } id[24] = 0; }
    else return 0;
    for (; p[n]; n++) { text[2 + 2 * n] = (uint8_t)p[n]; text[3 + 2 * n] = 0; }
    text[0] = (uint8_t)(2 + 2 * n); text[1] = 3; return text[0];
}

static void endpoints(void) {
    USB_CTRL(0) = RES(ACK, NAK); USB_TX_LEN(0) = 0;
    USB_CTRL(1) = AUTO | RES(NAK, NAK); USB_CTRL(2) = AUTO | RES(ACK, NAK); USB_CTRL(3) = AUTO | RES(NAK, NAK);
    busy = false;
}

static void chunk(void) {
    uint16_t n = left > 64 ? 64 : left;
    for (uint16_t i = 0; i < n; i++) ep0[i] = tx[i];
    tx += n; left -= n; USB_TX_LEN(0) = n;
}

static void setup(void) {
    uint8_t type = ep0[0], v = ep0[2], vh = ep0[3], i = ep0[4]; uint16_t want = (uint16_t)(ep0[6] | ep0[7] << 8), n = 0; static uint8_t small[2]; bool ok = true;
    request = ep0[1]; left = 0; tx = small; small[0] = small[1] = 0;
    if ((type & 0x60) == 0x20) {                    /* serial port requests */
        if (request == 0x21) { tx = coding; n = 7; }
        else if (request == 0x22) dtr = v & 1;
        else if (request != 0x20) ok = false;
    } else if (type & 0x60) ok = false;
    else switch (request) {
    case 0: n = 2; break;                           /* status: always zero */
    case 1: if ((type & 31) == 2 && !v) { if ((i & 15) == 3) USB_CTRL(3) = AUTO | RES(NAK, NAK), busy = false; if ((i & 15) == 2) USB_CTRL(2) = AUTO | RES(ACK, NAK); } break;
    case 5: new_addr = v & 0x7F; break;
    case 6:
        if (vh == 1) { tx = dev_desc; n = sizeof dev_desc; }
        else if (vh == 2) { tx = cfg_desc; n = sizeof cfg_desc; }
        else if (vh == 3) { if (v) { n = string_desc(v); tx = text; } else { tx = lang; n = 4; } ok = n; }
        else ok = false;
        break;
    case 8: small[0] = config; n = 1; break;
    case 9: if (v > 1) ok = false; else { config = v; endpoints(); configured = v; if (!v) dtr = false; } break;
    case 10: n = 1; break;
    case 11: ok = !v; break;
    default: ok = false;
    }
    if (!ok) { USB_CTRL(0) = R_TOG | T_TOG | RES(STALL, STALL); return; }
    if (type & 0x80) { left = n < want ? n : want; chunk(); } else USB_TX_LEN(0) = 0;
    USB_CTRL(0) = R_TOG | T_TOG | RES(ACK, ACK);
}

#ifdef DIAG
#include "diag.h"
#endif
ISR(usb_isr) {
    uint8_t fg = USB8(U_FG);
#ifdef DIAG
    { uint8_t st = USB8(U_ST); D.n_usb++; if (fg & 1) D.n_rst++; if (fg & 4) D.n_sus++; if (fg & 2) D.n_tok[st >> 4 & 3]++; D.last_fg = fg;
      unsigned k = D.at < 40 ? D.at++ : 39; D.ev[k].fg = fg; D.ev[k].st = st; D.ev[k].t = (uint16_t)R32(0xE000F008); D.ev[k].len = (uint8_t)USB_RX_LEN;
      if ((fg & 2) && (st & 0x30) == 0x30 && D.sets < 8) { for (int i = 0; i < 8; i++) D.set[D.sets][i] = ep0[i]; D.sets++; } }
#endif
    if (fg & 2) {
        uint8_t st = USB8(U_ST), ep = st & 15, tok = st >> 4 & 3;
        if (tok == 3) setup();                      /* the chip leaves an old endpoint number here with a SETUP, so do not look at it */
        else if (ep == 0 && tok == 2) {
            if (request == 5) { USB8(U_ADDR) = new_addr; request = 0; }
            chunk(); USB_CTRL(0) ^= T_TOG;
        } else if (ep == 0 && tok == 0) {
            if (request == 0x20 && (st & 0x40) && USB_RX_LEN >= 7) { for (int i = 0; i < 7; i++) coding[i] = ep0[i]; request = 0; }
        } else if (ep == 2 && tok == 0 && (st & 0x40)) {
            uint16_t n = USB_RX_LEN;
            for (uint16_t i = 0; i < n && i < 64; i++) { uint8_t k = (rx_in + 1) & 127; if (k == rx_out) break; rx_ring[rx_in] = ep2[i]; rx_in = k; }
        } else if (ep == 3 && tok == 2) { USB_CTRL(3) = (USB_CTRL(3) & ~3) | NAK; busy = false; }
        USB8(U_FG) = 2;
    }
    if (fg & 1) { USB8(U_FG) = 1; USB8(U_ADDR) = 0; configured = dtr = asleep = false; config = request = 0; endpoints(); }
    if (fg & 4) { USB8(U_FG) = 4; asleep = USB8(U_MIS) & 4; }
}

void usb_init(void) {
    AFIO_CTLR = (AFIO_CTLR & ~0x0Fu) | 0x0C | 1 << 6 | 1 << 7;     /* 3.3 V supply, 1.5 k pull-up on D+, USB on the pins */
    USB8(U_BASE) = 0x06; USB8(U_BASE) = 0;
    USB_DMA(0) = (uint32_t)ep0; USB_DMA(1) = (uint32_t)ep1; USB_DMA(2) = (uint32_t)ep2; USB_DMA(3) = (uint32_t)ep3;
    USB8(U_MOD41) = 0x40; USB8(U_MOD23) = 0x48; USB8(U_MOD567) = 0;
    endpoints(); USB8(U_ADDR) = 0; USB8(U_FG) = 0xFF;
    USB8(U_BASE) = 0x29;                            /* device with pull-up, pause while a flag waits, DMA */
    USB8(U_UDEV) = 0x81; USB8(U_INT_EN) = 0x07; IRQ_ON(IRQ_USBFS);
}

bool usb_configured(void) { return configured && !asleep; }
bool usb_ready(void) { return usb_configured() && dtr; }
int usb_getc(void) { if (rx_out == rx_in) return -1; uint8_t c = rx_ring[rx_out]; rx_out = (rx_out + 1) & 127; return c; }

void usb_write(const char *p, unsigned n) {
    if (!usb_ready() || n > 511u - ((tx_in - tx_out) & 511u)) return;
    while (n--) { tx_ring[tx_in] = *p++; tx_in = (tx_in + 1) & 511; }
}

void usb_poll(void) {
    if (!usb_ready()) { tx_out = tx_in; return; }
    if (busy || tx_in == tx_out) return;
    uint16_t n = 0;
    while (n < 63 && tx_out != tx_in) { ep3[n++] = (uint8_t)tx_ring[tx_out]; tx_out = (tx_out + 1) & 511; }     /* never a full 64, so every packet ends its transfer */
    uint32_t s = irq_off(); busy = true; USB_TX_LEN(3) = n; USB_CTRL(3) = (USB_CTRL(3) & ~3) | ACK; irq_restore(s);
}
