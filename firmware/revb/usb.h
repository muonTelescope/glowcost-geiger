#ifndef USB_H
#define USB_H
#include <stdint.h>
#include <stdbool.h>
void usb_init(void);
bool usb_ready(void);                       /* a program on the PC has opened the port */
bool usb_configured(void);
int usb_getc(void);                         /* -1 when empty */
void usb_write(const char *p, unsigned n);  /* all or nothing; dropped when the PC does not keep up */
void usb_poll(void);
#endif
