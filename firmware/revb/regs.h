#ifndef REGS_H
#define REGS_H
/* I2C register map, little-endian. First written byte sets the pointer, further bytes store and move on. A read starts from the pointer
 * and copies all live values once, so multi-byte values never tear. The same map is reachable over USB with "r" and "w". */
enum {
    REG_ID = 0x00,      /* 0x47 */
    REG_FW = 0x01,      /* 0x12: board 0v1; 0x11 added "boot" over USB, 0x12 switches the 400 V supply at 30 kHz, 0x13 keeps counting when a strong source pulls the voltage down, 0x14 adds light effects and pulse shapes */
    REG_STATUS = 0x02,  /* ST_ bits */
    REG_CTRL = 0x03,    /* bit 0: 1 runs the 400 V supply, 0 stops it and clears a latched fault */
    REG_COUNT = 0x04,   /* u32 pulses since boot or the last clear */
    REG_CPS = 0x08,     /* u16 pulses in the last whole second */
    REG_HV = 0x0A,      /* u16 tube supply, 0.1 V */
    REG_ONTIME = 0x0C,  /* u16 switch on-time, 1/48 us; 960 (20 us) at most */
    REG_TARGET = 0x0E,  /* u16 RW setpoint, 0.1 V, 3000 to 4200; takes effect when the high byte is written */
    REG_TUBE = 0x10,    /* RW label only, 2 = SBM-20 */
    REG_CMD = 0x11,     /* W: CMD_ values */
    REG_VDD = 0x12,     /* u16 3.3 V rail, mV */
    REG_CPM = 0x14,     /* u16 pulses in the last 60 s */
    REG_UPTIME = 0x16,  /* u32 seconds since reset */
    REG_ADDR = 0x1A,    /* RW stored I2C address, 0 = use the links; needs CMD_SAVE and a reset */
    REG_CAL = 0x1B,     /* RW signed, 0.1 % steps, -50 to 50: corrects the voltage reading; needs CMD_SAVE to survive a reset */
    REG_LEDMODE = 0x1C, /* RW 0 = the host sets the lights, 1 = all flash on each count at the brightness set, 2 = loop through the effects (after a reset), 3 to 13 = hold effect 1 to 11.
                         * Setting any light goes back to 0. */
    REG_BRIGHT = 0x1D,  /* RW overall brightness, 255 = full */
    REG_FAULT = 0x1E,   /* FAULT_ value of the latched fault */
    REG_LED = 0x20,     /* 42 bytes RW, brightness of LED1 to LED42 */
    REG_WIDTH = 0x4A,   /* u16 average length of recent pulses at the pin, 0.25 us */
    REG_LEN = 0x4C
};
enum { ST_HV = 1, ST_OVP = 2, ST_READY = 4, ST_FAIL = 8, ST_USB = 16, ST_WDT = 32 };
enum { FAULT_NONE, FAULT_NO_SENSE, FAULT_TOO_LOW, FAULT_ADC };
enum { CMD_CLEAR = 0xA5, CMD_SAVE = 0x5A };
#define ID_VALUE 0x47
#define FW_VALUE 0x14
#define LEDS 42
#endif
