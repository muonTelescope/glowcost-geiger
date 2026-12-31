/* Geiger board 0v1, CH32X035F8U6 at 48 MHz. Pins: PA3 400 V drive, PA4 its divider, PA6 tube pulses, PB0 pulse out, PC18/PC19 I2C, PC16/PC17 USB,
 * PC14/PC15 address links, 7 light lines (lights.h). */
#include "chip.h"
#include "logic.h"
#include "shell.h"
#include "usb.h"
#include "lights.h"
#include "fx.h"

#define CFG_FLASH 0x0800F700u
#define SLOT 200            /* us per light: all 42 repeat 119 times a second */
static struct state S;
static volatile uint32_t ms; static volatile uint16_t flash_ms; static volatile uint8_t out_slots;
static uint8_t on_us[LEDS]; static struct fx fx;

void *memcpy(void *d, const void *s, unsigned n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
void *memset(void *d, int c, unsigned n) { uint8_t *a = d; while (n--) *a++ = (uint8_t)c; return d; }

/* ---- lights ---- */
/* 4 = input, floating; 1 = output. PA3 stays the timer output, PA4 analog, PA6 input; unused pins are pulled. */
static volatile uint32_t pa_idle = 0x8480B000u;     /* the self-test briefly turns on the pull-up of PA6 */
#define PB_IDLE 0x88888881u
static uint32_t cfg_pa, cfg_pbl, cfg_pbh;
static void lights_off(void) { GPIO(PA, CFGLR) = pa_idle | 0x444; GPIO(PB, CFGLR) = (PB_IDLE & ~0xF0F0u) | 0x4040; GPIO(PB, CFGHR) = 0x88844888; }
static void drive(unsigned l, bool high) {
    unsigned p = line[l].pin; GPIO(line[l].port, BSHR) = high ? 1u << p : 0x10000u << p;
    if (line[l].port == PA) cfg_pa ^= 5u << (4 * p); else if (p < 8) cfg_pbl ^= 5u << (4 * p); else cfg_pbh ^= 5u << (4 * (p - 8));     /* 4 -> 1 */
}
static void light_on(unsigned i) {
    cfg_pa = pa_idle | 0x444; cfg_pbl = (PB_IDLE & ~0xF0F0u) | 0x4040; cfg_pbh = 0x88844888;
    drive(light[i] >> 4, true); drive(light[i] & 15, false);
    GPIO(PA, CFGLR) = cfg_pa; GPIO(PB, CFGLR) = cfg_pbl; GPIO(PB, CFGHR) = cfg_pbh;
}

#ifdef DIAG
#include "diag.h"
#define TALLY(x) D.x++
#else
#define TALLY(x)
#endif
ISR(systick_isr) {
    static uint8_t led, on, fifth; uint32_t cmp;
    if (on) { lights_off(); cmp = (SLOT - on) * 48u - 1; on = 0; }
    else {
        if (++fifth >= 5) { fifth = 0; ms++; if (flash_ms) flash_ms--; }
        if (out_slots && !--out_slots) GPIO(PB, BCR) = 1;
        if (++led >= LEDS) led = 0;
        on = S.mode == 1 && !flash_ms ? 0 : on_us[led];
        if (on) { light_on(led); cmp = on * 48u - 1; } else cmp = SLOT * 48u - 1;
    }
    STK_CMPLR = cmp;
    if (STK_CNTL >= cmp) STK_CNTL = 0;              /* another interrupt held this one up past the new end */
    STK_SR = 0;                                     /* only now: the old, shorter end may have passed again meanwhile, which would cut the next slot short */
}

/* ---- pulse shape: from each edge on, the converter reads the pulse pin 48 times by itself, unless it is busy with the supply ---- */
#define ADC_REST (7u << 17 | 1u << 20 | 1)
static struct wave wave; static uint16_t wave_t; static volatile bool adc_busy, wave_on; static struct event ev[16]; static volatile uint8_t ev_in;
static void wave_begin(uint16_t t) {
    ADC_CTLR3 = 0x13; ADC_RSQR3 = 6;                /* 12 MHz, shortest sampling */
    DMA_CFGR1 = 0; DMA_PADDR1 = 0x4001244C; DMA_MADDR1 = (uint32_t)wave.v; DMA_CNTR1 = WAVE; DMA_CFGR1 = 1u << 12 | 1u << 10 | 1u << 8 | 1u << 7 | 1;     /* 16 bit, to memory */
    ADC_CTLR2 = ADC_REST | 1u << 8 | 2 | 1u << 22;
    wave_t = t; wave.ms = ms; wave.lag = (uint16_t)(TIM3(T_CNT) - t); wave_on = true;
}
static void wave_end(void) {                        /* waits for the last reading, at most 0.2 ms, then gives the converter back */
    uint16_t t = (uint16_t)(wave_t + wave.lag), n; do n = (uint16_t)(TIM3(T_CNT) - t); while (DMA_CNTR1 && n < 800);
    wave.took = n; ADC_CTLR2 = ADC_REST; DMA_CFGR1 = 0; t = TIM3(T_CNT); while ((uint16_t)(TIM3(T_CNT) - t) < 16);
    (void)ADC_RDATAR; ADC_CTLR3 = 0x7F;
}

/* ---- tube pulses: the timer stamps each rising edge, so a late interrupt cannot double-count ---- */
ISR(tim3_isr) {
    uint16_t f = TIM3(T_INTFR); TIM3(T_INTFR) = (uint16_t)~f;
    if (f & 2) {
        uint16_t t = (uint16_t)TIM3_CH1CVR;
        if (pulse_edge(&S.n, t, ms)) { GPIO(PB, BSHR) = 1; out_slots = 2; flash_ms = 40; shape_start(&S.shape, t); if (!adc_busy && !wave_on) wave_begin(t); }
    }
    if ((f & 4) && shape_end(&S.shape, (uint16_t)TIM3_CH2CVR)) { ev[ev_in & 15] = (struct event){ S.n.last_ms, S.n.gap_us, S.shape.width }; ev_in++; }
}

/* ---- I2C slave ---- */
static uint8_t snap[REG_LEN], ptr; static bool first; static volatile uint32_t i2c_ms; static uint8_t address;
static void i2c_init(void) {
    I2C_CTLR1 = 0x8000; I2C_CTLR1 = 0;
    I2C_CTLR2 = 48 | 0x700; I2C_OADDR1 = (uint16_t)(address << 1); I2C_CTLR1 = 1; I2C_CTLR1 = 0x401;
}
ISR(i2c_ev_isr) {
    TALLY(n_ev);
    uint16_t sr = I2C_STAR1; i2c_ms = ms;
    if (sr & 2) { if (I2C_STAR2 & 4) snapshot(&S, snap); else first = true; }
    if (sr & 0x40) { uint8_t d = (uint8_t)I2C_DATAR; if (first) { ptr = d; first = false; } else { reg_write(&S, ptr, d); if (ptr < 255) ptr++; } }
    if (sr & 0x10) I2C_CTLR1 = I2C_CTLR1 | 1;
    if ((sr & 0x80) && (I2C_STAR2 & 4)) { I2C_DATAR = ptr < REG_LEN ? snap[ptr] : 0; if (ptr < 255) ptr++; }
}
ISR(i2c_er_isr) { TALLY(n_er); if (I2C_STAR1 & 0x400) ptr--; I2C_STAR1 = 0; }       /* the byte loaded after the last one read was never sent */
static void i2c_watch(void) {                       /* restart the block if the bus has looked busy to it for 100 ms without a single event */
    static uint32_t since; if (!(I2C_STAR2 & 2)) since = ms;
    if (ms - since > 100 && ms - i2c_ms > 100) { uint32_t s = irq_off(); i2c_init(); irq_restore(s); since = ms; }
}

/* ---- analog ---- */
static uint32_t adc_sum(unsigned ch, unsigned n) {  /* 0 when the converter does not answer */
    uint32_t sum = 0; ADC_RSQR3 = ch;
    for (unsigned i = 0; i <= n; i++) {
        unsigned w = 2000; ADC_CTLR2 = ADC_CTLR2 | 1u << 22;
        while (!(ADC_STATR & 2)) if (!--w) return 0;
        uint32_t v = ADC_RDATAR & 4095; if (i) sum += v;     /* the first one still carries the previous channel */
    }
    return sum;
}

/* ---- saved settings ---- */
static void flash_wait(void) { while (FLASH_STATR & 1); FLASH_STATR = 0x20; }
static void flash_page(uint32_t at, const uint32_t *w, unsigned n) {       /* erase and write 256 bytes; the words after n stay blank. Call with interrupts off. */
    FLASH_KEYR = 0x45670123; FLASH_KEYR = 0xCDEF89AB; FLASH_MODEKEYR = 0x45670123; FLASH_MODEKEYR = 0xCDEF89AB;
    FLASH_CTLR = 1u << 17; FLASH_ADDR = at; FLASH_CTLR = 1u << 17 | 1u << 6; flash_wait();
    FLASH_CTLR = 1u << 16; FLASH_CTLR = 1u << 16 | 1u << 19; flash_wait();
    for (unsigned i = 0; i < 64; i++) { R32(at + 4 * i) = i < n ? w[i] : 0xFFFFFFFF; FLASH_CTLR = 1u << 16 | 1u << 18; flash_wait(); }
    FLASH_ADDR = at; FLASH_CTLR = 1u << 16 | 1u << 6; flash_wait();
    FLASH_CTLR = 1u << 15 | 1u << 7;
}
static void save(void) {
    struct cfg c = { .magic = CFG_MAGIC, .addr = S.addr, .cal = S.cal }; c.sum = cfg_sum(&c);
    uint32_t w[2] = { c.magic, (uint32_t)c.addr | (uint32_t)(uint8_t)c.cal << 8 | (uint32_t)c.sum << 16 };
    if (R32(CFG_FLASH) == w[0] && R32(CFG_FLASH + 4) == w[1]) return;
    uint32_t s = irq_off(); I2C_CTLR1 = 1;          /* do not acknowledge while the chip is busy, rather than hold the bus */
    flash_page(CFG_FLASH, w, 2); I2C_CTLR1 = 0x401; irq_restore(s);
}

static void self_test(void) {                       /* a 20 us pulse from the pin's own pull-up, through the same path as a tube pulse; only with the supply off */
    uint32_t s = irq_off(); GPIO(PA, BSHR) = 1u << 6; pa_idle = 0x8880B000u; GPIO(PA, CFGLR) = (GPIO(PA, CFGLR) & ~(15u << 24)) | 8u << 24; irq_restore(s);
    uint16_t t = TIM3(T_CNT); while ((uint16_t)(TIM3(T_CNT) - t) < 80);
    s = irq_off(); pa_idle = 0x8480B000u; GPIO(PA, CFGLR) = (GPIO(PA, CFGLR) & ~(15u << 24)) | 4u << 24; GPIO(PA, BCR) = 1u << 6; irq_restore(s);
}
static void wait_ms(uint32_t n);
static void to_bootloader(void) {                   /* restart into the chip's own USB loader, so an update needs no BOOT link */
    TIM2_CH4CVR = 0; wait_ms(20); irq_off(); USB8(U_BASE) = 0; GPIO(PC, CFGXR) = 0x44444444;     /* let go of D+, so the computer sees the board leave */
    FLASH_KEYR = 0x45670123; FLASH_KEYR = 0xCDEF89AB; FLASH_BOOTKEYR = 0x45670123; FLASH_BOOTKEYR = 0xCDEF89AB;
    FLASH_STATR = 1u << 14; PFIC_CFGR = 0xBEEF0080; for (;;);
}
static void wait_ms(uint32_t n) { uint32_t t = ms; while (ms - t < n) IWDG_CTLR = 0xAAAA; }

#ifdef DIAG
/* make diag: when USB does not come up in 12 s, or the chip keeps resetting, store what happened and the main registers in flash at 0x8000 and restart
 * into the loader. "p ADDRESS" (hex) then prints 8 words from there, or from any register, once USB works. */
#include "diag.h"
struct diag D __attribute__((section(".noinit")));
static const uint32_t watch[] = { 0x40021000, 0x40021004, 0x40021014, 0x40021018, 0x4002101C, 0x40021024, 0x40010004, 0x40010018, 0x4001101C, 0x40011008, 0x40022000, 0x4002200C,
    0x40023400, 0x40023404, 0x4002340C, 0x40023410, 0x40023420, 0x40007000, 0x40007004, 0x40023800, 0x40027008, 0x4002700C, 0xE000E040, 0xE000E104 };
static void diag_dump(void) {
    irq_off(); for (unsigned i = 0; i < sizeof watch / 4; i++) D.reg[i] = R32(watch[i]);
    const uint32_t *p = (const uint32_t *)&D; for (unsigned n = 0; n < sizeof D / 4; n += 64) { IWDG_CTLR = 0xAAAA; unsigned k = sizeof D / 4 - n; flash_page(0x08008000 + 4 * n, p + n, k < 64 ? k : 64); }
    D.magic = 0; irq_restore(8); to_bootloader();
}
static uint32_t period = 1600;                     /* "t PERIOD" (hex, 1/48 us) tries another switching rate, 20 to 50 kHz; the on-time stays under 60 % of it and 20 us */
static unsigned peek(const char *t, char *o) {
    bool set = *t == 't'; uint32_t a = 0; unsigned n = 0; for (t += 2; *t; t++) a = a << 4 | (uint32_t)(*t <= '9' ? *t - '0' : *t - 'a' + 10);
    if (set) { if (a < 960 || a > 2400 || S.hv.on) return 0; period = a; TIM2(T_ATRLR) = a - 1; a = 0x40000020; }
    for (int i = 0; i < 8; i++) { uint32_t v = R32((a & ~3u) + 4 * i); for (int k = 28; k >= 0; k -= 4) o[n++] = "0123456789abcdef"[v >> k & 15]; o[n++] = i < 7 ? ' ' : '\n'; }
    return n;
}
#define PULSE(on) ((on) < period * 6 / 10 ? (on) : period * 6 / 10)
void fault_c(uint32_t cause, uint32_t epc) { TIM2_CH4CVR = 0; D.cause = cause; D.epc = epc; for (;;); }
#else
#define PULSE(on) (on)
#endif

int main(void) {
    FLASH_ACTLR = 2; RCC_CFGR0 = 0;                 /* flash wait states first, then 48 MHz */
    IWDG_CTLR = 0x5555; IWDG_PSCR = 3; IWDG_RLDR = 733; IWDG_CTLR = 0xCCCC;      /* about 0.5 s */
    RCC_AHBPCENR = RCC_AHBPCENR | 1 | 1u << 12 | 1u << 17; RCC_APB2PCENR = 1 | 7u << 2 | 1u << 9; RCC_APB1PCENR = 3u | 1u << 21;
    state_init(&S); S.wdt = RCC_RSTSCKR >> 29 & 1; RCC_RSTSCKR = 1u << 24;

#ifdef DIAG
    if (D.magic != DIAG_MAGIC) { memset(&D, 0, sizeof D); D.magic = DIAG_MAGIC; }
    D.boots++; D.wdt = (uint8_t)(D.wdt << 1 | S.wdt);
#endif
    TIM2(T_PSC) = 0; TIM2(T_ATRLR) = 1599; TIM2_CH4CVR = 0; TIM2(T_CHCTLR2) = 0x6800; TIM2(T_CCER) = 1u << 12; TIM2(T_BDTR) = 0x8000; TIM2(T_SWEVGR) = 1; TIM2(T_CTLR1) = 0x81;     /* 30 kHz, off; the first real board holds 370 V at this rate and only 343 V at 20 kHz */
    GPIO(PA, BCR) = 0xFFFF; GPIO(PB, OUTDR) = 0xFFFE; GPIO(PC, BSHR) = 3u << 14; GPIO(PC, BSXR) = 2;     /* pull-ups on PC14, PC15 and D+ */
    lights_off(); GPIO(PC, CFGHR) = 0x88444444; GPIO(PC, CFGXR) = 0x44444484;                             /* SWD still works until the I2C pins are set below */
    R16(0x4002700C) = R16(0x4002700E) = 3u << 2;    /* these two pins also have their own 80 uA pull-ups */

    TIM3(T_PSC) = 11; TIM3(T_ATRLR) = 0xFFFF; TIM3(T_CHCTLR1) = 0x8281; TIM3(T_CCER) = 0x31; TIM3(T_SWEVGR) = 1; TIM3(T_CTLR1) = 1; TIM3(T_INTFR) = 0; TIM3(T_DMAINTENR) = 6;     /* 0.25 us steps, 1 us filter; channel 1 stamps the start, channel 2 the end */
    ADC_CTLR3 = 0x7F; ADC_SAMPTR1 = 7u << 15; ADC_SAMPTR2 = 7u << 12; ADC_RSQR1 = 0; ADC_CTLR2 = ADC_REST;                                               /* 3 MHz, longest sampling */
    STK_CNTL = 0; STK_CNTH = 0; STK_CMPHR = 0; STK_CMPLR = SLOT * 48 - 1; STK_SR = 0; STK_CTLR = 0xF;
    IRQ_ON(IRQ_SYSTICK); IRQ_ON(IRQ_TIM3); irq_restore(8);

    const struct cfg *c = (const struct cfg *)CFG_FLASH; if (cfg_ok(c)) { S.addr = c->addr; S.cal = c->cal; }
#ifdef DIAG
    if (D.boots > 4) diag_dump();
#endif
    wait_ms(250);                                   /* a programmer can catch the chip here, before SWD gives its two pins to I2C */
    uint32_t links = GPIO(PC, INDR) >> 14 & 3; R16(0x4002700C) = R16(0x4002700E) = 0;
    address = S.addr ? S.addr : (uint8_t)(0x2F + (~links & 3));
    AFIO_PCFR1 = 4u << 24 | 3u << 2; GPIO(PC, CFGXR) = 0x4444BB84; i2c_init(); IRQ_ON(IRQ_I2C_EV); IRQ_ON(IRQ_I2C_ER);
    usb_init();

    uint32_t t_hv = ms, t_hv00 = ms, fed = ms; uint32_t seen = 0; uint8_t ev_out = 0, frame = 0; char text[64], out[OUT_MAX]; unsigned n = 0; bool skip = false;
    for (;;) {
        if (ms != fed) { fed = ms; IWDG_CTLR = 0xAAAA; }     /* fed only while the light and time interrupt runs too */
        i2c_watch(); usb_poll();
#ifdef DIAG
        D.ms = ms; D.pc = GPIO(PC, INDR); D.udev = USB8(U_UDEV); D.mis = USB8(U_MIS); D.uctl = USB_CTRL(0); D.i2c = I2C_STAR2; D.vdd = S.hv.vdd; D.dv = S.hv.dv; D.pulses = S.n.total;
        if (ms > 12000 && !usb_configured()) diag_dump();
#endif
        if (S.clear) { uint32_t s = irq_off(); S.clear = false; S.n.total = S.n.seen = seen = 0; memset(&S.shape, 0, sizeof S.shape); irq_restore(s); }
        if (S.boot) to_bootloader();
        if (S.save) { S.save = false; save(); }
        if (wave_on) {
            wave_end(); if (S.stream) usb_write(out, wave_line(&wave, out));
            wave_on = false;
        }
        if (S.check) { S.check = false; if (!S.hv.on && S.hv.dv < 500) self_test(); }
        while (ev_out != ev_in) { if ((uint8_t)(ev_in - ev_out) > 16) ev_out = (uint8_t)(ev_in - 16); struct event e = ev[ev_out++ & 15]; if (S.stream) usb_write(out, event_line(&e, out)); }
        if (ms - t_hv >= 5) {
            adc_busy = true; if (wave_on) { adc_busy = false; continue; }      /* a pulse got in first */
            t_hv += 5; uint32_t ref = adc_sum(15, 16), sense = adc_sum(4, 16); adc_busy = false; uint32_t s = irq_off();
            hv_step(&S.hv, sense, ref, 16, S.cal); TIM2_CH4CVR = PULSE(S.hv.ontime); S.usb = usb_configured(); irq_restore(s);
            if (S.mode > 1 && (frame ^= 1)) { uint32_t n_ = S.n.total; fx_step(&fx, S.mode - 2u, n_ - seen); seen = n_; }
            const uint8_t *v = S.mode > 1 ? fx.out : S.led; for (unsigned i = 0; i < LEDS; i++) on_us[i] = light_us(v[i], S.bright);
        }
        if (!S.hv.on) TIM2_CH4CVR = 0;              /* off without waiting for the next step */
        if (ms - t_hv00 >= 1000) { t_hv00 += 1000; uint32_t s = irq_off(); S.uptime++; second_tick(&S.n); irq_restore(s); usb_write(out, log_line(&S, out)); }
        for (int ch; (ch = usb_getc()) >= 0;) {
            if (ch == '\r' || ch == '\n') { text[n] = 0;
#ifdef DIAG
                if (n > 2 && (text[0] == 'p' || text[0] == 't')) { usb_write(out, peek(text, out)); n = 0; continue; }
#endif
                if (n && !skip) { uint32_t s = irq_off(); unsigned k = shell_line(&S, text, out); irq_restore(s); usb_write(out, k); } n = 0; skip = false; }
            else if (n < sizeof text - 1) text[n++] = (char)ch; else skip = true;
        }
    }
}
