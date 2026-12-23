#ifndef SHELL_H
#define SHELL_H
#include "logic.h"
#define OUT_MAX 160
unsigned shell_line(struct state *s, const char *line, char *out);     /* one command typed over USB; returns the length of the answer */
unsigned log_line(const struct state *s, char *out);
#endif
